"""Create report figures from compact Spark outputs only."""

import argparse
from pathlib import Path
import pandas as pd, numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

p = argparse.ArgumentParser()
p.add_argument("--evidence", required=True)
p.add_argument("--out", required=True)
a = p.parse_args()
root = Path(a.evidence)
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titleweight": "bold",
        "figure.dpi": 180,
        "savefig.bbox": "tight",
    }
)
colors = {"sdr": "#176B87", "coo": "#B26937"}
names = {"sdr": "Soft drinks", "coo": "Cookies"}
weekly = pd.read_csv(root / "weekly.csv")
products = pd.read_csv(root / "products.csv")
paired = pd.read_csv(root / "price_paired.csv")
prom = pd.read_csv(root / "promotion_paired.csv")
fig, ax = plt.subplots(2, 1, figsize=(9, 5.8), sharex=True)
for cat, g in weekly.groupby("category"):
    g = g.set_index("WEEK").reindex(range(1, 400))
    ax[0].plot(g.index, g.sales / 1e6, color=colors[cat], alpha=0.35, linewidth=0.7)
    ax[0].plot(
        g.index,
        g.rolling_sales_mean.where(g.observed_weeks == 4) / 1e6,
        color=colors[cat],
        label=names[cat],
        linewidth=1.4,
    )
    ax[1].plot(g.index, g.stores, color=colors[cat], label=names[cat], linewidth=1)
ax[0].set(title="Weekly sales and reporting coverage", ylabel="Nominal USD (millions)")
ax[0].legend()
ax[1].set(ylabel="Contributing stores", xlabel="Dataset WEEK index (1-399)")
ax[1].set_ylim(0, 100)
fig.text(
    0.12,
    -0.01,
    "Thin lines: weekly totals. Thick lines: trailing four-week mean where all four weeks are observed.\nSource: cleaned Dominick's soft-drink and cookie files. Missing weeks remain gaps.",
    fontsize=8,
    color="#555555",
)
fig.tight_layout()
fig.savefig(out / "weekly.png")
plt.close(fig)
fig, axes = plt.subplots(2, 1, figsize=(8, 7))
for ax, cat in zip(axes, ["sdr", "coo"]):
    g = products[products.category == cat].nlargest(7, "sales").sort_values("sales")
    labels = g.DESCRIP + " (" + g.SIZE.fillna("") + ")\nUPC " + g.UPC.astype(str)
    ax.barh(labels, g.sales / 1e6, color=colors[cat])
    ax.set(title=names[cat], xlabel="Nominal sales (USD millions)")
    ax.tick_params(axis="y", labelsize=9)
fig.suptitle("Highest-selling UPCs by dollar sales", fontweight="bold")
fig.tight_layout()
fig.savefig(out / "products.png")
plt.close(fig)
fig, ax = plt.subplots(figsize=(8, 3.6))
x = np.arange(2)
w = 0.32
paired = paired.set_index("category").loc[["sdr", "coo"]]
ax.bar(
    x - w / 2,
    paired.low_mean_equal_weight,
    w,
    color="#176B87",
    label="Low within-group price band",
)
ax.bar(
    x + w / 2,
    paired.high_mean_equal_weight,
    w,
    color="#C2C9CE",
    label="High within-group price band",
)
ax.set_xticks(
    x,
    [
        names[c] + "\n" + f'n = {int(paired.loc[c,"paired_groups"]):,} pairs'
        for c in ["sdr", "coo"]
    ],
)
ax.set(
    ylabel="Mean units per observed week",
    title="Lower-price weeks have higher observed movement",
)
ax.legend(fontsize=9)
fig.text(
    0.12,
    -0.04,
    "Equal-weight store-UPC means among groups with both low and high price bands.\nPositive prices only. Approximate within-group terciles. Descriptive association, not a causal effect.",
    fontsize=8,
)
fig.tight_layout()
fig.savefig(out / "price.png")
plt.close(fig)
fig, axes = plt.subplots(1, 2, figsize=(8, 3.6), sharey=True)
for ax, cat in zip(axes, ["sdr", "coo"]):
    g = prom[prom.category == cat].set_index("SALE").loc[["B", "C", "S"]]
    x = np.arange(3)
    ax.bar(
        x - 0.17,
        g.coded_mean_equal_weight,
        0.34,
        color=colors[cat],
        label="Recorded code",
    )
    ax.bar(
        x + 0.17,
        g.blank_mean_equal_weight,
        0.34,
        color="#C2C9CE",
        label="Blank code, paired groups",
    )
    ax.set_xticks(x, ["B: Bonus Buy", "C: Coupon", "S: Reduction"], fontsize=8)
    ax.set_title(names[cat])
    ax.legend(fontsize=7)
axes[0].set_ylabel("Mean units per observed week")
fig.suptitle("Recorded promotions and paired blank-code weeks", fontweight="bold")
fig.tight_layout()
fig.savefig(out / "promotions.png")
plt.close(fig)
# Standalone machine-readable summaries used by report text.
summary = {}
for cat, g in products.groupby("category"):
    top = g.nlargest(5, "sales")
    summary[cat] = {
        "top5_sales_share": float(top.sales.sum() / g.sales.sum()),
        "top_sales_upc": str(g.loc[g.sales.idxmax(), "UPC"]),
        "top_units_upc": str(g.loc[g.units.idxmax(), "UPC"]),
    }
import json

(out / "figure_summary.json").write_text(json.dumps(summary, indent=2))
