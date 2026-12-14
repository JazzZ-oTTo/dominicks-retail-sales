"""Reconcile arithmetic and window coverage in compact exported analysis tables."""

import csv
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(name):
    with (ROOT / "evidence/full" / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def main():
    weekly = read("weekly")
    complete = {}
    for category in ["sdr", "coo"]:
        observations = {int(r["WEEK"]): r for r in weekly if r["category"] == category}
        complete[category] = 0
        for week, row in observations.items():
            prior = [
                Decimal(observations[t]["sales"])
                for t in range(week - 3, week + 1)
                if t in observations
            ]
            assert len(prior) == int(row["observed_weeks"])
            exact = sum(prior) / len(prior)
            assert abs(Decimal(row["rolling_mean"]) - exact) <= Decimal("0.00000000005")
            complete[category] += len(prior) == 4
        for week in [220, 221, 222]:
            assert int(observations[week]["observed_weeks"]) < 4
    promotions = read("promotion_paired")
    prices = read("price_paired")
    for row in promotions:
        assert int(row["paired_groups"]) > 0
        assert int(row["coded_weeks"]) >= int(row["paired_groups"])
        assert int(row["blank_weeks"]) >= int(row["paired_groups"])
        assert (
            abs(float(row["coded_mean"]) - float(row["blank_mean"]) - float(row["difference"]))
            < 1e-9
        )
    for row in prices:
        assert int(row["paired_groups"]) > 0
        assert (
            abs(float(row["low_mean"]) - float(row["high_mean"]) - float(row["difference"])) < 1e-9
        )
    result = {
        "passed": True,
        "weekly_rows_checked": len(weekly),
        "complete_four_week_ranges": complete,
        "promotion_comparison_rows_checked": len(promotions),
        "price_comparison_rows_checked": len(prices),
        "scope": "Independent arithmetic and coverage checks on emitted compact analysis tables; "
        "not an independent recomputation of source-level price quantiles or group assignment",
    }
    (ROOT / "evidence/analysis_table_validation.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
