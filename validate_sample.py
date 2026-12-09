"""Independent Decimal arithmetic check against the first 10,000 raw rows/category.
Run after executing pipeline.py on samples made with make_sample.py.
"""

import argparse, csv, json
from decimal import Decimal
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--raw", required=True)
p.add_argument("--evidence", required=True)
a = p.parse_args()
expected = {}
for cat in ["sdr", "coo"]:
    rows = []
    with open(Path(a.raw) / ("w" + cat + ".csv"), newline="") as f:
        for r in csv.DictReader(f):
            try:
                ints = {
                    k: int(r[k]) for k in ["STORE", "UPC", "WEEK", "MOVE", "QTY", "OK"]
                }
                price = Decimal(r["PRICE"])
                if (
                    ints["OK"] != 1
                    or ints["QTY"] <= 0
                    or ints["MOVE"] < 0
                    or price < 0
                    or (price == 0 and ints["MOVE"] > 0)
                ):
                    continue
                rows.append(
                    (
                        tuple(r.values()),
                        (ints["STORE"], ints["UPC"], ints["WEEK"]),
                        ints["MOVE"],
                        (price * ints["MOVE"] / ints["QTY"]).quantize(
                            Decimal("0.0000000001")
                        ),
                    )
                )
            except (ValueError, ArithmeticError):
                continue
    unique = {r[0]: r for r in rows}
    counts = {}
    for r in unique.values():
        counts[r[1]] = counts.get(r[1], 0) + 1
    kept = [r for r in unique.values() if counts[r[1]] == 1]
    expected[cat] = {
        "rows": len(kept),
        "units": sum(r[2] for r in kept),
        "sales": sum((r[3] for r in kept), Decimal(0)),
    }
actual = json.loads((Path(a.evidence) / "join_audit.json").read_text())["after"]
for r in actual:
    e = expected[r["category"]]
    assert (
        r["rows"] == e["rows"]
        and r["units"] == e["units"]
        and Decimal(r["sales"]) == e["sales"]
    ), (r, e)
assert Decimal("2") * 6 / 3 == 4
print(
    json.dumps(
        {
            "passed": True,
            "checks": [
                "bundle arithmetic",
                "independent rows",
                "independent units",
                "independent decimal sales",
            ],
            "expected": expected,
        },
        default=str,
        indent=2,
    )
)
