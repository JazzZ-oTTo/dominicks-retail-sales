"""Collect original YARN status/event evidence and reconcile compact result files."""

import argparse, csv, hashlib, json, statistics, subprocess, time, zipfile
from decimal import Decimal
from pathlib import Path


def read_csv(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def event_summary(path):
    metrics = {
        "successful_tasks": 0,
        "failed_tasks": 0,
        "input_bytes": 0,
        "shuffle_read_bytes": 0,
        "shuffle_write_bytes": 0,
        "memory_spill_bytes": 0,
        "disk_spill_bytes": 0,
        "executor_ids": [],
    }
    executors = set()
    launch = []
    finish = []
    appstart = None
    append = None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for line in f:
            h.update(line)
            e = json.loads(line)
            kind = e.get("Event")
            if kind == "SparkListenerApplicationStart":
                appstart = e.get("Timestamp")
            if kind == "SparkListenerApplicationEnd":
                append = e.get("Timestamp")
            if kind == "SparkListenerExecutorAdded":
                executors.add(e["Executor ID"])
            if kind == "SparkListenerTaskEnd":
                if e.get("Task End Reason", {}).get("Reason") != "Success":
                    metrics["failed_tasks"] += 1
                    continue
                metrics["successful_tasks"] += 1
                m = e.get("Task Metrics", {})
                info = e["Task Info"]
                launch.append(info["Launch Time"])
                finish.append(info["Finish Time"])
                metrics["input_bytes"] += m.get("Input Metrics", {}).get("Bytes Read", 0)
                sr = m.get("Shuffle Read Metrics", {})
                metrics["shuffle_read_bytes"] += sr.get("Remote Bytes Read", 0) + sr.get(
                    "Local Bytes Read", 0
                )
                metrics["shuffle_write_bytes"] += m.get("Shuffle Write Metrics", {}).get(
                    "Shuffle Bytes Written", 0
                )
                metrics["memory_spill_bytes"] += m.get("Memory Bytes Spilled", 0)
                metrics["disk_spill_bytes"] += m.get("Disk Bytes Spilled", 0)
    metrics["executor_ids"] = sorted(executors)
    metrics["log_sha256"] = h.hexdigest()
    metrics["log_bytes"] = path.stat().st_size
    if appstart and append:
        metrics["application_seconds"] = (append - appstart) / 1000
    if launch:
        metrics["task_span_seconds"] = (max(finish) - min(launch)) / 1000
    if launch and appstart:
        metrics["startup_to_first_task_seconds"] = (min(launch) - appstart) / 1000
    return metrics


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    a = p.parse_args()
    root = Path(a.root)
    ev = root / "evidence"
    full = ev / "full"
    env = json.loads((ev / "environment.json").read_text())
    base = env["hdfs_base"]
    fullrun = json.loads((full / "execution.json").read_text())
    bench = json.loads((ev / "benchmark_results.json").read_text())
    demo_lines = [
        line.split(" ", 1)[1]
        for line in (ev / "demo_rehearsal.log").read_text().splitlines()
        if line.startswith("DEMO_SUCCEEDED ")
    ]
    assert len(demo_lines) == 1
    demo = json.loads(demo_lines[0])
    assert len(bench) == 9 and len({x["application_id"] for x in bench}) == 9
    assert all(x["checksums"] == bench[0]["checksums"] for x in bench)
    cats = {r["category"]: r for r in read_csv(full / "categories.csv")}
    reconciliation = {}
    for cat, summary in cats.items():
        checks = {}
        for name in ["products", "weekly"]:
            rows = [r for r in read_csv(full / (name + ".csv")) if r["category"] == cat]
            checks[name] = {
                "units": sum(int(r["units"]) for r in rows),
                "sales": str(sum((Decimal(r["sales"]) for r in rows), Decimal(0))),
            }
            assert checks[name]["units"] == int(summary["units"]) and Decimal(
                checks[name]["sales"]
            ) == Decimal(summary["sales"])
        reconciliation[cat] = checks
    logroot = ev / "event_logs"
    logroot.mkdir(exist_ok=True)
    events = {}
    statuses = {}
    for app in [fullrun["application_id"], demo["application_id"]] + [
        x["application_id"] for x in bench
    ]:
        dest = logroot / app
        if not dest.exists():
            subprocess.run(["hdfs", "dfs", "-get", base + "/events/" + app, str(dest)], check=True)
        events[app] = event_summary(dest)
        status = subprocess.run(
            ["yarn", "application", "-status", app],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=True,
        ).stdout
        (ev / (app + ".status.txt")).write_text(status)
        assert "SUCCEEDED" in status, status
        statuses[app] = "SUCCEEDED"
    benchmark = []
    for n in [1, 2, 4]:
        trials = [x for x in bench if x["executors"] == n]
        assert len(trials) == 3
        for r in trials:
            assert len(events[r["application_id"]]["executor_ids"]) == n
        benchmark.append(
            {
                "executors": n,
                "trials_seconds": [x["seconds"] for x in trials],
                "median_seconds": statistics.median(x["seconds"] for x in trials),
                "apps": [x["application_id"] for x in trials],
            }
        )
    independent = json.loads((full / "independent_full_validation.json").read_text())
    for trial in bench:
        for check in trial["checksums"]:
            original = independent["categories"][check["category"]]
            assert check["rows"] == original["rows"]
            assert check["units"] == original["units"]
            assert Decimal(check["sales"]) == Decimal(original["sales"])
            assert check["matched"] == original["matched"]
            assert Decimal(check["rolling_checksum"]) == Decimal(original["rolling_checksum"])
            assert check["observed_checksum"] == original["observed_checksum"]
    metadata = read_csv(full / "metadata_quality.csv")
    for r in metadata:
        check = independent["categories"][r["category"]]
        assert int(r["unmatched_rows"]) == check["unmatched"]
        assert int(r["matched_missing_description_rows"]) == check["missing_description"]
    for cat, summary in cats.items():
        promo = [r for r in read_csv(full / "promotion_coverage.csv") if r["category"] == cat]
        assert sum(int(r["rows"]) for r in promo) == int(summary["rows"])
        assert sum(int(r["units"]) for r in promo) == int(summary["units"])
        assert sum((Decimal(r["sales"]) for r in promo), Decimal(0)) == Decimal(summary["sales"])
    parquet_sizes = []
    for line in (ev / "parquet_files.log").read_text().splitlines():
        parts = line.split()
        if len(parts) >= 8 and parts[0].startswith("-") and parts[-1].endswith(".parquet"):
            parquet_sizes.append(int(parts[4]))
    assert parquet_sizes
    layout = {
        "files": len(parquet_sizes),
        "bytes": sum(parquet_sizes),
        "min_file_bytes": min(parquet_sizes),
        "max_file_bytes": max(parquet_sizes),
    }
    result = {
        "verified_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "full_pipeline": fullrun,
        "demo_rehearsal": demo,
        "category_totals": cats,
        "summary_reconciliation": reconciliation,
        "benchmark_summary": benchmark,
        "all_nine_checksums_equal": True,
        "yarn_states": statuses,
        "event_metrics": events,
        "independent_full": independent,
        "metadata_quality": metadata,
        "parquet_layout": layout,
    }
    (ev / "verified_summary.json").write_text(json.dumps(result, indent=2))
    # Keep full event logs on the cluster; preserve their hashes and summaries locally.
    package = root / "retail_evidence.zip"
    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(ev.rglob("*")):
            if f.is_file() and "event_logs" not in f.parts:
                z.write(f, f.relative_to(root))
        for f in sorted((root / "src").glob("*.py")):
            z.write(f, f.relative_to(root))
    print(
        "EVIDENCE_PACKAGE",
        str(package),
        "BYTES",
        package.stat().st_size,
        "SHA256",
        hashlib.sha256(package.read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    main()
