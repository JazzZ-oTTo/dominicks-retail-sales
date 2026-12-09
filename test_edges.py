"""End-to-end adversarial fixture: bundle arithmetic, overlaps, duplicates, conflicts,
zero movement, missing keys, and numeric-range rolling windows across gaps.
"""

import csv, json, os, subprocess, sys, tempfile
from pathlib import Path
import pandas as pd

root = Path(tempfile.mkdtemp(prefix="dominicks_test_"))
raw = root / "raw"
raw.mkdir()
cols = [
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


def row(week, move=6, qty=3, price=2, ok=1, store=2):
    return [
        store,
        123,
        week,
        move,
        qty,
        price,
        "",
        "20",
        ok,
        "4000000000000000",
        "4034000000000000",
    ]


for c in ["sdr", "coo"]:
    rows = [
        row(1),
        row(1),
        row(2, 0, 1, 0),
        row(6),
        row(7, 1),
        row(7, 2),
        row(8, qty=0),
        row(9, move=-1),
        row(10, price=-1),
        row(11, price=0),
        row(12, ok=0),
        row(13, store="."),
        row(14, price="."),
    ]
    with (raw / f"w{c}.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)
    with (raw / f"upc{c}.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["COM_CODE", "UPC", "DESCRIP", "SIZE", "CASE", "NITEM"])
        w.writerow([1, 123, "Fixture product", "1 OZ", 1, 1])
cmd = [
    "spark-submit",
    "--master",
    "local[2]",
    "--driver-memory",
    "2g",
    str(Path(__file__).with_name("pipeline.py")),
    "--raw",
    str(raw),
    "--out",
    str(root / "run"),
    "--evidence",
    str(root / "evidence"),
    "--shuffle",
    "4",
]
subprocess.run(cmd, check=True)
ev = root / "evidence"
cats = pd.read_csv(ev / "categories.csv")
quality = pd.read_csv(ev / "quality.csv")
conf = pd.read_csv(ev / "conflicts.csv")
weeks = pd.read_csv(ev / "weekly.csv")
assert set(cats.rows) == {3} and set(cats.units) == {12} and set(cats.sales) == {8.0}
assert set(quality.rejected_union) == {7}
assert set(conf.conflict_rows) == {2}
assert set(weeks.loc[weeks.WEEK == 6, "observed_weeks"]) == {
    1
}, "Range window crossed gap"
assert set(pd.read_csv(ev / "before_dedup_counts.csv")["count"]) == {6}
assert set(pd.read_csv(ev / "after_exact_dedup_counts.csv")["count"]) == {5}
print("EDGE_TESTS_PASSED", json.dumps({"fixture": str(root), "checks": 7}))
