"""Full-data retail workflow. Large facts stay in Spark; only summaries leave it."""

import argparse
import csv
import json
import platform
import time
from functools import reduce
from pathlib import Path
from pyspark import StorageLevel
from pyspark.sql import SparkSession, Window, functions as F, types as T

RAW = [
    "STORE",
    "UPC",
    "WEEK",
    "MOVE",
    "QTY",
    "PRICE",
    "SALE",
    "PROFIT",
    "OK",
    "PRICE_HEX",
    "PROFIT_HEX",
]
KEY = ["category", "STORE", "UPC", "WEEK"]


def dump(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, default=str, indent=2))


def export(df, path):
    rows = df.collect()
    with Path(path).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(df.columns)
        w.writerows(tuple(r) for r in rows)


def union(frames):
    return reduce(lambda x, y: x.unionByName(y), frames)


def read_movement(s, root):
    schema = T.StructType([T.StructField(c, T.StringType()) for c in RAW + ["_corrupt_record"]])
    frames = []
    for cat in ["sdr", "coo"]:
        r = (
            s.read.option("header", True)
            .option("mode", "PERMISSIVE")
            .schema(schema)
            .csv(root + "/w" + cat + ".csv")
        )
        frames.append(r.withColumn("category", F.lit(cat)))
    return union(frames)


def classify(raw):
    d = raw
    for c in ["STORE", "WEEK", "MOVE", "QTY", "OK"]:
        d = d.withColumn(c, F.when(F.trim(c).rlike(r"^[+-]?\d+$"), F.col(c).cast("long")))
    d = d.withColumn(
        "UPC", F.when(F.trim("UPC").rlike(r"^\d+$"), F.col("UPC").cast("long").cast("string"))
    )
    d = d.withColumn("PRICE", F.col("PRICE").cast("decimal(18,6)"))
    rules = {
        "malformed": F.col("_corrupt_record").isNotNull(),
        "missing_key": reduce(lambda x, y: x | y, [F.col(c).isNull() for c in KEY]),
        "missing_numeric": reduce(
            lambda x, y: x | y, [F.col(c).isNull() for c in ["MOVE", "QTY", "PRICE", "OK"]]
        ),
        "invalid_ok": F.col("OK").isNull() | (F.col("OK") != 1),
        "nonpositive_qty": F.col("QTY") <= 0,
        "negative_move": F.col("MOVE") < 0,
        "negative_price": F.col("PRICE") < 0,
        "zero_price_positive_move": (F.col("PRICE") == 0) & (F.col("MOVE") > 0),
    }
    for k, v in rules.items():
        d = d.withColumn(k, F.coalesce(v, F.lit(False)))
    return d.withColumn("reject", reduce(lambda x, y: x | y, [F.col(k) for k in rules])), list(
        rules
    )


def derive(facts):
    return (
        facts.withColumn(
            "unit_price",
            (F.col("PRICE") / F.col("QTY").cast("decimal(10,0)")).cast("decimal(28,10)"),
        )
        .withColumn(
            "dollar_sales",
            (
                F.col("PRICE")
                * F.col("MOVE").cast("decimal(12,0)")
                / F.col("QTY").cast("decimal(10,0)")
            ).cast("decimal(38,10)"),
        )
        .withColumn(
            "SALE",
            F.when(F.trim(F.coalesce("SALE", F.lit(""))) == "", "BLANK").otherwise(F.trim("SALE")),
        )
    )


def dimension(s, root):
    frames = []
    schema = "COM_CODE STRING, UPC STRING, DESCRIP STRING, SIZE STRING, CASE STRING, NITEM STRING"
    for cat in ["sdr", "coo"]:
        frames.append(
            s.read.option("header", True)
            .option("encoding", "windows-1252")
            .schema(schema)
            .csv(root + "/upc" + cat + ".csv")
            .withColumn("category", F.lit(cat))
            .withColumn(
                "UPC",
                F.when(F.trim("UPC").rlike(r"^\d+$"), F.col("UPC").cast("long").cast("string")),
            )
        )
    return union(frames).dropDuplicates().withColumn("metadata_matched", F.lit(True))


def totals(df):
    return [
        r.asDict()
        for r in df.groupBy("category")
        .agg(
            F.count("*").alias("rows"),
            F.sum("MOVE").alias("units"),
            F.sum("dollar_sales").alias("sales"),
        )
        .orderBy("category")
        .collect()
    ]


def clean_unmaterialized(s, root):
    classified, _ = classify(read_movement(s, root))
    distinct = classified.filter(~F.col("reject")).select("category", *RAW).dropDuplicates()
    conflicts = distinct.groupBy(*KEY).count().filter("count>1").select(*KEY)
    return derive(distinct.join(conflicts, KEY, "left_anti"))


def benchmark(s, a):
    start = time.perf_counter()
    if a.benchmark_source == "raw":
        f = clean_unmaterialized(s, a.raw).join(
            F.broadcast(dimension(s, a.raw)), ["category", "UPC"], "left"
        )
    else:
        f = s.read.parquet(a.curated)
    sw = f.groupBy("category", "STORE", "WEEK").agg(
        F.count("*").alias("n"),
        F.sum("MOVE").alias("units"),
        F.sum("dollar_sales").alias("sales"),
        F.sum(F.coalesce("metadata_matched", F.lit(False)).cast("long")).alias("matched"),
    )
    w = Window.partitionBy("category", "STORE").orderBy("WEEK").rangeBetween(-3, 0)
    roll = sw.withColumn("rolling", F.sum("sales").over(w)).withColumn(
        "observed", F.count("*").over(w)
    )
    check = (
        roll.groupBy("category")
        .agg(
            F.sum("n").alias("rows"),
            F.sum("units").alias("units"),
            F.sum("sales").alias("sales"),
            F.sum("matched").alias("matched"),
            F.sum("rolling").alias("rolling_checksum"),
            F.sum("observed").alias("observed_checksum"),
        )
        .orderBy("category")
    )
    result = check.collect()
    record = {
        "source": a.benchmark_source,
        "seconds": time.perf_counter() - start,
        "checksums": [r.asDict() for r in result],
        "application_id": s.sparkContext.applicationId,
        "spark": s.version,
        "configuration": dict(s.sparkContext.getConf().getAll()),
    }
    dump(a.evidence + "/benchmark.json", record)
    Path(a.evidence + "/benchmark_plan.txt").write_text(check._jdf.queryExecution().toString())
    print("BENCHMARK_COMPLETE", json.dumps(record, default=str), flush=True)


def full(s, a):
    ev = Path(a.evidence)
    ev.mkdir(parents=True, exist_ok=True)
    times = []
    start = time.perf_counter()

    def tick(name):
        times.append({"stage": name, "elapsed_seconds": round(time.perf_counter() - start, 3)})
        dump(ev / "progress.json", times)
        print("STAGE_COMPLETE", times[-1], flush=True)

    def save(df, name):
        export(df, ev / (name + ".csv"))

    raw = read_movement(s, a.raw).persist(StorageLevel.DISK_ONLY)
    save(raw.groupBy("category").count().orderBy("category"), "raw_counts")
    d, rules = classify(raw)
    d = d.persist(StorageLevel.DISK_ONLY)
    save(
        d.groupBy("category")
        .agg(
            F.count("*").alias("input_rows"),
            *[F.sum(F.col(k).cast("long")).alias(k) for k in rules],
            F.sum(F.col("reject").cast("long")).alias("rejected_union")
        )
        .orderBy("category"),
        "quality",
    )
    d.filter("reject").write.mode("errorifexists").partitionBy("category").parquet(
        a.out + "/quarantine/rules"
    )
    valid = d.filter(~F.col("reject")).select("category", *RAW)
    save(valid.groupBy("category").count(), "before_dedup")
    unique = valid.dropDuplicates().persist(StorageLevel.DISK_ONLY)
    save(unique.groupBy("category").count(), "after_exact_dedup")
    conflicts = unique.groupBy(*KEY).count().filter("count>1").persist(StorageLevel.DISK_ONLY)
    save(
        conflicts.groupBy("category").agg(
            F.count("*").alias("conflict_keys"), F.sum("count").alias("conflict_rows")
        ),
        "conflicts",
    )
    unique.join(conflicts.select(*KEY), KEY).write.mode("errorifexists").parquet(
        a.out + "/quarantine/conflicts"
    )
    f = derive(unique.join(conflicts.select(*KEY), KEY, "left_anti")).persist(
        StorageLevel.DISK_ONLY
    )
    before = totals(f)
    tick("cleaned")
    dim = dimension(s, a.raw)
    assert dim.filter("UPC is null").count() == 0, "Dimension has a null key"
    assert (
        dim.groupBy("category", "UPC").count().filter("count>1").count() == 0
    ), "Conflicting dimension rows"
    save(dim.groupBy("category").count(), "dimension_counts")
    enriched = f.join(F.broadcast(dim), ["category", "UPC"], "left").withColumn(
        "metadata_matched", F.coalesce("metadata_matched", F.lit(False))
    )
    after = totals(enriched)
    assert before == after, "Join changed counts, units or sales"
    dump(ev / "join_audit.json", {"before": before, "after": after, "conserved": True})
    save(
        enriched.groupBy("category").agg(
            F.sum((~F.col("metadata_matched")).cast("long")).alias("unmatched_rows"),
            F.sum((F.col("metadata_matched") & F.col("DESCRIP").isNull()).cast("long")).alias(
                "matched_missing_description_rows"
            ),
            F.sum(
                F.when(~F.col("metadata_matched"), F.col("dollar_sales")).otherwise(F.lit(0))
            ).alias("unmatched_sales"),
        ),
        "metadata_quality",
    )
    save(
        enriched.filter((~F.col("metadata_matched")) | F.col("DESCRIP").isNull())
        .groupBy("category", "UPC", "metadata_matched", "DESCRIP", "SIZE")
        .agg(
            F.count("*").alias("rows"),
            F.sum("MOVE").alias("units"),
            F.sum("dollar_sales").alias("sales"),
        ),
        "metadata_exceptions",
    )
    Path(ev / "join_plan.txt").write_text(enriched._jdf.queryExecution().toString())
    curated = enriched.drop("PROFIT", "PROFIT_HEX").repartition(2, "category", "STORE")
    curated.write.mode("errorifexists").partitionBy("category").parquet(a.out + "/curated")
    Path(ev / "schema.json").write_text(curated.schema.json())
    for x in [raw, d, unique, conflicts, f]:
        x.unpersist()
    f = s.read.parquet(a.out + "/curated")
    tick("curated_written")
    save(
        f.groupBy("category")
        .agg(
            F.count("*").alias("rows"),
            F.countDistinct("STORE").alias("stores"),
            F.countDistinct("UPC").alias("products"),
            F.countDistinct("WEEK").alias("weeks"),
            F.min("WEEK").alias("min_week"),
            F.max("WEEK").alias("max_week"),
            F.sum("MOVE").alias("units"),
            F.sum("dollar_sales").alias("sales"),
            F.sum((F.col("MOVE") == 0).cast("long")).alias("zero_move_rows"),
        )
        .orderBy("category"),
        "categories",
    )
    products = f.groupBy("category", "UPC", "DESCRIP", "SIZE").agg(
        F.sum("MOVE").alias("units"),
        F.sum("dollar_sales").alias("sales"),
        F.countDistinct("STORE").alias("stores"),
        F.countDistinct("WEEK").alias("weeks"),
    )
    save(products.orderBy("category", F.desc("sales"), "UPC"), "products")
    sw = (
        f.groupBy("category", "STORE", "WEEK")
        .agg(
            F.count("*").alias("fact_rows"),
            F.sum("MOVE").alias("units"),
            F.sum("dollar_sales").alias("sales"),
        )
        .persist()
    )
    common = (
        sw.groupBy("STORE", "WEEK")
        .agg(F.countDistinct("category").alias("n"))
        .filter("n=2")
        .select("STORE", "WEEK")
    )
    save(
        sw.join(common, ["STORE", "WEEK"])
        .groupBy("category")
        .agg(
            F.count("*").alias("store_weeks"),
            F.sum("units").alias("units"),
            F.sum("sales").alias("sales"),
        ),
        "common_support",
    )
    save(sw.groupBy("category").count(), "store_week_coverage")
    weekly = (
        sw.groupBy("category", "WEEK")
        .agg(
            F.sum("units").alias("units"),
            F.sum("sales").alias("sales"),
            F.count("*").alias("stores"),
        )
        .withColumn("sales_per_store", F.col("sales") / F.col("stores"))
    )
    w = Window.partitionBy("category").orderBy("WEEK").rangeBetween(-3, 0)
    weekly = weekly.withColumn("rolling_mean", F.avg("sales").over(w)).withColumn(
        "observed_weeks", F.count("*").over(w)
    )
    save(weekly.orderBy("category", "WEEK"), "weekly")
    Path(ev / "window_plan.txt").write_text(weekly._jdf.queryExecution().toString())
    w = Window.partitionBy("category", "STORE").orderBy("WEEK").rangeBetween(-3, 0)
    sw.withColumn("rolling_mean", F.avg("sales").over(w)).withColumn(
        "observed_weeks", F.count("*").over(w)
    ).write.mode("errorifexists").parquet(a.out + "/store_week_rolling")
    sw.unpersist()
    tick("rankings_and_trends")
    save(
        f.groupBy("category", "SALE")
        .agg(
            F.count("*").alias("rows"),
            F.sum("MOVE").alias("units"),
            F.sum("dollar_sales").alias("sales"),
        )
        .orderBy("category", "SALE"),
        "promotion_coverage",
    )
    g = (
        f.filter(F.col("SALE").isin("BLANK", "B", "C", "S"))
        .groupBy("category", "STORE", "UPC", "SALE")
        .agg(F.avg("MOVE").alias("mean_units"), F.count("*").alias("weeks"))
    )
    blank = g.filter("SALE='BLANK'").select(
        "category",
        "STORE",
        "UPC",
        F.col("mean_units").alias("blank_mean"),
        F.col("weeks").alias("blank_weeks"),
    )
    paired = g.filter("SALE!='BLANK'").join(blank, ["category", "STORE", "UPC"])
    save(
        paired.groupBy("category", "SALE")
        .agg(
            F.count("*").alias("paired_groups"),
            F.avg("mean_units").alias("coded_mean"),
            F.avg("blank_mean").alias("blank_mean"),
            F.avg(F.col("mean_units") - F.col("blank_mean")).alias("difference"),
            F.sum("weeks").alias("coded_weeks"),
            F.sum("blank_weeks").alias("blank_weeks"),
        )
        .orderBy("category", "SALE"),
        "promotion_paired",
    )
    pos = f.filter("PRICE>0")
    cuts = pos.groupBy("category", "STORE", "UPC").agg(
        F.percentile_approx("unit_price", [1 / 3, 2 / 3], 10000).alias("cuts")
    )
    save(
        cuts.groupBy("category").agg(
            F.count("*").alias("groups"),
            F.sum((F.col("cuts")[0] == F.col("cuts")[1]).cast("long")).alias("tied_groups"),
        ),
        "price_thresholds",
    )
    bands = (
        pos.join(cuts, ["category", "STORE", "UPC"])
        .withColumn(
            "band",
            F.when(F.col("cuts")[0] == F.col("cuts")[1], "tied")
            .when(F.col("unit_price") <= F.col("cuts")[0], "low")
            .when(F.col("unit_price") <= F.col("cuts")[1], "middle")
            .otherwise("high"),
        )
        .persist(StorageLevel.DISK_ONLY)
    )
    save(
        bands.groupBy("category", "band")
        .agg(F.count("*").alias("rows"), F.avg("MOVE").alias("mean_units"))
        .orderBy("category", "band"),
        "price_bands",
    )
    bg = (
        bands.filter("band!='tied'")
        .groupBy("category", "STORE", "UPC", "band")
        .agg(F.avg("MOVE").alias("mean_units"))
    )
    lo = bg.filter("band='low'").select(
        "category", "STORE", "UPC", F.col("mean_units").alias("low_mean")
    )
    hi = bg.filter("band='high'").select(
        "category", "STORE", "UPC", F.col("mean_units").alias("high_mean")
    )
    save(
        lo.join(hi, ["category", "STORE", "UPC"])
        .groupBy("category")
        .agg(
            F.count("*").alias("paired_groups"),
            F.avg("low_mean").alias("low_mean"),
            F.avg("high_mean").alias("high_mean"),
            F.avg(F.col("low_mean") - F.col("high_mean")).alias("difference"),
        ),
        "price_paired",
    )
    bands.unpersist()
    tick("price_and_promotion")
    dump(
        ev / "execution.json",
        {
            "status": "SUCCEEDED",
            "master": s.sparkContext.master,
            "application_id": s.sparkContext.applicationId,
            "spark": s.version,
            "python": platform.python_version(),
            "seconds": time.perf_counter() - start,
            "stages": times,
            "raw": a.raw,
            "output": a.out,
            "configuration": dict(s.sparkContext.getConf().getAll()),
        },
    )
    print("PIPELINE_SUCCEEDED", s.sparkContext.applicationId, flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["full", "benchmark"], default="full")
    p.add_argument("--raw")
    p.add_argument("--out")
    p.add_argument("--curated")
    p.add_argument("--evidence", required=True)
    p.add_argument("--shuffle", type=int, default=64)
    p.add_argument("--benchmark-source", choices=["raw", "curated"], default="raw")
    a = p.parse_args()
    Path(a.evidence).mkdir(parents=True, exist_ok=True)
    s = (
        SparkSession.builder.appName("Jw10014-Retail-" + a.mode)
        .config("spark.sql.shuffle.partitions", a.shuffle)
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.ansi.enabled", "false")
        .getOrCreate()
    )
    s.sparkContext.setLogLevel("WARN")
    try:
        if a.mode == "full":
            full(s, a)
        else:
            benchmark(s, a)
    except Exception as e:
        dump(
            Path(a.evidence) / "failure.json",
            {"error": repr(e), "application_id": s.sparkContext.applicationId},
        )
        raise
    finally:
        s.stop()


if __name__ == "__main__":
    main()
