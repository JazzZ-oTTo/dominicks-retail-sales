"""Export an allowlisted, reproducible result bundle without reports or private logs."""

import argparse
import copy
import csv
import hashlib
import json
import re
import zipfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = "jw10014-20261213-v1"
RESOURCE_KEYS = {
    "spark.master", "spark.executor.instances", "spark.executor.cores", "spark.executor.memory",
    "spark.driver.memory", "spark.dynamicAllocation.enabled", "spark.sql.shuffle.partitions",
    "spark.sql.adaptive.enabled", "spark.sql.ansi.enabled", "spark.eventLog.enabled", "spark.eventLog.dir",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def resources(record):
    result = copy.deepcopy(record)
    if "configuration" in result:
        result["configuration"] = {k: v for k, v in result["configuration"].items() if k in RESOURCE_KEYS}
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-evidence", type=Path, required=True)
    a = p.parse_args()
    source = a.source_evidence
    verified = json.loads((source / "verified_summary.json").read_text())
    assert verified["independent_full"]["passed"] and verified["all_nine_checksums_equal"]
    assert len(verified["yarn_states"]) == 11
    entries = {}
    origins = {}

    def add(name, data, original=None):
        entries[name] = data
        if original:
            origins[name] = {"original_sha256": sha(original.read_bytes()), "published_sha256": sha(data)}

    for path in sorted((source / "full").glob("*.csv")):
        add("evidence/full/" + path.name, path.read_bytes(), path)
    for name in ["join_audit.json", "schema.json", "progress.json", "independent_full_validation.json"]:
        path = source / "full" / name
        add("evidence/full/" + name, path.read_bytes(), path)
    full = resources(verified["full_pipeline"])
    add("evidence/full/execution.json", json_bytes(full), source / "full/execution.json")
    summary = copy.deepcopy(verified)
    summary["full_pipeline"] = full
    add("evidence/verified_summary.json", json_bytes(summary), source / "verified_summary.json")
    benchmark = [resources(r) for r in json.loads((source / "benchmark_results.json").read_text())]
    add("evidence/benchmark_results.json", json_bytes(benchmark), source / "benchmark_results.json")
    for name in ["source_manifest.json", "benchmark_order.json", "parquet_files.log",
                 "analysis_table_validation.json", "source_equivalence.json", "sample_independent.log"]:
        path = source / name
        add("evidence/" + name, path.read_bytes(), path)
    path = source / "fixture/fixture_validation.json"
    add("evidence/fixture/fixture_validation.json", path.read_bytes(), path)
    env = json.loads((source / "environment.json").read_text())
    add("evidence/environment.json", json_bytes({k: env[k] for k in ["user", "python", "hdfs_base"]}), source / "environment.json")
    team = json.loads((source / "team_access.json").read_text())
    team = {k: team[k] for k in ["scope", "after", "checked_at_utc", "passed", "verification"]}
    team["users"] = ["dc5902_nyu_edu", "bz3046_nyu_edu"]
    add("evidence/team_access.json", json_bytes(team), source / "team_access.json")
    raw_demo = (source / "demo_rehearsal.log").read_text()
    stdout = raw_demo[raw_demo.index("LIVE APPLICATION"):]
    stdout = re.sub(r"hdfs://[^/\s\]]+/", "hdfs:///", stdout)
    stdout = "PUBLIC STDOUT EXCERPT; internal HDFS host authority normalized. Numeric output unchanged.\n" + stdout
    add("evidence/demo_rehearsal.log", stdout.encode(), source / "demo_rehearsal.log")
    for name in ["join_plan.txt", "window_plan.txt"]:
        path = source / "full" / name
        text = re.sub(r"hdfs://[^/\s\]]+/", "hdfs:///", path.read_text())
        add("evidence/full/" + name, text.encode(), path)
    for item in sorted(source.glob("benchmark_*/benchmark.json")):
        data = resources(json.loads(item.read_text()))
        add(str(Path("evidence") / item.parent.name / item.name), json_bytes(data), item)
    figures = source.parent / "figures"
    for name in ["products", "weekly", "price", "promotions", "benchmark"]:
        path = figures / (name + ".png")
        add("figures/" + path.name, path.read_bytes(), path)
    provenance = {
        "release_id": RELEASE,
        "scope": "Completed full-data run, 9 fresh benchmark applications, independent full-source checks and the archived demo rehearsal",
        "public_export_policy": "Runtime configurations limited to resource keys; environment/ACL metadata minimized; demo stdout excerpted; internal HDFS authorities normalized. All numeric results are unchanged. Reports, screenshots, raw data, credentials and full event logs are excluded.",
        "files": origins,
    }
    add("evidence/public_provenance_manifest.json", json_bytes(provenance))
    archive = ROOT / "project_artifacts.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(entries.items()):
            assert not name.lower().endswith((".pdf", ".pptx", ".docx"))
            z.writestr(name, data)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    for name, data in entries.items():
        if name.startswith("evidence/full/") and name.endswith(".csv"):
            (results / Path(name).name).write_bytes(data)
    for output, key in [
        ("verification_summary.json", "evidence/verified_summary.json"),
        ("benchmark_results.json", "evidence/benchmark_results.json"),
        ("benchmark_order.json", "evidence/benchmark_order.json"),
        ("independent_full_validation.json", "evidence/full/independent_full_validation.json"),
        ("public_provenance_manifest.json", "evidence/public_provenance_manifest.json"),
    ]:
        (results / output).write_bytes(entries[key])
    release = {
        "release_id": RELEASE,
        "repository": "https://github.com/JazzZ-oTTo/dominicks-retail-sales",
        "execution_owner": "jw10014_nyu_edu",
        "cluster_working_directory": "/home/jw10014_nyu_edu/retail_sales_20261213",
        "hdfs_base": env["hdfs_base"],
        "curated": "hdfs:///user/jw10014_nyu_edu/dominicks_rebuild/20261213_v1/full/curated",
        "full_application_id": full["application_id"],
        "full_pipeline_seconds": full["seconds"],
        "benchmark_scope": "raw CSV parsing, validation, deduplication/conflict handling, product join, store-week aggregation and numeric range windows; excludes acquisition, startup, artifact writes and price/promotion analysis",
        "benchmark_median_seconds": {str(r["executors"]): r["median_seconds"] for r in verified["benchmark_summary"]},
        "artifact_bytes": archive.stat().st_size,
        "artifact_sha256": sha(archive.read_bytes()),
    }
    (ROOT / "release.json").write_bytes(json_bytes(release))
    write_results_doc(verified)
    print("PUBLIC_RESULT_BUNDLE", archive.stat().st_size, release["artifact_sha256"])


def write_results_doc(verified):
    def table(rows):
        return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in rows[:1]) + "\n" + "| " + " | ".join("---" for _ in rows[0]) + " |\n" + "\n".join("| " + " | ".join(map(str, r)) + " |" for r in rows[1:]) + "\n"

    def read(name):
        with (ROOT / "results" / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    lines = ["# Current verified results", "", "Release: `jw10014-20261213-v1`. Values below come from the current result files. Sales are nominal USD over all observed weeks, not annual chain revenue.", ""]
    cats = read("categories")
    lines += ["## Category totals", "", table([["Category", "Rows", "Stores", "UPCs", "Weeks", "Selling units", "Nominal USD"]] + [[r[k] for k in ["category", "rows", "stores", "products", "weeks", "units", "sales"]] for r in cats])]
    lines += ["## Common observed store-week support", "", table([["Category", "Store-week pairs", "Units", "Nominal USD"]] + [[r[k] for k in ["category", "store_weeks", "units", "sales"]] for r in read("common_support")])]
    lines += ["## Metadata quality", "", table([["Category", "Unmatched rows", "Matched rows with missing description"]] + [[r[k] for k in ["category", "unmatched_rows", "matched_missing_description_rows"]] for r in read("metadata_quality")])]
    products = read("products")
    lines += ["## Top five UPCs by sales in each category", ""]
    for c in ["sdr", "coo"]:
        top = sorted((r for r in products if r["category"] == c), key=lambda r: Decimal(r["sales"]), reverse=True)[:5]
        lines += ["### " + c, "", table([["UPC", "Description", "Size", "Units", "Nominal USD"]] + [[r[k] for k in ["UPC", "DESCRIP", "SIZE", "units", "sales"]] for r in top])]
    lines += ["## Paired price comparisons", "", table([["Category", "Eligible store-UPC groups", "Low-price mean units", "High-price mean units"]] + [[r[k] for k in ["category", "paired_groups", "low_mean", "high_mean"]] for r in read("price_paired")])]
    lines += ["## Paired promotion comparisons", "", table([["Category", "Code", "Paired groups", "Coded-week mean units", "Paired blank-week mean units"]] + [[r[k] for k in ["category", "SALE", "paired_groups", "coded_mean", "blank_mean"]] for r in read("promotion_paired")])]
    lines += ["Blank SALE means unknown promotion reporting status. Pairing aligns store and UPC identity, not seasonality or demand. These are descriptive associations.", "", "## Execution", "", "Full pipeline: `" + verified["full_pipeline"]["application_id"] + "`, " + str(verified["full_pipeline"]["seconds"]) + " seconds after Spark initialization. All 11 audited YARN applications succeeded.", "", table([["Executors", "Three query trials (s)", "Median (s)"]] + [[r["executors"], ", ".join(f"{t:.6f}" for t in r["trials_seconds"]), f"{r['median_seconds']:.6f}"] for r in verified["benchmark_summary"]]), "Each trial is a fresh application over the raw CSV workload. Do not label these timings as a curated-only query or a complete end-to-end pipeline time. OS/HDFS cache state and shared-cluster contention were not controlled.", ""]
    (ROOT / "docs/RESULTS.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
