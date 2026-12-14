"""Generate report and figures only from this rebuild's verified execution evidence."""

import argparse, csv, html, json, math
from decimal import Decimal
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak,
    Table,
    TableStyle,
    Image,
    Preformatted,
    KeepTogether,
)
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "evidence"
OUT = ROOT / "delivery"
FIG = ROOT / "figures"
OUT.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)
PURPLE = "#57068C"
GOLD = "#B47700"
INK = "#202333"
GRAY = "#626875"
NAMES = {"sdr": "Soft drinks", "coo": "Cookies"}
COLORS = {"sdr": PURPLE, "coo": GOLD}


def rows(name):
    return pd.read_csv(EV / "full" / f"{name}.csv", dtype={"UPC": str})


def money(v):
    return "${:,.2f}".format(float(v))


def num(v):
    return "{:,}".format(int(v))


def figure(name, fn):
    fn()
    plt.savefig(FIG / (name + ".png"), dpi=190, bbox_inches="tight")
    plt.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repository-url", default="https://github.com/JazzZ-oTTo/dominicks-retail-sales")
    p.add_argument("--commit")
    p.add_argument("--figures-only", action="store_true")
    p.add_argument("--presentation-data-only", action="store_true")
    a = p.parse_args()
    evidence = None if a.figures_only else json.loads((EV / "verified_summary.json").read_text())
    if evidence is not None:
        assert evidence["independent_full"]["passed"]
    screenshots = EV / "screenshots"
    has_screenshots = all(
        (screenshots / name).exists() for name in ["execution_summary.jpg", "demo_output.jpg"]
    )
    cats = rows("categories").set_index("category")
    common = rows("common_support").set_index("category")
    quality = rows("quality").set_index("category")
    meta = rows("metadata_quality").set_index("category")
    prod = rows("products")
    weekly = rows("weekly")
    price = rows("price_paired").set_index("category")
    promo = rows("promotion_paired")
    source = json.loads((EV / "source_manifest.json").read_text())
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.labelcolor": INK,
            "text.color": INK,
            "axes.titleweight": "bold",
            "axes.edgecolor": "#B8BCC4",
        }
    )

    def product_plot():
        fig, axes = plt.subplots(2, 1, figsize=(9.0, 6.6))
        for ax, c in zip(axes, ["sdr", "coo"]):
            g = prod[prod.category == c].nlargest(5, "sales").sort_values("sales")
            labels = (
                g.DESCRIP.fillna("Description missing")
                + " ("
                + g.SIZE.fillna("size missing")
                + ")\nUPC "
                + g.UPC
            )
            ax.barh(labels, g.sales / 1e6, color=COLORS[c])
            ax.set(title=NAMES[c], xlabel="Historical nominal sales ($ millions)")
            ax.tick_params(axis="y", labelsize=9)
        fig.tight_layout(h_pad=2.2)

    figure("products", product_plot)

    def trend_plot():
        fig, axes = plt.subplots(2, 1, figsize=(9, 4.8), sharex=True)
        for c in ["sdr", "coo"]:
            g = weekly[weekly.category == c].set_index("WEEK").reindex(range(1, 400))
            axes[0].plot(g.index, g.sales / 1e6, color=COLORS[c], alpha=0.22, lw=0.8)
            axes[0].plot(
                g.index,
                g.rolling_mean.where(g.observed_weeks == 4) / 1e6,
                color=COLORS[c],
                lw=1.5,
                label=NAMES[c],
            )
            axes[1].plot(g.index, g.stores, color=COLORS[c], lw=1)
        axes[0].set(ylabel="Sales ($ millions)")
        axes[0].legend(frameon=False)
        axes[1].set(xlabel="Source WEEK index", ylabel="Contributing stores", ylim=(0, 100))
        fig.tight_layout()

    figure("weekly", trend_plot)

    def price_plot():
        fig, ax = plt.subplots(figsize=(8, 3.1))
        x = np.arange(2)
        ax.bar(
            x - 0.17,
            [price.loc[c, "low_mean"] for c in ["sdr", "coo"]],
            0.34,
            color=PURPLE,
            label="Low price band",
        )
        ax.bar(
            x + 0.17,
            [price.loc[c, "high_mean"] for c in ["sdr", "coo"]],
            0.34,
            color="#B9BDC7",
            label="High price band",
        )
        ax.set_xticks(
            x,
            [
                NAMES[c] + "\n" + num(price.loc[c, "paired_groups"]) + " matched store-UPC groups"
                for c in ["sdr", "coo"]
            ],
        )
        ax.set_ylabel("Mean units / observed week")
        ax.legend(frameon=False)
        fig.tight_layout()

    figure("price", price_plot)

    def promo_plot():
        fig, axes = plt.subplots(1, 2, figsize=(9, 3.1), sharey=True)
        for ax, c in zip(axes, ["sdr", "coo"]):
            g = promo[promo.category == c].set_index("SALE").loc[["B", "C", "S"]]
            x = np.arange(3)
            ax.bar(x - 0.17, g.coded_mean, 0.34, color=COLORS[c], label="Recorded promotion")
            ax.bar(x + 0.17, g.blank_mean, 0.34, color="#B9BDC7", label="Paired blank-code weeks")
            ax.set_xticks(x, ["B: Bonus Buy", "C: Coupon", "S: Reduction"], fontsize=8)
            ax.set_title(NAMES[c])
            ax.legend(frameon=False, fontsize=8)
        axes[0].set_ylabel("Mean selling units / observed week")
        fig.tight_layout()

    figure("promotions", promo_plot)
    if a.figures_only:
        print("ANALYSIS_FIGURES_BUILT", FIG)
        return

    def benchmark_plot():
        fig, ax = plt.subplots(figsize=(8, 3.0))
        b = evidence["benchmark_summary"]
        ax.bar(
            [str(x["executors"]) for x in b],
            [x["median_seconds"] for x in b],
            color=PURPLE,
            width=0.55,
        )
        for i, x in enumerate(b):
            ax.scatter(
                [i] * 3, x["trials_seconds"], facecolors="white", edgecolors=INK, s=36, zorder=5
            )
            ax.text(
                i, x["median_seconds"], f" {x['median_seconds']:.1f}s", ha="center", va="bottom"
            )
        ax.set(xlabel="Executors (2 cores and 4 GB each)", ylabel="Query time (seconds)")
        fig.tight_layout()

    figure("benchmark", benchmark_plot)
    # A presentation data file preserves the exact evidence behind editable charts.
    deck = {
        "leaders": [
            {
                "category": NAMES[c],
                "name": str(top.DESCRIP).title(),
                "upc": str(top.UPC),
                "size": str(top.SIZE),
                "sales_m": float(top.sales) / 1e6,
            }
            for c in ["sdr", "coo"]
            for _, top in prod[prod.category == c].nlargest(1, "sales").iterrows()
        ],
        "category": [
            {
                "category": NAMES[c],
                "sales_m": float(cats.loc[c, "sales"]) / 1e6,
                "common_m": float(common.loc[c, "sales"]) / 1e6,
                "rows": int(cats.loc[c, "rows"]),
            }
            for c in ["sdr", "coo"]
        ],
        "weekly": {
            c: [
                None if pd.isna(x) else float(x) / 1e6
                for x in weekly[weekly.category == c]
                .set_index("WEEK")
                .reindex(range(1, 400))
                .rolling_mean.where(
                    lambda x: weekly[weekly.category == c]
                    .set_index("WEEK")
                    .reindex(range(1, 400))
                    .observed_weeks
                    == 4
                )
            ]
            for c in ["sdr", "coo"]
        },
        "price": [
            {
                "category": NAMES[c],
                "low": float(price.loc[c, "low_mean"]),
                "high": float(price.loc[c, "high_mean"]),
                "pairs": int(price.loc[c, "paired_groups"]),
            }
            for c in ["sdr", "coo"]
        ],
        "promotion": [
            {
                k: (
                    float(v)
                    if k in ["coded_mean", "blank_mean", "difference"]
                    else int(v) if k == "paired_groups" else v
                )
                for k, v in r.items()
                if k
                in ["category", "SALE", "coded_mean", "blank_mean", "difference", "paired_groups"]
            }
            for r in promo.to_dict("records")
        ],
        "benchmark": evidence["benchmark_summary"],
        "source_rows": source["movement_records"],
        "source_gb": source["movement_bytes"] / 1e9,
        "retained": int(cats.rows.sum()),
        "rejected": int(quality.rejected_union.sum()),
        "common_store_weeks": int(common.loc["sdr", "store_weeks"]),
        "missing_description": int(meta.matched_missing_description_rows.sum()),
        "unmatched": int(meta.unmatched_rows.sum()),
        "full_seconds": evidence["full_pipeline"]["seconds"],
        "application_id": evidence["full_pipeline"]["application_id"],
        "hdfs_base": json.loads((EV / "environment.json").read_text())["hdfs_base"],
        "repository_url": a.repository_url,
        "commit": a.commit,
    }
    (OUT / "presentation_data.json").write_text(json.dumps(deck, indent=2))
    if a.presentation_data_only:
        print("PRESENTATION_DATA_BUILT", OUT / "presentation_data.json")
        return
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="BodyX",
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            spaceAfter=8,
            textColor=colors.HexColor(INK),
        )
    )
    styles.add(
        ParagraphStyle(
            name="SmallX",
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            spaceAfter=6,
            textColor=colors.HexColor(GRAY),
        )
    )
    styles.add(
        ParagraphStyle(
            name="TitleX",
            fontName="Helvetica-Bold",
            fontSize=30,
            leading=36,
            spaceAfter=20,
            textColor=colors.HexColor(PURPLE),
        )
    )
    styles.add(
        ParagraphStyle(
            name="HeadingX",
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=22,
            spaceAfter=12,
            textColor=colors.HexColor(PURPLE),
        )
    )
    styles.add(
        ParagraphStyle(
            name="SubX",
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=15,
            spaceBefore=9,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(name="CodeX", fontName="Courier", fontSize=7.5, leading=10, spaceAfter=9)
    )
    story = []

    def p(t, style="BodyX"):
        story.append(Paragraph(t, styles[style]))

    def h(t):
        p(t, "HeadingX")

    def sub(t):
        p(t, "SubX")

    def page():
        story.append(PageBreak())

    def tab(data, widths):
        t = Table(
            [[Paragraph(html.escape(str(v)), styles["SmallX"]) for v in row] for row in data],
            colWidths=widths,
            repeatRows=1,
            hAlign="LEFT",
        )
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEE8F5")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#B9A4CE")),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#E3E1E8")),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 10))

    def image(name, w=490):
        from PIL import Image as PI

        path = FIG / (name + ".png")
        im = PI.open(path)
        story.append(Image(str(path), width=w, height=w * im.height / im.width))
        story.append(Spacer(1, 10))

    def code(t):
        story.append(Preformatted(t, styles["CodeX"]))

    story.append(Spacer(1, 58))
    p("Distributed Analysis<br/>of Weekly Retail Sales", "TitleX")
    p("Dominick's soft drinks and cookies", "HeadingX")
    p("CS-GY 6513-C: Big Data<br/>Professor Amit Patel<br/>Fall 2026<br/>December 13, 2026")
    tab(
        [
            ["Team member", "NetID"],
            ["Bojun Zhang", "bz3046"],
            ["Jixian Wu", "jw10014"],
            ["Difu Chen", "dc5902"],
        ],
        [300, 190],
    )
    p(
        num(source["movement_records"])
        + " source records<br/>"
        + f"{source['movement_bytes']/1e9:.3f} GB of original movement CSVs<br/>"
        + num(deck["retained"])
        + " retained observations",
        "SubX",
    )
    p(
        "Execution owner: jw10014_nyu_edu. This report describes the current verified full-data run from original Kilts inputs; source hashes and validation records are included with the repository results.",
        "SmallX",
    )
    if not a.repository_url:
        p(
            "Review copy: the rebuilt code is packaged locally; publication of this version and its final repository URL remain to be confirmed.",
            "SmallX",
        )
    page()
    h("Contents and executive summary")
    tab(
        [
            ["Section", "Page"],
            ["1. Executive summary", "2"],
            ["2. Code execution instructions", "3"],
            ["3. Technological challenges / 4. Technology changes", "4"],
            ["5. Supporting analyses / 6. Lessons / 7. Future improvements", "5"],
            ["8. Data sources and results: provenance and quality", "6"],
            ["Category comparison and product rankings", "7"],
            ["Weekly trends and missing periods", "8"],
            ["Within-product price and promotion comparisons", "9"],
            ["Distributed execution and performance", "10"],
        ]
        + ([["Execution evidence screenshots", "11"]] if has_screenshots else []),
        [430, 60],
    )
    sub("1. Executive summary")
    p(
        "We rebuilt a full-data PySpark workflow for historical weekly sales in two categories of Dominick's Chicago-area grocery stores. The objective is to produce traceable sales rankings, category comparisons, weekly trends, and descriptive price/promotion comparisons while demonstrating distributed scans, joins, aggregations and windows."
    )
    p(
        f"The original inputs contain {num(source['movement_records'])} movement records. Validation retains {num(deck['retained'])} observations. Soft drinks total <b>{money(cats.loc['sdr','sales'])}</b> and cookies <b>{money(cats.loc['coo','sales'])}</b> in historical nominal sales. On the same {num(deck['common_store_weeks'])} store-week pairs, totals are {money(common.loc['sdr','sales'])} and {money(common.loc['coo','sales'])}."
    )
    p(
        "The implementation uses Python for acquisition and independent checks, PySpark DataFrames and Spark SQL for the full workload, HDFS for shared storage, YARN for distributed resources, and Parquet for curated data. Matplotlib consumes compact summary tables only."
    )
    p(
        "The results establish associations in the observed historical data. They do not estimate causal promotion effects, annual chain revenue, profitability or national market shares. Missing weeks remain missing, and quantities of different UPC packages are not physical-volume equivalents."
    )
    page()
    h("2. Code execution instructions")
    if a.repository_url:
        p(
            'Code repository: <link href="'
            + a.repository_url
            + '">'
            + a.repository_url
            + '</link><br/>README: <link href="'
            + a.repository_url
            + '#readme">'
            + a.repository_url
            + "#readme</link>"
        )
        if a.commit:
            p("Report version: " + html.escape(a.commit), "SmallX")
    else:
        p(
            "The accompanying source archive contains the current implementation and README. Repository: https://github.com/JazzZ-oTTo/dominicks-retail-sales."
        )
    sub("Existing NYU Dataproc environment")
    p(
        "Use the jw10014_nyu_edu account on nyu-dataproc-m. The measured runtime is Spark 3.5.3 with Python 3.11 and Java 11. The orchestration script creates only the project's own HDFS namespace, uses fresh output locations and preserves stage logs. Re-running a completed project skips successful recorded stages; a new independent experiment should use a new run namespace."
    )
    code(
        "cd ~/retail_sales_20261213\npython3 -u src/run_project.py\npython3 -u src/finalize_run.py"
    )
    p(
        "The sequence is acquisition and hash verification, HDFS ingestion, adversarial fixtures, a 20,000-row real-data sample, the full YARN pipeline, a live-demo rehearsal, nine independent benchmark applications, full-source Decimal reconciliation, and event-log/status collection."
    )
    sub("Run the live demonstration")
    code(
        "spark-submit --master yarn --deploy-mode client \\\n  --conf spark.dynamicAllocation.enabled=false \\\n  --num-executors 2 --executor-cores 2 --executor-memory 4g \\\n  src/demo.py --curated \\\n  hdfs:///user/jw10014_nyu_edu/dominicks_rebuild/20261213_v1/full/curated"
    )
    p(
        "The demo reads the completed full dataset and prints category totals, metadata quality, top products, a rolling-window example around a missing week, and the physical plan. The original acquisition and cleaning need not be repeated during the demonstration. Saved outputs are a labelled fallback when the shared cluster queues a job."
    )
    sub("Local tests and report rebuild")
    p(
        "The acquisition and analytical pipeline can also run without our NYU account. Install requirements.txt with compatible Java, then use the local commands below with fresh output paths. This reproduces the data computation, not the cluster timing. The README gives the full setup and verification commands."
    )
    code(
        "python src/acquire.py --out data/raw\n"
        'spark-submit --master "local[4]" --driver-memory 4g \\\n'
        "  --conf spark.eventLog.enabled=false src/retail.py \\\n"
        '  --raw "file://$PWD/data/raw" \\\n'
        '  --out "file://$PWD/data/reproduction" \\\n'
        '  --evidence "$PWD/evidence/local_reproduction"'
    )
    page()
    h("3. Technological challenges")
    sub("Storage paths and inherited runtime settings")
    p(
        "The initial fixture exposed Dataproc's default HDFS resolution: an ordinary /tmp path was interpreted as an HDFS location. Explicit file:// input and output URIs corrected the test. Inherited cloud event-history uploads also delayed shutdown of early small tests. The reproducible runner explicitly disables event logging for those small local-mode tests and records formal YARN event logs in our HDFS namespace."
    )
    sub("Measurement and product metadata")
    p(
        "PRICE describes a bundle of QTY selling units. Multiplying PRICE directly by MOVE would overstate sales. We use PRICE * MOVE / QTY with fixed decimal precision. We also carry a metadata_matched marker from the dimension before the left join. This distinguishes a missing product key from a matched product whose description is empty; description nullness alone cannot prove a join failure."
    )
    sub("Repeated reads, shuffles and file layout")
    p(
        "Global duplicate/conflict checks and grouped analyses redistribute data. Large intermediate facts are persisted on disk during auditing and released afterward. Curated data are repartitioned deliberately before writing, rather than leaving a large number of tiny files. Actual file sizes and task metrics accompany the run; resource settings are not treated as proof of performance."
    )
    h("4. Changes from the revised proposal")
    tab(
        [
            ["Original plan", "Implemented choice and reason"],
            [
                "Temporary GCS ingest plus distcp",
                "Direct official HTTPS downloads to master /tmp, followed by HDFS put; adequate temporary space was verified.",
            ],
            [
                "HDFS owner jw10014",
                "Retained: our own jw10014 namespace, independent of teammate permissions.",
            ],
            [
                "Full-data executor comparison",
                "Nine fresh applications test the same raw-CSV validation/deduplication/join/aggregate/window workload. Artifact writing and price/promotion analysis are outside this timed workload.",
            ],
            [
                "64-128 MiB output target",
                "A small explicit write partition count; observed sizes are reported rather than assuming a target was met.",
            ],
        ],
        [190, 300],
    )
    page()
    h("5. Supporting analyses beyond the talk")
    p(
        "The evidence package preserves quality flags, exact-duplicate and conflict audits, product-key match counts, description missingness, physical plans, numeric schemas, source hashes, independent Decimal checks, benchmark checksums and original YARN status records. These details let a reviewer examine claims that may not fit in a short presentation."
    )
    tab(
        [
            ["Check", "Verified scope"],
            [
                "Adversarial fixture",
                "Bundle arithmetic; overlapping rejection flags; exact duplicates; conflicting keys; zero movement; missing weeks; metadata match versus missing description; join conservation.",
            ],
            [
                "Independent sample",
                "First 10,000 original records per category; independent csv/Decimal rules and totals.",
            ],
            [
                "Independent full-source check",
                "Every original movement record streamed again; counts, units, decimal sales, metadata quality and numerical window checksums agree.",
            ],
            [
                "Benchmark equality",
                "Nine independent applications have identical forced result checksums; executor allocations are checked against original event logs.",
            ],
        ],
        [155, 335],
    )
    precision = evidence["independent_full"]["categories"]
    p(
        "The full-source sensitivity check also decodes PRICE_HEX. Relative to the working "
        f"decimal PRICE field, net sales differences are ${precision['sdr']['hex_sales_delta']:.6f} "
        f"for soft drinks and ${precision['coo']['hex_sales_delta']:.6f} for cookies. "
        "Floating-point arithmetic is used only for this sensitivity difference; reported sales "
        "totals use the documented decimal policy.",
        "SmallX",
    )
    h("6. Lessons learned")
    p(
        "Data semantics must be established before scaling. A successful left join and a complete description field are different properties. Coverage counts make trend and category comparisons interpretable. Numeric range windows express elapsed source weeks, while row-based windows can silently bridge missing periods. Explicit filesystem URIs and saved stage provenance make environment failures diagnosable."
    )
    h("7. Future improvements")
    p(
        "Build a fixed store-UPC panel to separate assortment changes from sales changes. Decode calendar weeks using the official mapping before discussing seasons or holidays. Normalize physical package volumes only when source units are reliable. Add controlled designs before making causal price/promotion claims. Repeat performance trials across days and cluster load conditions, and tune the measured Parquet layout and shuffle settings."
    )
    page()
    h("8. Data sources and results")
    sub("Provenance and population")
    p(
        "The data come from the James M. Kilts Center, University of Chicago Booth School of Business [1]. Each observation is category x STORE x UPC x WEEK. Both source categories cover 93 stores; the week index runs from 1 through 399 with gaps. Observations are not receipts, baskets or individual shoppers."
    )
    tab(
        [
            ["Original source", "Records", "CSV bytes"],
            *[[f["csv"], num(f["records"]), num(f["csv_bytes"])] for f in source["files"]],
        ],
        [200, 120, 170],
    )
    p(
        f"The two original movement CSVs alone total {num(source['movement_bytes'])} bytes ({source['movement_bytes']/1e9:.3f} decimal GB). Archive and extracted sizes are alternative representations and are not added. Source URLs, retrieval time, CRC and SHA256 appear in source_manifest.json."
    )
    sub("Validation accounting")
    tab(
        [
            ["Measure", "Soft drinks", "Cookies"],
            [
                "Source rows",
                num(quality.loc["sdr", "input_rows"]),
                num(quality.loc["coo", "input_rows"]),
            ],
            [
                "Union of rejected rows",
                num(quality.loc["sdr", "rejected_union"]),
                num(quality.loc["coo", "rejected_union"]),
            ],
            ["Retained rows", num(cats.loc["sdr", "rows"]), num(cats.loc["coo", "rows"])],
            [
                "Unmatched product keys",
                num(meta.loc["sdr", "unmatched_rows"]),
                num(meta.loc["coo", "unmatched_rows"]),
            ],
            [
                "Matched but description missing",
                num(meta.loc["sdr", "matched_missing_description_rows"]),
                num(meta.loc["coo", "matched_missing_description_rows"]),
            ],
        ],
        [260, 115, 115],
    )
    p(
        "Reject reasons overlap, so their individual counts must not be summed. Zero-movement records are retained. Zero-price positive-movement records enter quarantine; missing weeks are not replaced by zero sales. Exact duplicate copies are removed, while conflicting fact keys are quarantined."
    )
    p(
        "[1] Kilts Center, Dominick's dataset: https://www.chicagobooth.edu/research/kilts/research-data/dominicks<br/>[2] Kilts Center, Dominick's Data Manual, pp. 9-11: bundle pricing, movement, promotion reporting and valid-data flags.",
        "SmallX",
    )
    page()
    h("Category comparison and product rankings")
    tab(
        [
            ["Measure", "Soft drinks", "Cookies"],
            ["Nominal sales", money(cats.loc["sdr", "sales"]), money(cats.loc["coo", "sales"])],
            [
                "Common-support sales",
                money(common.loc["sdr", "sales"]),
                money(common.loc["coo", "sales"]),
            ],
            [
                "Common store-week pairs",
                num(common.loc["sdr", "store_weeks"]),
                num(common.loc["coo", "store_weeks"]),
            ],
        ],
        [240, 125, 125],
    )
    ratio = float(cats.loc["sdr", "sales"]) / float(cats.loc["coo", "sales"])
    cratio = float(common.loc["sdr", "sales"]) / float(common.loc["coo", "sales"])
    p(
        f"The sales ratio is {ratio:.2f} across all retained observations and {cratio:.2f} on common store-week support. Aligning these observation periods changes the ratio little; it does not equalize assortment, package sizes or product availability."
    )
    image("products", 465)
    p(
        "Figure 1. The five highest-sales UPCs in each category. Labels preserve distinct source identifiers; repeated product descriptions are not merged. Historical cumulative rankings favor products observed for longer periods. Source: products.csv.",
        "SmallX",
    )
    page()
    h("Weekly trends and missing periods")
    image("weekly", 490)
    p(
        "Figure 2. Thin lines show weekly nominal sales; thick lines show the trailing four-week mean only when all four numerical weeks are observed. The lower panel reports contributing stores. Gaps remain gaps. Source: weekly.csv.",
        "SmallX",
    )
    for c in ["sdr", "coo"]:
        g = weekly[weekly.category == c]
        peak = g.loc[g.sales.idxmax()]
        missing = sorted(set(range(1, 400)) - set(g.WEEK.astype(int)))
        p(
            f"<b>{NAMES[c]}.</b> Observed weeks: {len(g)}. Peak WEEK {int(peak.WEEK)}: {money(peak.sales)}, with {int(peak.stores)} contributing stores. Missing WEEK indices: {', '.join(map(str,missing))}."
        )
    sub("Why the window matters")
    p(
        "rangeBetween(-3, 0) uses the current WEEK and its three numerical predecessors. A row-based four-observation window could span a much longer time when observations are missing. observed_weeks marks incomplete ranges. WEEK 219 is missing in both categories, so adjacent ranges must not be labelled complete."
    )
    p(
        "The week index has not been mapped to calendar dates. Higher totals can reflect changing prices, quantities, package mix and reporting coverage. These curves do not by themselves establish same-store growth or seasonal explanations."
    )
    page()
    h("Within-product price and promotion comparisons")
    image("price", 455)
    p(
        "Figure 3. Equal-weight store-UPC means among groups with both low and high positive-price bands. Approximate terciles use accuracy 10,000; tied thresholds are reported separately. This comparison controls product/store identity, not time-varying demand. Source: price_paired.csv.",
        "SmallX",
    )
    image("promotions", 480)
    p(
        "Figure 4. Each recorded code is compared with blank-code weeks from the same eligible store-UPC groups. Blank SALE means unknown reporting status, not proof of no promotion. Pair counts and code-specific baselines differ. Undocumented G remains in coverage tables but is excluded from these documented-code comparisons. Source: promotion_paired.csv.",
        "SmallX",
    )
    p(
        "Observed movement is generally higher in lower-price bands and recorded-promotion weeks. No price elasticity, causal uplift or marketing return on investment is estimated. Seasonality, demand selection, availability and stockpiling remain possible explanations."
    )
    page()
    h("Distributed execution and performance")
    run = evidence["full_pipeline"]
    m = evidence["event_metrics"][run["application_id"]]
    p(
        "Full pipeline application: "
        + run["application_id"]
        + ". Original YARN status is SUCCEEDED. It uses two executors with two cores and 4 GB each; the driver has 3 GB. Dynamic allocation is disabled. HDFS input and output paths belong to jw10014_nyu_edu."
    )
    tab(
        [
            ["Full pipeline metric", "Measured value"],
            ["Pipeline seconds after Spark startup", f"{run['seconds']:.3f}"],
            [
                "Curated Parquet files / total size",
                f"{evidence['parquet_layout']['files']} / "
                f"{evidence['parquet_layout']['bytes']/1e6:.1f} MB",
            ],
            [
                "Successful / failed task attempts",
                num(m["successful_tasks"]) + " / " + num(m["failed_tasks"]),
            ],
            [
                "Shuffle read / write",
                f"{m['shuffle_read_bytes']/1e9:.3f} / {m['shuffle_write_bytes']/1e9:.3f} GB",
            ],
            [
                "Memory / disk spill",
                f"{m['memory_spill_bytes']/1e9:.3f} / {m['disk_spill_bytes']/1e9:.3f} GB",
            ],
        ],
        [320, 170],
    )
    image("benchmark", 400)
    tab(
        [
            ["Executors", "Three query trials (s)", "Median (s)"],
            *[
                [
                    x["executors"],
                    ", ".join(f"{t:.2f}" for t in x["trials_seconds"]),
                    f"{x['median_seconds']:.2f}",
                ]
                for x in evidence["benchmark_summary"]
            ],
        ],
        [90, 290, 110],
    )
    p(
        "Figure 5. Each dot is a fresh Spark application and each bar is its allocation's median. Allocation order is shuffled within each of three rounds. All nine result checksums agree exactly. The timed raw-source workload includes parsing, validation, deduplication/conflict handling, broadcast enrichment, aggregation and range windows. It excludes acquisition, Spark startup, report/quarantine writes, and price/promotion analyses. OS/HDFS caches and shared-cluster contention are not controlled.",
        "SmallX",
    )
    p(
        "Acknowledgment: James M. Kilts Center, University of Chicago Booth School of Business. API references: Apache Spark 3.5.3 SQL performance tuning and Window.rangeBetween documentation. All numerical findings in this report use the current verified run and its published result files.",
        "SmallX",
    )
    if has_screenshots:
        from PIL import Image as PI

        page()
        h("Execution evidence")
        p(
            "The following screenshots were captured from our authenticated Dataproc terminal. "
            "They display completed-run evidence; they are not a claim that a classroom presentation "
            "or another live Spark execution has already taken place."
        )
        for name, caption in [
            (
                "execution_summary.jpg",
                "Figure 6. Verified category totals, original YARN success states and independent "
                "checks, displayed by show_results.py from the archived evidence package.",
            ),
            (
                "demo_output.jpg",
                "Figure 7. Original category-table output from the completed demo rehearsal, "
                "displayed from demo_rehearsal.log without changing its values. The live-demo "
                "command creates a new application when used during the presentation.",
            ),
        ]:
            path = screenshots / name
            im = PI.open(path)
            story.append(Image(str(path), width=490, height=490 * im.height / im.width))
            story.append(Spacer(1, 8))
            p(caption, "SmallX")

    def footer(c, d):
        c.setFont("Helvetica", 8)
        c.setFillColor(colors.HexColor(GRAY))
        c.drawString(48, 28, "CS-GY 6513-C | Dominick's weekly retail sales")
        c.drawRightString(547, 28, str(d.page))

    target = OUT / "BJD_Final_Project_Report_6513C_FA2026.pdf"
    SimpleDocTemplate(
        str(target),
        pagesize=(595, 842),
        leftMargin=48,
        rightMargin=48,
        topMargin=44,
        bottomMargin=48,
        title="Distributed Analysis of Weekly Retail Sales",
        author="Bojun Zhang; Jixian Wu; Difu Chen",
    ).build(story, onFirstPage=footer, onLaterPages=footer)
    print("MATERIALS_BUILT", target)


if __name__ == "__main__":
    main()
