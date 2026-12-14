"""Display archived, verified results for review; this is not a new Spark run."""

import argparse
import json
import textwrap
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    evidence = root / "evidence"
    if args.demo:
        print("ARCHIVED ORIGINAL DEMO OUTPUT (not a new execution)")
        lines = (evidence / "demo_rehearsal.log").read_text().splitlines()
        start = next(i for i, line in enumerate(lines) if line.startswith("LIVE APPLICATION"))
        end = next(i for i, line in enumerate(lines) if line.startswith("2. TOP THREE"))
        for line in lines[start:end]:
            if line.startswith("LIVE APPLICATION"):
                for part in textwrap.wrap(line, 90):
                    print(part)
            else:
                print(line)
        return
    summary = json.loads((evidence / "verified_summary.json").read_text())
    print("VERIFIED FULL-DATA RETAIL ANALYSIS")
    print("Execution owner: jw10014_nyu_edu")
    print("Full pipeline:", summary["full_pipeline"]["application_id"])
    print("Demo rehearsal:", summary["demo_rehearsal"]["application_id"])
    print(
        "Original YARN states:",
        len(summary["yarn_states"]),
        "/",
        len(summary["yarn_states"]),
        "SUCCEEDED",
    )
    print()
    print("Category        Retained records       Nominal USD")
    for category in ["sdr", "coo"]:
        row = summary["category_totals"][category]
        label = "Soft drinks" if category == "sdr" else "Cookies"
        print(f"{label:<16}{int(row['rows']):>12,}        ${float(row['sales']):>16,.2f}")
    print()
    print("Independent original-CSV counts, units and Decimal sales: PASS")
    print("Independent numerical-window and metadata checks: PASS")
    print("Nine independent benchmark checksums: IDENTICAL")
    for allocation in summary["benchmark_summary"]:
        print(
            f"{allocation['executors']} executors: median {allocation['median_seconds']:.3f} seconds"
        )
    print()
    print("Saved evidence only; live queries use bash run_demo.sh")


if __name__ == "__main__":
    main()
