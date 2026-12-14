# Distributed Analysis of Weekly Retail Sales

CS-GY 6513-C, Fall 2026 · Bojun Zhang (bz3046), Jixian Wu (jw10014), Difu Chen (dc5902).

**Current release: `jw10014-20261213-v1`.** The current team implementation and all active paths use the verified `jw10014_nyu_edu` run. Jixian Wu will present the live demo.

## Project facts and exact results

- [Complete project context: data, pipeline, definitions, validation and interpretation](docs/PROJECT_CONTEXT.md)
- [Verified category/product/price/promotion results](docs/RESULTS.md)
- [Machine-readable release and canonical paths](release.json)
- [Exact result CSVs and verification records](results/)
- [Original source URLs, hashes, bytes and counts](source_manifest.json)
- [Live demo runbook](DEMO_RUNBOOK_ZH.md), [review guide](REVIEW_GUIDE_ZH.md), [speaker notes](PRESENTATION_NOTES_ZH_EN.md)

For both teammates and AI assistants, the current source of truth is `release.json`, `docs/PROJECT_CONTEXT.md` and `results/verification_summary.json`. Presentation-rounded values do not replace the exact CSV/JSON values.

## Data and pipeline

Original movement input: **31,178,308 rows; 2,130,298,445 uncompressed bytes**. Full-data retained output: **30,656,255 rows**. The dataset is Dominick's soft drinks and cookies from the [Kilts Center](https://www.chicagobooth.edu/research/kilts/research-data/dominicks).

| Category | Retained rows | Units | Nominal USD |
| --- | ---: | ---: | ---: |
| Soft drinks | 17,476,933 | 297,652,512 | 483049971.4687104013 |
| Cookies | 13,179,322 | 62,256,181 | 123828335.1216156641 |

One row is category × STORE × UPC × WEEK. `MOVE` counts UPC selling units, which can themselves be multipacks. `QTY` is the pricing bundle size. **Sales = PRICE × MOVE / QTY**. Values are historical nominal USD over all observed weeks, not annual chain revenue. Blank SALE is unknown promotion status; missing weeks are not zero sales. Price/promotion comparisons are descriptive, not causal.

```text
Official downloads and pinned hashes -> HDFS raw CSVs
 -> explicit parsing and quality quarantine -> exact deduplication/conflict quarantine
 -> Decimal sales and broadcast product join with conservation checks
 -> category-partitioned Parquet -> rankings, common support, windows and paired comparisons
 -> independent full-source validation and YARN/event-log audit
```

All product keys match. The 124 cookie records with empty descriptions matched their product keys. Common observed store-week support contains 31,680 pairs.

## Live demo

Canonical full input:

```text
hdfs:///user/jw10014_nyu_edu/dominicks_rebuild/20261213_v1/full/curated
```

In the prepared master workspace:

```bash
cd ~/retail_sales_20261213
bash run_demo.sh
```

From a fresh clone in any authorized team account:

```bash
git clone https://github.com/JazzZ-oTTo/dominicks-retail-sales.git
cd dominicks-retail-sales
bash run_demo.sh
```

The wrapper reads the full curated dataset and prints category totals/metadata quality, top-three UPCs, the missing-WEEK-219 window and the physical plan. It uses two executors with two cores and 4 GB each. It saves new logs under the executing account; other team members' event logs use their own HDFS namespace. Shared facts are not overwritten. `demo.py` at the root delegates to `src/demo.py` and defaults to the canonical URI.

`bz3046_nyu_edu` and `dc5902_nyu_edu` have named read/traverse ACLs for this HDFS project. ACL configuration and representative files were checked; teammate login/rehearsal is a separate activity. The completed rehearsal queried in about 41.38 seconds; a further observed run queried in about 49.63 seconds. Startup/shutdown are separate. `DEMO_SUCCEEDED` means queries are complete, while Spark may still be shutting down. Label any fallback archived output as saved results.

## Current measured performance and validation

Full pipeline: **application_1788279331828_16644**, **584.048 s** after Spark initialization. Current benchmark medians for **1/2/4 executors are 543.6/267.7/153.6 s**. Each configuration has three fresh applications, nine total, with shuffled order within rounds and identical result checksums. Every executor has two cores and 4 GB; driver memory is 3 GB.

This benchmark includes **raw CSV parsing, validation, deduplication/conflicts, product join, store-week aggregation and numerical windows**. It excludes acquisition, startup, artifact writes and price/promotion analyses. It is not a curated-only query or the complete pipeline. OS/HDFS caches and shared-cluster contention remain uncontrolled.

Every original movement row was independently streamed with Python csv/Decimal. Counts, units, sales, product matches and numerical-window checksums agree. Product, weekly and promotion-coverage totals reconcile. Eleven audited YARN applications succeeded and actual executor allocations were verified from original event logs. [Exact trials and checksums](results/benchmark_results.json).

## Code and reproduction

| Code | Purpose |
| --- | --- |
| `src/acquire.py` | Official inputs, ZIP CRC, pinned archive/CSV SHA256 and manifest |
| `src/retail.py` | Full distributed pipeline and benchmark modes |
| `src/fixtures.py`, `src/validate.py` | Adversarial fixtures and independent real sample checks |
| `src/verify_full.py` | Independent original-CSV full-data validation |
| `src/collect_evidence.py` | YARN status, event metrics/hashes and reconciliation |
| `src/check_analysis_tables.py` | Weekly-window and exported-summary arithmetic |
| `src/run_project.py` | Owner-specific audited cluster orchestration |
| `src/demo.py`, `run_demo.sh` | Read-only live demonstration |
| `src/build_materials.py`, `src/build_slides.js` | Local report/presentation generation |

Python 3.9+, Java 11/17, Spark 3.5.3. On Dataproc use its installed runtime. Local reproduction with fresh output paths:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PYSPARK_PYTHON="$PWD/.venv/bin/python"
python src/acquire.py --out data/raw
spark-submit --master 'local[4]' --driver-memory 4g \
  --conf spark.eventLog.enabled=false src/retail.py \
  --raw "file://$PWD/data/raw" --out "file://$PWD/data/reproduction" \
  --evidence "$PWD/evidence/local_reproduction"
python src/verify_full.py --raw data/raw --evidence evidence/local_reproduction
```

This reproduces the computation, not cluster timing. Explicit file:// URIs are required for local-mode tests on Dataproc. The existing audited cluster run has completed; do not rerun ingestion/benchmarks merely to present. `src/run_project.py` guards the owner and preserves successful outputs. New cluster experiments require a new namespace and scratch/evidence locations.

Restore compact evidence/figures and rebuild presentation materials:

```bash
python -m zipfile -e project_artifacts.zip .
python src/check_analysis_tables.py
python src/build_materials.py --presentation-data-only
npm ci --prefix tools
node src/build_slides.js
```

The public bundle preserves numerical results and log hashes; runtime settings are limited to required resource keys and internal host authorities are normalized in public stdout/plan excerpts. Original event logs remain on the cluster. Raw data, terminal screenshots, credentials and final reports are not in this bundle. These commands do not upload or submit reports. Final report submission belongs to the student.

Acknowledgment: James M. Kilts Center, University of Chicago Booth School of Business.
