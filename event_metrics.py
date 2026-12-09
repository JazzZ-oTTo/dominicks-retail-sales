"""Summarize Spark JSON event logs, counting successful task attempts separately."""

import argparse, json
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("log")
p.add_argument("--output", required=True)
a = p.parse_args()
r = {
    "successful_tasks": 0,
    "failed_tasks": 0,
    "input_bytes": 0,
    "shuffle_read_bytes": 0,
    "shuffle_write_bytes": 0,
    "memory_spill_bytes": 0,
    "disk_spill_bytes": 0,
    "executor_ids": [],
}
ex = set()
starts = []
ends = []
appstart = None
append = None
with open(a.log) as f:
    for line in f:
        e = json.loads(line)
        kind = e.get("Event")
        if kind == "SparkListenerApplicationStart":
            appstart = e.get("Timestamp")
        if kind == "SparkListenerApplicationEnd":
            append = e.get("Timestamp")
        if kind == "SparkListenerExecutorAdded":
            ex.add(e["Executor ID"])
        if kind == "SparkListenerTaskEnd":
            info = e.get("Task Info", {})
            m = e.get("Task Metrics", {})
            good = e.get("Task End Reason", {}).get("Reason") == "Success"
            if not good:
                r["failed_tasks"] += 1
                continue
            r["successful_tasks"] += 1
            starts.append(info["Launch Time"])
            ends.append(info["Finish Time"])
            r["input_bytes"] += m.get("Input Metrics", {}).get("Bytes Read", 0)
            sr = m.get("Shuffle Read Metrics", {})
            r["shuffle_read_bytes"] += sr.get("Remote Bytes Read", 0) + sr.get(
                "Local Bytes Read", 0
            )
            r["shuffle_write_bytes"] += m.get("Shuffle Write Metrics", {}).get(
                "Shuffle Bytes Written", 0
            )
            r["memory_spill_bytes"] += m.get("Memory Bytes Spilled", 0)
            r["disk_spill_bytes"] += m.get("Disk Bytes Spilled", 0)
r["executor_ids"] = sorted(ex)
r["task_span_seconds"] = (max(ends) - min(starts)) / 1000 if starts else None
r["application_seconds"] = (append - appstart) / 1000 if append and appstart else None
Path(a.output).write_text(json.dumps(r, indent=2))
print(json.dumps(r, indent=2))
