"""Repeat a fixed uncached curated-Parquet scan/aggregate/window workload.
All rows and the numeric window are forced by a final checksum aggregation.
Not an end-to-end CSV cleaning benchmark. Run a separate Spark application per size.
"""

import argparse, json, time
from pathlib import Path
from pyspark.sql import SparkSession, functions as F, Window

p = argparse.ArgumentParser()
p.add_argument("--curated", required=True)
p.add_argument("--output", required=True)
p.add_argument("--trials", type=int, default=3)
a = p.parse_args()
s = (
    SparkSession.builder.appName("Dominicks-Benchmark")
    .config("spark.sql.shuffle.partitions", 64)
    .config("spark.sql.adaptive.enabled", "true")
    .getOrCreate()
)
s.sparkContext.setLogLevel("WARN")
results = []
for trial in range(a.trials):
    s.catalog.clearCache()
    t = time.perf_counter()
    f = s.read.parquet(a.curated)
    sw = f.groupBy("category", "STORE", "WEEK").agg(
        F.count("*").alias("n"),
        F.sum("MOVE").alias("units"),
        F.sum("dollar_sales").alias("sales"),
    )
    w = Window.partitionBy("category", "STORE").orderBy("WEEK").rangeBetween(-3, 0)
    roll = sw.withColumn("rolling", F.sum("sales").over(w)).withColumn(
        "observed", F.count("*").over(w)
    )
    out = (
        roll.groupBy("category")
        .agg(
            F.sum("n").alias("rows"),
            F.sum("units").alias("units"),
            F.sum("sales").alias("sales"),
            F.sum("rolling").alias("rolling_checksum"),
            F.sum("observed").alias("observed_checksum"),
        )
        .orderBy("category")
        .collect()
    )
    seconds = time.perf_counter() - t
    results.append(
        {"trial": trial + 1, "seconds": seconds, "checksum": [r.asDict() for r in out]}
    )
    print("BENCHMARK", results[-1], flush=True)
path = Path(a.output)
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(
    json.dumps(
        {
            "master": s.sparkContext.master,
            "app_id": s.sparkContext.applicationId,
            "spark": s.version,
            "config": dict(s.sparkContext.getConf().getAll()),
            "trials": results,
        },
        default=str,
        indent=2,
    )
)
path.with_suffix(".plan.txt").write_text(roll._jdf.queryExecution().toString())
s.stop()
