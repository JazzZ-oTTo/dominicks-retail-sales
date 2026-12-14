"""Stream every original row with Python Decimal, independently of Spark expressions.

This reconciles filtered totals only when Spark's global duplicate/conflict audits
show zero removals; that precondition is checked explicitly, not assumed.
"""

import argparse, csv, json, struct, time
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 60


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw", required=True)
    p.add_argument("--evidence", required=True)
    a = p.parse_args()
    ev = Path(a.evidence)
    start = time.perf_counter()

    def rows(name):
        with (ev / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    bef = {r["category"]: r["count"] for r in rows("before_dedup")}
    aft = {r["category"]: r["count"] for r in rows("after_exact_dedup")}
    assert bef == aft and not rows(
        "conflicts"
    ), "Full streaming checker requires no valid duplicates/conflicts"
    actual = {r["category"]: r for r in json.loads((ev / "join_audit.json").read_text())["after"]}
    out = {}
    for cat in ["sdr", "coo"]:
        result = {
            "source_rows": 0,
            "rows": 0,
            "units": 0,
            "sales": Decimal(0),
            "matched": 0,
            "unmatched": 0,
            "missing_description": 0,
            "zero_move": 0,
            "hex_sales_delta": 0.0,
            "absolute_hex_sales_delta": 0.0,
        }
        price_cache = {}
        store_weeks = {}
        with (Path(a.raw) / ("upc" + cat + ".csv")).open(encoding="cp1252", newline="") as f:
            dim = {str(int(r["UPC"])): r for r in csv.DictReader(f)}
        with (Path(a.raw) / ("w" + cat + ".csv")).open(encoding="cp1252", newline="") as f:
            for r in csv.DictReader(f):
                result["source_rows"] += 1
                try:
                    n = {k: int(r[k]) for k in ["STORE", "UPC", "WEEK", "MOVE", "QTY", "OK"]}
                    if r["PRICE"] not in price_cache:
                        price_cache[r["PRICE"]] = Decimal(r["PRICE"]).quantize(
                            Decimal(".000001"), rounding=ROUND_HALF_UP
                        )
                    price = price_cache[r["PRICE"]]
                    if (
                        not price.is_finite()
                        or n["OK"] != 1
                        or n["QTY"] <= 0
                        or n["MOVE"] < 0
                        or price < 0
                        or (price == 0 and n["MOVE"] > 0)
                    ):
                        continue
                    sales = (price * n["MOVE"] / n["QTY"]).quantize(
                        Decimal(".0000000001"), rounding=ROUND_HALF_UP
                    )
                except (ValueError, ArithmeticError, TypeError):
                    continue
                result["rows"] += 1
                result["units"] += n["MOVE"]
                result["sales"] += sales
                key = (n["STORE"], n["WEEK"])
                store_weeks[key] = store_weeks.get(key, Decimal(0)) + sales
                result["zero_move"] += n["MOVE"] == 0
                match = dim.get(str(n["UPC"]))
                result["matched"] += match is not None
                result["unmatched"] += match is None
                result["missing_description"] += match is not None and not match["DESCRIP"].strip()
                if n["MOVE"] and r["PRICE_HEX"]:
                    binary = struct.unpack(">d", bytes.fromhex(r["PRICE_HEX"]))[0]
                    delta = (binary - float(price)) * n["MOVE"] / n["QTY"]
                    result["hex_sales_delta"] += delta
                    result["absolute_hex_sales_delta"] += abs(delta)
        result["rolling_checksum"] = sum(
            (
                sum(
                    (store_weeks.get((store, week - offset), Decimal(0)) for offset in range(4)),
                    Decimal(0),
                )
                for store, week in store_weeks
            ),
            Decimal(0),
        )
        result["observed_checksum"] = sum(
            sum((store, week - offset) in store_weeks for offset in range(4))
            for store, week in store_weeks
        )
        ref = actual[cat]
        assert (
            result["rows"] == ref["rows"]
            and result["units"] == ref["units"]
            and result["sales"] == Decimal(ref["sales"])
        ), (cat, result, ref)
        out[cat] = result
        print("FULL_STREAM_VERIFIED", cat, json.dumps(result, default=str), flush=True)
    record = {
        "passed": True,
        "seconds": time.perf_counter() - start,
        "method": "All original rows streamed with independent csv and Decimal; source metadata checked separately; no valid dedup/conflict removals verified as precondition",
        "categories": out,
    }
    (ev / "independent_full_validation.json").write_text(json.dumps(record, default=str, indent=2))


if __name__ == "__main__":
    main()
