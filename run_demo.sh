#!/usr/bin/env bash
set -euo pipefail
# Read-only live queries over the verified full-data run; no input/output overwrite.
cd "$(dirname "$0")"
CURATED=hdfs:///user/jw10014_nyu_edu/dominicks_rebuild/20261213_v1/full/curated
DEMO_USER=$(id -un)
if [[ "$DEMO_USER" == jw10014_nyu_edu ]]; then
  EVENTS=hdfs:///user/jw10014_nyu_edu/dominicks_rebuild/20261213_v1/events
else
  EVENTS="hdfs:///user/$DEMO_USER/dominicks_retail_demo_events"
fi
hdfs dfs -test -e "$CURATED/_SUCCESS"
hdfs dfs -mkdir -p "$EVENTS"
mkdir -p evidence
RUN_STAMP=$(date -u +%Y%m%dT%H%M%SZ)
spark-submit --master yarn --deploy-mode client --driver-memory 3g \
  --conf spark.dynamicAllocation.enabled=false \
  --conf spark.eventLog.enabled=true \
  --conf spark.eventLog.compress=false \
  --conf "spark.eventLog.dir=$EVENTS" \
  --num-executors 2 --executor-cores 2 --executor-memory 4g \
  src/demo.py --curated "$CURATED" 2>&1 \
  | tee "evidence/live_demo_${RUN_STAMP}.log"
