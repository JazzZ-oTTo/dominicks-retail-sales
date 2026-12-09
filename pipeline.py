"""Full-data Spark pipeline. Supports local filesystem and HDFS URI inputs/outputs.
Only compact aggregates are collected; fact tables remain distributed.
"""

import argparse, json, time, platform
from pathlib import Path
from functools import reduce
from pyspark.sql import SparkSession, functions as F, types as T, Window
from pyspark import StorageLevel

KEY = ["category", "STORE", "UPC", "WEEK"]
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


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--evidence", required=True)
    p.add_argument("--shuffle", type=int, default=64)
    a = p.parse_args()
    ev = Path(a.evidence)
    ev.mkdir(parents=True, exist_ok=True)
    spark = (
        SparkSession.builder.appName("Dominicks-Full-Analysis")
        .config("spark.sql.shuffle.partitions", a.shuffle)
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.ansi.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    start = time.perf_counter()
    timings = []

    def checkpoint(label):
        timings.append(
            {"stage": label, "elapsed_seconds": round(time.perf_counter() - start, 3)}
        )
        print("CHECKPOINT", timings[-1], flush=True)

    def save(df, name):
        df.toPandas().to_csv(ev / (name + ".csv"), index=False)

    def audit(df):
        return (
            df.groupBy("category")
            .agg(
                F.count("*").alias("rows"),
                F.sum("MOVE").alias("units"),
                F.sum("dollar_sales").alias("sales"),
            )
            .orderBy("category")
            .collect()
        )

    schema = T.StructType(
        [T.StructField(c, T.StringType()) for c in RAW]
        + [T.StructField("_corrupt_record", T.StringType())]
    )
    parts = []
    for cat in ["sdr", "coo"]:
        r = (
            spark.read.option("header", True)
            .option("mode", "PERMISSIVE")
            .schema(schema)
            .csv(a.raw + "/w" + cat + ".csv")
            .withColumn("category", F.lit(cat))
        )
        parts.append(r)
    raw = reduce(lambda x, y: x.unionByName(y), parts).persist(StorageLevel.DISK_ONLY)
    save(raw.groupBy("category").count(), "raw_counts")
    # Keep raw strings until all type checks are applied; CSV '.' becomes null on cast.
    d = raw
    for c in ["STORE", "WEEK", "MOVE", "QTY", "OK"]:
        d = d.withColumn(
            c, F.when(F.trim(F.col(c)).rlike(r"^[+-]?\d+$"), F.col(c).cast("long"))
        )
    d = d.withColumn(
        "UPC",
        F.when(F.trim("UPC").rlike(r"^\d+$"), F.col("UPC").cast("long").cast("string")),
    ).withColumn("PRICE", F.col("PRICE").cast("decimal(18,6)"))
    rules = {
        "malformed": F.col("_corrupt_record").isNotNull(),
        "missing_key": reduce(lambda x, y: x | y, [F.col(c).isNull() for c in KEY]),
        "missing_numeric": reduce(
            lambda x, y: x | y,
            [F.col(c).isNull() for c in ["MOVE", "QTY", "PRICE", "OK"]],
        ),
        "invalid_ok": F.col("OK").isNull() | (F.col("OK") != 1),
        "nonpositive_qty": F.col("QTY") <= 0,
        "negative_move": F.col("MOVE") < 0,
        "negative_price": F.col("PRICE") < 0,
        "zero_price_positive_move": (F.col("PRICE") == 0) & (F.col("MOVE") > 0),
    }
    for name, expr in rules.items():
        d = d.withColumn(name, F.coalesce(expr, F.lit(False)))
    d = d.withColumn(
        "reject", reduce(lambda x, y: x | y, [F.col(c) for c in rules])
    ).persist(StorageLevel.DISK_ONLY)
    save(
        d.groupBy("category").agg(
            F.count("*").alias("input_rows"),
            *[F.sum(F.col(c).cast("long")).alias(c) for c in rules],
            F.sum(F.col("reject").cast("long")).alias("rejected_union")
        ),
        "quality",
    )
    d.filter("reject").write.mode("errorifexists").partitionBy("category").parquet(
        a.out + "/quarantine/rules"
    )
    valid = (
        d.filter(~F.col("reject"))
        .select("category", *RAW)
        .dropDuplicates()
        .persist(StorageLevel.DISK_ONLY)
    )
    save(d.filter(~F.col("reject")).groupBy("category").count(), "before_dedup_counts")
    save(valid.groupBy("category").count(), "after_exact_dedup_counts")
    conflicts = (
        valid.groupBy(*KEY).count().filter("count > 1").persist(StorageLevel.DISK_ONLY)
    )
    save(
        conflicts.groupBy("category").agg(
            F.count("*").alias("conflict_keys"), F.sum("count").alias("conflict_rows")
        ),
        "conflicts",
    )
    valid.join(conflicts.select(*KEY), KEY, "inner").write.mode(
        "errorifexists"
    ).parquet(a.out + "/quarantine/conflicts")
    facts = (
        valid.join(conflicts.select(*KEY), KEY, "left_anti")
        .withColumn(
            "unit_price",
            (F.col("PRICE") / F.col("QTY").cast("decimal(10,0)")).cast(
                "decimal(28,10)"
            ),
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
            F.when(
                F.trim(F.coalesce("SALE", F.lit(""))) == "", F.lit("BLANK")
            ).otherwise(F.trim("SALE")),
        )
        .persist(StorageLevel.DISK_ONLY)
    )
    before = audit(facts)
    checkpoint("clean_and_duplicate_audit")
    dims = []
    ds = "COM_CODE STRING, UPC STRING, DESCRIP STRING, SIZE STRING, CASE STRING, NITEM STRING"
    for cat in ["sdr", "coo"]:
        dims.append(
            spark.read.option("header", True)
            .option("encoding", "windows-1252")
            .schema(ds)
            .csv(a.raw + "/upc" + cat + ".csv")
            .withColumn("category", F.lit(cat))
            .withColumn("UPC", F.col("UPC").cast("long").cast("string"))
        )
    dim = reduce(lambda x, y: x.unionByName(y), dims).dropDuplicates()
    assert dim.filter("UPC is null").count() == 0, "Missing dimension key"
    assert (
        dim.groupBy("category", "UPC").count().filter("count>1").count() == 0
    ), "Conflicting dimension keys"
    save(dim.groupBy("category").count(), "dimension_counts")
    enriched = facts.join(F.broadcast(dim), ["category", "UPC"], "left")
    (ev / "join_plan.txt").write_text(enriched._jdf.queryExecution().toString())
    after = audit(enriched)
    assert before == after, "Join changed totals"
    (ev / "join_audit.json").write_text(
        json.dumps(
            {
                "before": [r.asDict() for r in before],
                "after": [r.asDict() for r in after],
                "passed": True,
            },
            default=str,
            indent=2,
        )
    )
    save(
        enriched.filter("DESCRIP is null")
        .groupBy("category")
        .agg(F.count("*").alias("rows"), F.sum("dollar_sales").alias("sales")),
        "unmatched",
    )
    enriched.drop("PROFIT").write.mode("errorifexists").option(
        "maxRecordsPerFile", 2000000
    ).partitionBy("category").parquet(a.out + "/curated")
    (ev / "schema.json").write_text(enriched.drop("PROFIT").schema.json())
    for df in [raw, d, valid, conflicts, facts]:
        df.unpersist()
    f = spark.read.parquet(a.out + "/curated")
    checkpoint("curated_written")
    save(
        f.groupBy("category").agg(
            F.count("*").alias("rows"),
            F.countDistinct("STORE").alias("stores"),
            F.countDistinct("UPC").alias("products"),
            F.countDistinct("WEEK").alias("weeks"),
            F.min("WEEK").alias("min_week"),
            F.max("WEEK").alias("max_week"),
            F.sum("MOVE").alias("units"),
            F.sum("dollar_sales").alias("sales"),
            F.sum((F.col("MOVE") == 0).cast("long")).alias("zero_move_rows"),
        ),
        "categories",
    )
    products = f.groupBy("category", "UPC", "DESCRIP", "SIZE").agg(
        F.sum("MOVE").alias("units"),
        F.sum("dollar_sales").alias("sales"),
        F.countDistinct("STORE").alias("stores"),
        F.countDistinct("WEEK").alias("weeks"),
    )
    save(products, "products")
    sw = (
        f.groupBy("category", "STORE", "WEEK")
        .agg(
            F.sum("MOVE").alias("units"),
            F.sum("dollar_sales").alias("sales"),
            F.countDistinct("UPC").alias("products"),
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
    save(sw.groupBy("category").agg(F.count("*").alias("store_weeks")), "coverage")
    weekly = (
        sw.groupBy("category", "WEEK")
        .agg(
            F.sum("units").alias("units"),
            F.sum("sales").alias("sales"),
            F.count("*").alias("stores"),
        )
        .withColumn("sales_per_store", F.col("sales") / F.col("stores"))
    )
    win = Window.partitionBy("category").orderBy("WEEK").rangeBetween(-3, 0)
    weekly = weekly.withColumn(
        "rolling_sales_mean", F.avg("sales").over(win)
    ).withColumn("observed_weeks", F.count("*").over(win))
    save(weekly.orderBy("category", "WEEK"), "weekly")
    wstore = Window.partitionBy("category", "STORE").orderBy("WEEK").rangeBetween(-3, 0)
    sw.withColumn("rolling_sales_mean", F.avg("sales").over(wstore)).withColumn(
        "observed_weeks", F.count("*").over(wstore)
    ).write.mode("errorifexists").parquet(a.out + "/store_week_rolling")
    (ev / "window_plan.txt").write_text(weekly._jdf.queryExecution().toString())
    save(
        f.groupBy("category", "SALE").agg(
            F.count("*").alias("rows"),
            F.sum("MOVE").alias("units"),
            F.sum("dollar_sales").alias("sales"),
            F.avg("MOVE").alias("mean_units"),
        ),
        "promotion_codes",
    )
    # Equal-weight paired store-UPC comparisons; blank code is an unknown-promotion baseline.
    groups = (
        f.filter(F.col("SALE").isin("BLANK", "B", "C", "S"))
        .groupBy("category", "STORE", "UPC", "SALE")
        .agg(F.avg("MOVE").alias("mean_units"), F.count("*").alias("weeks"))
    )
    blank = groups.filter("SALE='BLANK'").select(
        "category",
        "STORE",
        "UPC",
        F.col("mean_units").alias("blank_mean"),
        F.col("weeks").alias("blank_weeks"),
    )
    paired = (
        groups.filter("SALE!='BLANK'")
        .join(blank, ["category", "STORE", "UPC"])
        .withColumn("difference", F.col("mean_units") - F.col("blank_mean"))
    )
    save(
        paired.groupBy("category", "SALE").agg(
            F.count("*").alias("paired_groups"),
            F.avg("mean_units").alias("coded_mean_equal_weight"),
            F.avg("blank_mean").alias("blank_mean_equal_weight"),
            F.avg("difference").alias("mean_difference"),
            F.sum("weeks").alias("coded_observations"),
            F.sum("blank_weeks").alias("blank_observations"),
        ),
        "promotion_paired",
    )
    positive = f.filter("PRICE>0")
    thresholds = positive.groupBy("category", "STORE", "UPC").agg(
        F.percentile_approx("unit_price", [1 / 3, 2 / 3], 10000).alias("cuts")
    )
    save(
        thresholds.groupBy("category").agg(
            F.count("*").alias("groups"),
            F.sum((F.col("cuts")[0] == F.col("cuts")[1]).cast("long")).alias(
                "tied_threshold_groups"
            ),
        ),
        "price_thresholds",
    )
    bands = positive.join(thresholds, ["category", "STORE", "UPC"]).withColumn(
        "band",
        F.when(F.col("cuts")[0] == F.col("cuts")[1], "tied")
        .when(F.col("unit_price") <= F.col("cuts")[0], "low")
        .when(F.col("unit_price") <= F.col("cuts")[1], "middle")
        .otherwise("high"),
    )
    save(
        bands.groupBy("category", "band").agg(
            F.count("*").alias("rows"), F.avg("MOVE").alias("mean_units")
        ),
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
            F.avg("low_mean").alias("low_mean_equal_weight"),
            F.avg("high_mean").alias("high_mean_equal_weight"),
            F.avg(F.col("low_mean") - F.col("high_mean")).alias("mean_difference"),
        ),
        "price_paired",
    )
    checkpoint("analysis_complete")
    (ev / "runtime.json").write_text(
        json.dumps(
            {
                "spark": spark.version,
                "python": platform.python_version(),
                "master": spark.sparkContext.master,
                "application_id": spark.sparkContext.applicationId,
                "timings": timings,
                "configuration": dict(spark.sparkContext.getConf().getAll()),
            },
            indent=2,
        )
    )
    spark.stop()


if __name__ == "__main__":
    main()
