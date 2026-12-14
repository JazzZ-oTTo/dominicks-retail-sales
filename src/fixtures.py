"""Small adversarial data for meaningful pipeline edge cases."""

import argparse, csv, json, subprocess, sys
from pathlib import Path


def make(root):
    root.mkdir(parents=True, exist_ok=False)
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

    def row(week, move=6, qty=3, price=2, store=2, upc=123, ok=1):
        return [
            store,
            upc,
            week,
            move,
            qty,
            price,
            "",
            20,
            ok,
            "4000000000000000",
            "4034000000000000",
        ]

    records = [
        row(1),
        row(1),
        row(2, move=0, price=0),
        row(6),
        row(7, move=1),
        row(7, move=2),
        row(8, qty=0),
        row(9, move=-1),
        row(10, price=-1),
        row(11, price=0),
        row(12, ok=0),
        row(13, store="."),
        row(14, price="."),
        row(15, upc=124),
        row(16, upc=125),
    ]
    for cat in ["sdr", "coo"]:
        with (root / ("w" + cat + ".csv")).open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(records)
        with (root / ("upc" + cat + ".csv")).open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["COM_CODE", "UPC", "DESCRIP", "SIZE", "CASE", "NITEM"])
            w.writerow([1, 123, "Fixture", "1 OZ", 1, 1])
            w.writerow([1, 124, "", "", 1, 1])


def check(ev):
    def read(name):
        with (ev / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    cats = read("categories")
    quality = read("quality")
    weekly = read("weekly")
    meta = read("metadata_quality")
    checks = {
        "bundle_and_totals": all(
            int(r["rows"]) == 5 and int(r["units"]) == 24 and float(r["sales"]) == 16 for r in cats
        ),
        "overlapping_rejections": all(int(r["rejected_union"]) == 7 for r in quality),
        "conflicting_keys": all(int(r["conflict_rows"]) == 2 for r in read("conflicts")),
        "exact_duplicate": all(int(r["count"]) == 8 for r in read("before_dedup"))
        and all(int(r["count"]) == 7 for r in read("after_exact_dedup")),
        "zero_movement_retained": all(int(r["zero_move_rows"]) == 1 for r in cats),
        "gap_aware_window": all(int(r["observed_weeks"]) == 1 for r in weekly if r["WEEK"] == "6"),
        "missing_description_is_not_unmatched": all(
            int(r["unmatched_rows"]) == 1 and int(r["matched_missing_description_rows"]) == 1
            for r in meta
        ),
        "left_join_conserves_totals": json.loads((ev / "join_audit.json").read_text())["conserved"],
    }
    assert all(checks.values()), checks
    (ev / "fixture_validation.json").write_text(
        json.dumps({"passed": True, "checks": checks}, indent=2)
    )
    print("FIXTURES_PASSED", checks)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["make", "check"])
    p.add_argument("path")
    a = p.parse_args()
    make(Path(a.path)) if a.action == "make" else check(Path(a.path))
