# Distributed Analysis of Weekly Retail Sales

CS-GY 6513-C, Fall 2026. Bojun Zhang (bz3046), Jixian Wu (jw10014), Difu Chen (dc5902).

Public repository: https://github.com/JazzZ-oTTo/dominicks-retail-sales

## Measured results

Full pipeline: 262.981 seconds locally and 591.681 seconds on YARN (two 2-core executors). The local and cluster environments differ, so this is not a controlled speedup comparison. Three curated-query trials per executor allocation gave medians of 14.466, 10.562 and 8.294 seconds for 1, 2 and 4 executors. All nine result checksums match. Each executor had two cores and 4 GB memory. Spark caches were cleared; OS/HDFS caches and JIT warmup remained.

## Included results

Download and extract `project_artifacts.zip` in the repository root to restore the `evidence/` and `figures/` folders. The PDF report and demo guide are also available in the repository. The complete downloadable project package preserves the folders directly. Raw source data are intentionally downloaded from Kilts.

## What the code does

The pipeline processes all 31,178,308 movement rows from Dominick's soft drinks and cookies. It validates explicit fields, quarantines invalid records, removes exact normalized duplicates, excludes conflicting store-product-week keys, verifies a broadcast product join, and writes category-partitioned Parquet. Distributed aggregations produce category and UPC rankings, common store-week support, numeric four-week windows, within-store-UPC price terciles, and paired recorded-promotion comparisons. Only compact output tables reach Pandas.

Sales are `PRICE * MOVE / QTY`. `MOVE` counts items in the UPC's selling unit, which may be a multipack. It is not liters, ounces, individual cans within a multipack, or customer transactions. Dollar sales are historical nominal USD. Blank SALE means promotion status is unknown. All comparisons are descriptive.

## Setup

Use Python 3.9+ and Java 11 or 17 with Spark 3.5.3. On NYU Dataproc use the supplied Spark/Python environment. Local reproduction:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PYSPARK_PYTHON="$PWD/.venv/bin/python"
python download.py --out data/raw
mkdir -p data/events
spark-submit --master 'local[4]' --driver-memory 4g \
  --conf spark.eventLog.enabled=true \
  --conf spark.eventLog.dir="file://$PWD/data/events" \
  pipeline.py --raw "$PWD/data/raw" --out "$PWD/data/run01" \
  --evidence "$PWD/evidence/run01"
```

Set JAVA_HOME to your installed JDK if necessary. Reserve approximately 10 GB of free disk for sources, Spark spill, quarantine and Parquet. Output paths must be new; existing outputs cause an error rather than overwrite evidence. A failed run should be retried with a new output directory.

## Cluster execution

`bash cluster_run.sh RUN_ID` downloads sources to user-specific `/tmp`, records a manifest, ingests CSVs into HDFS, and submits Spark on YARN. The HDFS base is `/user/$(id -un)/dominicks_sales`; it does not assume another team member's account. The achieved run uses `/user/bz3046_nyu_edu/dominicks_sales/runs/full_01`. Code and evidence are in `~/dominicks_final_20261209` on the master.

This environment had adequate `/tmp` space, so direct HTTPS download plus `hdfs dfs -put` replaced the proposal's temporary GCS ingest and distcp path. Public data alone are ingested. No cluster or cloud instances are provisioned by these scripts.

## Live demo

```bash
spark-submit --master yarn --deploy-mode client \
  --conf spark.dynamicAllocation.enabled=false --num-executors 2 \
  --executor-cores 2 --executor-memory 4g demo.py \
  --curated hdfs:///user/bz3046_nyu_edu/dominicks_sales/runs/full_01/curated
```

This scans the entire curated dataset while presenting only compact results. Keep the completed tables and report available in case the shared YARN queue delays the live run. Never describe saved outputs as a live execution.

## Validation

```bash
python test_edges.py
mkdir -p data/sample
head -10001 data/raw/wsdr.csv > data/sample/wsdr.csv
head -10001 data/raw/wcoo.csv > data/sample/wcoo.csv
cp data/raw/upc*.csv data/sample/
spark-submit --master 'local[2]' pipeline.py --raw "$PWD/data/sample" \
  --out "$PWD/data/sample_run" --evidence "$PWD/evidence/sample"
python validate_sample.py --raw data/sample --evidence evidence/sample
python sensitivity.py --curated data/run01/curated --output evidence/run01/precision_sensitivity.json
```

`test_edges.py` checks bundle arithmetic, zero-movement retention, numeric rejection, exact duplicate removal, conflicting-key quarantine, and range windows across missing weeks. The independent sample checker uses Python Decimal, not Spark, to reconcile rows, units and sales. Full-data join audits require exact equality. Hex-price sensitivity uses bounded Arrow batches and double arithmetic for differences only.

## Benchmark

```bash
for n in 1 2 4; do
  spark-submit --master yarn --deploy-mode client --driver-memory 2g \
    --conf spark.dynamicAllocation.enabled=false --num-executors "$n" \
    --executor-cores 2 --executor-memory 4g \
    --conf spark.eventLog.enabled=true \
    --conf spark.eventLog.dir=hdfs:///user/bz3046_nyu_edu/dominicks_sales/events \
    benchmark.py --curated hdfs:///user/bz3046_nyu_edu/dominicks_sales/runs/full_01/curated \
    --output "evidence/benchmark_${n}.json" --trials 3
done
```

The benchmark is a **curated Parquet scan, aggregate and window query**, not the complete cleaning pipeline. Every trial forces the same checksums. No Spark DataFrame caching is used; OS/HDFS caches and JIT warmup are not cleared. Report trial 1 separately and use medians cautiously. Executor configurations run sequentially; shared cluster contention limits causal speedup claims.

## Rebuild figures

```bash
unzip -n project_artifacts.zip  # for a repository download
python figures.py --evidence evidence/local_full --out figures
python build_report.py --output-dir reports
python build_demo_guide.py --output-dir reports
```

`event_metrics.py LOG --output metrics.json` summarizes a plain JSON Spark event log. Input bytes count repeated reads across actions and are not unique source bytes. Memory spill is the deserialized size and can exceed disk spill. Raw event logs remain in HDFS (and the local workspace) to avoid inflating the code submission.

## Precision and missingness

PRICE is parsed as Decimal(18,6), unit price as Decimal(28,10), and row sales as Decimal(38,10). Spark rounds decimal division to finite precision; only presentation is rounded to cents. The independent sample reconciles at 10 fractional places. Source PRICE_HEX is retained for comparison. Zero-price positive-movement rows enter quarantine; in these files all such rows are already OK=0. Zero-price zero-movement rows remain in sales coverage and are excluded from price-band analysis.

Terciles use percentile_approx with accuracy 10,000 within category-store-UPC. Groups with equal two thresholds are marked `tied`; their rows remain in separate counts and are excluded from low-versus-high pairing. Other groups may lack a high band because of repeated prices. Paired summaries require both bands and weight each store-UPC equally. Promotion baselines differ by code because eligible pairs differ. Neither analysis adjusts for time-varying demand, seasonality or promotion selection.

## Data and acknowledgment

Source: https://www.chicagobooth.edu/research/kilts/research-data/dominicks

We acknowledge the James M. Kilts Center, University of Chicago Booth School of Business, for providing Dominick's data for academic research. `source_manifest.json` contains exact download URLs, record counts, byte sizes and SHA256 hashes. Raw data are downloaded on demand and are not included in the submission archive.
