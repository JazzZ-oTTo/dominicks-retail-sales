"""Independent CSV/Decimal verification of a bounded run; no Spark imports."""

import argparse
import csv
import json
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path


def expected(path):
    valid = {}
    with path.open(encoding="cp1252", newline="") as f:
        for r in csv.DictReader(f):
            try:
                n = {k: int(r[k]) for k in ["STORE", "UPC", "WEEK", "MOVE", "QTY", "OK"]}
                price = Decimal(r["PRICE"]).quantize(Decimal(".000001"), rounding=ROUND_HALF_UP)
                if (
                    not price.is_finite()
                    or n["OK"] != 1
                    or n["QTY"] <= 0
                    or n["MOVE"] < 0
                    or price < 0
                    or (price == 0 and n["MOVE"] > 0)
                ):
                    continue
                normalized = tuple(n[k] if k in n else price if k == "PRICE" else r[k] for k in r)
                key = tuple(n[k] for k in ["STORE", "UPC", "WEEK"])
                with localcontext() as ctx:
                    ctx.prec = 60
                    sales = (price * n["MOVE"] / n["QTY"]).quantize(
                        Decimal(".0000000001"), rounding=ROUND_HALF_UP
                    )
                valid[normalized] = (key, n["MOVE"], sales)
            except (ValueError, ArithmeticError, TypeError):
                continue
    counts = Counter(x[0] for x in valid.values())
    kept = [x for x in valid.values() if counts[x[0]] == 1]
    return {
        "rows": len(kept),
        "units": sum(x[1] for x in kept),
        "sales": str(sum((x[2] for x in kept), Decimal(0))),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw", required=True)
    p.add_argument("--evidence", required=True)
    a = p.parse_args()
    ev = Path(a.evidence)
    actual = json.loads((ev / "join_audit.json").read_text())["after"]
    results = {}
    for r in actual:
        e = expected(Path(a.raw) / ("w" + r["category"] + ".csv"))
        assert (
            r["rows"] == e["rows"]
            and r["units"] == e["units"]
            and Decimal(r["sales"]) == Decimal(e["sales"])
        ), (r, e)
        results[r["category"]] = e
    (ev / "independent_validation.json").write_text(
        json.dumps(
            {
                "passed": True,
                "expected": results,
                "method": "Independent Python csv and Decimal; normalized exact deduplication and conflict rejection",
            },
            indent=2,
        )
    )
    print("INDEPENDENT_VALIDATION_PASSED", json.dumps(results))


if __name__ == "__main__":
    main()
