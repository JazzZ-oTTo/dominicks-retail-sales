"""Read curated Parquet in bounded Arrow batches; compare decimal PRICE to IEEE hex.
Uses double precision only for the sensitivity difference, not reported sales totals.
"""

import argparse, json
from pathlib import Path
import numpy as np
import pyarrow.dataset as ds

p = argparse.ArgumentParser()
p.add_argument("--curated", required=True)
p.add_argument("--output", required=True)
a = p.parse_args()
result = {}
for cat in ["sdr", "coo"]:
    total = 0.0
    absdelta = 0.0
    maxdiff = 0.0
    n = 0
    zero = 0
    unitszero = 0
    d = ds.dataset(str(Path(a.curated) / ("category=" + cat)), format="parquet")
    for b in d.to_batches(
        columns=["PRICE", "PRICE_HEX", "MOVE", "QTY"], batch_size=200000
    ):
        price = np.array(b.column("PRICE").to_pylist(), dtype=float)
        hexprice = np.frombuffer(
            bytes.fromhex("".join(b.column("PRICE_HEX").to_pylist())), dtype=">f8"
        )
        move = b.column("MOVE").to_numpy()
        qty = b.column("QTY").to_numpy()
        delta = (hexprice - price) * move / qty
        total += float(delta.sum())
        absdelta += float(np.abs(delta).sum())
        maxdiff = max(maxdiff, float(np.max(np.abs(hexprice - price))))
        n += len(b)
        zero += int((price == 0).sum())
        unitszero += int(move[price == 0].sum())
    result[cat] = {
        "rows": n,
        "hex_minus_decimal_sales_usd": total,
        "sum_absolute_row_sales_difference_usd": absdelta,
        "max_bundle_price_difference_usd": maxdiff,
        "zero_price_rows": zero,
        "zero_price_units": unitszero,
    }
Path(a.output).write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2))
