"""Live, read-only queries over the completed full-data HDFS output."""

import argparse, json, time
from pyspark.sql import SparkSession, functions as F, Window

p = argparse.ArgumentParser()
p.add_argument("--curated", required=True)
a = p.parse_args()
s = (
    SparkSession.builder.appName("Jw10014-Retail-Live-Demo")
    .config("spark.sql.shuffle.partitions", "16")
    .getOrCreate()
)
s.sparkContext.setLogLevel("WARN")
start = time.perf_counter()
f = s.read.parquet(a.curated)
f.createOrReplaceTempView("sales")
print("LIVE APPLICATION", s.sparkContext.applicationId, "SOURCE", a.curated, flush=True)
print("1. FULL DATA: totals and metadata quality", flush=True)
s.sql(
    "SELECT category, count(*) rows, sum(MOVE) units, round(sum(dollar_sales),2) nominal_usd, sum(CASE WHEN metadata_matched THEN 0 ELSE 1 END) unmatched, sum(CASE WHEN metadata_matched AND DESCRIP IS NULL THEN 1 ELSE 0 END) missing_description FROM sales GROUP BY category ORDER BY category"
).show(truncate=False)
print("2. TOP THREE PRODUCTS BY SALES", flush=True)
t = f.groupBy("category", "UPC", "DESCRIP", "SIZE").agg(F.sum("dollar_sales").alias("sales"))
t.withColumn(
    "rank", F.row_number().over(Window.partitionBy("category").orderBy(F.desc("sales"), "UPC"))
).filter("rank<=3").orderBy("category", "rank").show(truncate=False)
print("3. MISSING WEEK 219: four numerical weeks, not four observations", flush=True)
w = Window.partitionBy("category").orderBy("WEEK").rangeBetween(-3, 0)
f.groupBy("category", "WEEK").agg(F.sum("dollar_sales").alias("sales")).withColumn(
    "rolling_mean", F.avg("sales").over(w)
).withColumn("observed_weeks", F.count("*").over(w)).filter("WEEK BETWEEN 217 AND 222").orderBy(
    "category", "WEEK"
).show(
    truncate=False
)
print("4. DISTRIBUTED PLAN", flush=True)
t.explain("formatted")
print(
    "DEMO_SUCCEEDED",
    json.dumps(
        {
            "application_id": s.sparkContext.applicationId,
            "query_seconds": time.perf_counter() - start,
        }
    ),
    flush=True,
)
s.stop()
