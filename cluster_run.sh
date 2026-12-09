#!/usr/bin/env bash
set -euo pipefail
# Run from the extracted project directory on the Dataproc master.
# A fresh run ID prevents accidental overwrites of earlier evidence.
RUN_ID=${1:-$(date -u +%Y%m%dT%H%M%SZ)}
CLUSTER_USER=$(id -un)
BASE=/user/${CLUSTER_USER}/dominicks_sales
SCRATCH=/tmp/${CLUSTER_USER}_dominicks_${RUN_ID}
mkdir -p "$SCRATCH/raw" "evidence/$RUN_ID"
python3 download.py --out "$SCRATCH/raw" | tee "evidence/$RUN_ID/download.log"
hdfs dfs -mkdir -p "$BASE/raw" "$BASE/events"
for source in "$SCRATCH"/raw/*.csv; do
 if ! hdfs dfs -test -e "$BASE/raw/$(basename "$source")"; then hdfs dfs -put "$source" "$BASE/raw/"; fi
done
cp "$SCRATCH/raw/manifest.json" "evidence/$RUN_ID/manifest.json"
spark-submit --master yarn --deploy-mode client --driver-memory 4g \
 --conf spark.dynamicAllocation.enabled=false --num-executors 2 \
 --executor-cores 2 --executor-memory 4g \
 --conf spark.eventLog.enabled=true --conf spark.eventLog.dir="hdfs://$BASE/events" \
 pipeline.py --raw "hdfs://$BASE/raw" --out "hdfs://$BASE/runs/$RUN_ID" \
 --evidence "evidence/$RUN_ID" 2>&1 | tee "evidence/$RUN_ID/spark.log"
