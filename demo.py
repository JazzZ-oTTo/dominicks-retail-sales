"""Quick live demo over the full curated dataset; run with spark-submit."""

import argparse
from pyspark.sql import SparkSession, functions as F, Window

p = argparse.ArgumentParser()
p.add_argument("--curated", required=True)
a = p.parse_args()
s = SparkSession.builder.appName("Dominicks-Live-Demo").getOrCreate()
s.sparkContext.setLogLevel("WARN")
f = s.read.parquet(a.curated)
f.createOrReplaceTempView("sales")
print("FULL-DATA CATEGORY TOTALS")
s.sql(
    "SELECT category, count(*) rows, sum(MOVE) units, round(sum(dollar_sales),2) nominal_usd FROM sales GROUP BY category ORDER BY category"
).show(truncate=False)
print("TOP FIVE UPCs IN EACH CATEGORY")
t = s.sql(
    "SELECT category, UPC, DESCRIP, SIZE, sum(dollar_sales) sales FROM sales GROUP BY category, UPC, DESCRIP, SIZE"
)
t.withColumn(
    "rank", F.row_number().over(Window.partitionBy("category").orderBy(F.desc("sales")))
).filter("rank<=5").orderBy("category", "rank").show(truncate=False)
print("FOUR-WEEK NUMERIC RANGE, INCLUDING COVERAGE")
w = f.groupBy("category", "WEEK").agg(F.sum("dollar_sales").alias("sales"))
rng = Window.partitionBy("category").orderBy("WEEK").rangeBetween(-3, 0)
w.withColumn("rolling_mean", F.avg("sales").over(rng)).withColumn(
    "observed_weeks", F.count("*").over(rng)
).filter("WEEK between 217 and 222").orderBy("category", "WEEK").show(truncate=False)
print("PHYSICAL PLAN: PARQUET SCAN, HASH AGGREGATE AND EXCHANGE")
t.explain("formatted")
s.stop()
