"""Build the final PDF report from measured evidence and report figures."""

from pathlib import Path
import json, html, argparse, os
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
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT

ROOT = Path(__file__).resolve().parent
EV = ROOT / "evidence/local_full"
ap = argparse.ArgumentParser()
ap.add_argument("--output-dir", default=str(ROOT / "reports"))
args = ap.parse_args()
OUT = Path(args.output_dir).resolve()
OUT.mkdir(parents=True, exist_ok=True)
S = getSampleStyleSheet()
S.add(
    ParagraphStyle(
        name="Body", fontName="Helvetica", fontSize=10.2, leading=14.5, spaceAfter=9
    )
)
S.add(
    ParagraphStyle(
        name="Small2", fontName="Helvetica", fontSize=8.2, leading=11, spaceAfter=6
    )
)
S.add(
    ParagraphStyle(
        name="Title2",
        fontName="Helvetica-Bold",
        fontSize=30,
        leading=35,
        textColor=colors.HexColor("#123B50"),
        spaceAfter=24,
    )
)
S.add(
    ParagraphStyle(
        name="H2x",
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=22,
        spaceAfter=14,
        textColor=colors.HexColor("#123B50"),
    )
)
S.add(
    ParagraphStyle(
        name="H3x", fontName="Helvetica-Bold", fontSize=11, leading=15, spaceAfter=7
    )
)
S.add(
    ParagraphStyle(
        name="Code2", fontName="Courier", fontSize=8, leading=11, spaceAfter=10
    )
)
story = []
htmlparts = []


def p(text, style="Body"):
    story.append(Paragraph(text, S[style]))
    htmlparts.append("<p>" + text + "</p>")


def h(text):
    p(text, "H2x")


def sub(text):
    p(text, "H3x")


def page():
    story.append(PageBreak())
    htmlparts.append("<hr>")


def table(rows, widths=None):
    vals = [[Paragraph(html.escape(str(v)), S["Small2"]) for v in row] for row in rows]
    t = Table(vals, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EFF2")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.7, colors.HexColor("#8CA1AA")),
                ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#D9E0E3")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([t, Spacer(1, 12)])
    htmlparts.append(
        "<table>"
        + "".join(
            "<tr>"
            + "".join("<td>" + html.escape(str(v)) + "</td>" for v in row)
            + "</tr>"
            for row in rows
        )
        + "</table>"
    )


def fig(name, width=495):
    from PIL import Image as PI

    path = ROOT / "figures" / name
    im = PI.open(path)
    story.append(Image(str(path), width=width, height=width * im.height / im.width))
    story.append(Spacer(1, 12))
    htmlparts.append('<img src="' + os.path.relpath(path, OUT) + '">')


def code(text):
    story.append(Preformatted(text, S["Code2"]))
    htmlparts.append("<pre>" + html.escape(text) + "</pre>")


def fmt(v):
    return f"{int(v):,}"


def money(v):
    return f"${float(v):,.2f}"


cats = pd.read_csv(EV / "categories.csv").set_index("category")
cs = pd.read_csv(EV / "common_support.csv").set_index("category")
pp = pd.read_csv(EV / "price_paired.csv").set_index("category")
promo = pd.read_csv(EV / "promotion_paired.csv")
precision = json.loads((EV / "precision_sensitivity.json").read_text())
runtime = json.loads((EV / "runtime.json").read_text())
metrics = json.loads((EV / "event_metrics.json").read_text())
cluster = (
    json.loads((ROOT / "evidence/cluster_summary.json").read_text())
    if (ROOT / "evidence/cluster_summary.json").exists()
    else None
)
repo = (
    (ROOT / "repository_url.txt").read_text().strip()
    if (ROOT / "repository_url.txt").exists()
    else None
)
story.append(Spacer(1, 70))
p("Distributed Analysis<br/>of Weekly Retail Sales", "Title2")
p("Dominick's soft drinks and cookies", "H2x")
story.append(Spacer(1, 22))
p("CS-GY 6513-C: Big Data<br/>Professor Amit Patel<br/>Fall 2026")
table(
    [
        ["Team member", "NetID"],
        ["Bojun Zhang", "bz3046"],
        ["Jixian Wu", "jw10014"],
        ["Difu Chen", "dc5902"],
    ],
    [250, 245],
)
p("Final project report<br/>December 9, 2026")
story.append(Spacer(1, 18))
p(
    "31,178,308 source records<br/>2.130 GB of uncompressed movement data<br/>30,656,255 retained store-product-week observations",
    "H3x",
)
p(
    "We acknowledge the James M. Kilts Center, University of Chicago Booth School of Business, for providing the Dominick's data for academic research.",
    "Small2",
)
page()
h("Contents and executive summary")
table(
    [
        ["Section", "Page"],
        ["Executive summary", "2"],
        ["Data and analytical questions", "3"],
        ["Cleaning and measurement", "4"],
        ["Category sales and comparable coverage", "5"],
        ["Product rankings", "6"],
        ["Weekly trends", "7"],
        ["Price and recorded promotions", "8"],
        ["Correctness and sensitivity", "9"],
        ["Distributed execution and performance", "10"],
        ["Code execution and live demo", "11"],
        ["Challenges, lessons and improvements", "12"],
        ["Limitations, supplementary material and references", "13"],
    ],
    [430, 65],
)
p(
    "This project implements a reproducible retail-analysis pipeline using PySpark DataFrames, Spark SQL, Parquet and HDFS/YARN. It processes the two complete movement files specified in the revised proposal, enriches records with product descriptions, and produces rankings, time summaries and descriptive within-product comparisons."
)
p(
    "After validation, soft drinks account for <b>$483.05 million</b> in nominal sales and cookies for <b>$123.83 million</b>. Restricting both categories to the same 31,680 store-week observations gives $470.97 million and $120.88 million, respectively. The comparison changes little, although products and package sizes still differ."
)
p(
    "Lower-price weeks and recorded-promotion weeks have higher average movement within matched store-UPC groups. These are descriptive associations: price and promotion decisions can respond to demand, and the analysis does not isolate causal effects. The full local Spark run completed in 263 seconds. Distributed execution evidence and the separate benchmark appear on page 10."
)
page()
h("1. Data and analytical questions")
p(
    "The analysis uses the Kilts Center's Dominick's dataset [1]. The fact grain is category, STORE, UPC and WEEK. Each row describes weekly movement of one selling unit at one store. It does not represent a receipt or an individual shopper. Product metadata supply descriptions and package sizes. The source files are historical Chicago-area chain observations, not a national retail sample."
)
table(
    [
        ["File", "Records", "Uncompressed bytes"],
        ["wsdr.csv", "17,730,501", "1,213,219,657"],
        ["wcoo.csv", "13,447,807", "917,078,788"],
        ["upcsdr.csv", "1,746", "86,003"],
        ["upccoo.csv", "1,126", "59,679"],
    ],
    [180, 140, 175],
)
p(
    "The movement files total 2,130,298,445 bytes (2.130 decimal GB). Their ZIP downloads total 160,359,695 bytes. The threshold is met by original movement data alone; archives and extracted copies are not added together. The manifest records original URLs, SHA256 hashes, CRC checks and record counts. Acquisition reproduced the proposal's file sizes and counts."
)
sub("Questions answered")
p(
    "Which UPCs have the highest nominal dollar sales and movement? How do category totals compare after restricting store-week coverage? How do weekly totals vary, including missing periods? Within the same category-store-UPC, how does movement differ across positive-price bands and recorded promotion codes?"
)
sub("Coverage and identifiers")
p(
    "The cleaned files cover 93 stores in each category, 1,720 soft-drink UPCs and 1,126 cookie UPCs. WEEK runs from 1 to 399 with 390 observed values for soft drinks and 388 for cookies. We retain the source week index. Short numeric product identifiers such as 420 remain valid source keys. Matching descriptions are not sufficient grounds to merge distinct UPCs."
)
sub("Measurement boundary")
p(
    "MOVE measures units of the listed UPC. A multipack and a single bottle are different selling units. Cross-category unit counts are therefore inventory-volume summaries, not comparable beverage volume or food weight. Dollar totals are nominal and receive no inflation adjustment."
)
page()
h("2. Cleaning and measurement")
p(
    "The code reads an explicit string schema, then validates integer fields and decimal prices. It normalizes UPCs to identifier strings, decodes product text as Windows-1252, and preserves PRICE_HEX. Rows with malformed CSV, missing keys or required numeric values, OK other than 1, nonpositive QTY, negative movement or price, or zero price with positive movement enter a reason-labeled quarantine."
)
table(
    [
        ["Audit measure", "Soft drinks", "Cookies"],
        ["Input rows", "17,730,501", "13,447,807"],
        ["OK=0 rows", "253,568", "267,711"],
        ["Missing required fields / invalid OK null", "0", "774"],
        ["Zero-price positive-movement flags*", "2,614", "1,499"],
        ["Union of rejected rows", "253,568", "268,485"],
        ["Exact normalized duplicate copies", "0", "0"],
        ["Conflicting valid fact keys", "0", "0"],
        ["Retained rows", "17,476,933", "13,179,322"],
    ],
    [255, 120, 120],
)
p(
    "*All zero-price positive-movement records already have OK=0. Flag counts overlap; the union is the exclusion total. No additional malformed, negative-price, negative-movement or nonpositive-QTY records were found. Source: quality.csv and duplicate audits.",
    "Small2",
)
sub("Bundle arithmetic")
p(
    "<b>Unit price = PRICE / QTY</b><br/><b>Dollar sales = PRICE × MOVE / QTY</b><br/>A $2 bundle of 3 items with MOVE=6 yields $4 in sales [2]. The calculation multiplies before division to reduce intermediate rounding. PRICE uses Decimal(18,6), unit price Decimal(28,10), and row sales Decimal(38,10). Displayed dollar totals round to cents."
)
sub("Safe enrichment")
p(
    "The dimension must be unique on category and UPC after exact duplicate collapse. Conflicting dimension keys stop execution. A broadcast left join preserves unknown products if present. Here, every retained fact matches metadata, with exact conservation of rows, units and decimal sales. Missing weeks are never fabricated as zero-sales observations."
)
page()
h("3. Category sales and comparable coverage")
table(
    [
        ["Measure", "Soft drinks", "Cookies"],
        [
            "Retained records",
            fmt(cats.loc["sdr", "rows"]),
            fmt(cats.loc["coo", "rows"]),
        ],
        [
            "Observed units",
            fmt(cats.loc["sdr", "units"]),
            fmt(cats.loc["coo", "units"]),
        ],
        [
            "Nominal sales",
            money(cats.loc["sdr", "sales"]),
            money(cats.loc["coo", "sales"]),
        ],
        ["Observed store-weeks", "32,558", "32,368"],
        ["Common store-weeks", "31,680", "31,680"],
        [
            "Common-support sales",
            money(cs.loc["sdr", "sales"]),
            money(cs.loc["coo", "sales"]),
        ],
        [
            "Common-support units",
            fmt(cs.loc["sdr", "units"]),
            fmt(cs.loc["coo", "units"]),
        ],
    ],
    [235, 130, 130],
)
p(
    "Soft drinks have about 3.90 times the observed dollar sales of cookies. On common store-week support, the ratio is also about 3.90. Unequal store-week coverage therefore explains little of this aggregate difference. This exercise aligns observation opportunities; it does not equalize assortments, package sizes or product availability."
)
p(
    "Common support retains 97.50% of soft-drink dollar sales and 97.62% of cookie dollar sales. The respective excluded totals are approximately $12.08 million and $2.95 million. These are observed sales outside the intersection, not estimates of missing sales."
)
sub("Zero movement is informative")
p(
    "The retained dataset includes 6,735,190 soft-drink rows and 5,610,893 cookie rows with zero movement. These make up about 38.54% and 42.57% of retained records. Dropping them would change average movement and coverage. All retained zero-price rows have zero movement, so removing those rows changes row-based averages but leaves units and dollar totals unchanged."
)
sub("Interpretation")
p(
    "The results describe these stores, categories and observed periods. Large totals reflect a long observation window as well as selling activity. They should not be presented as annual revenue, total chain revenue, market share, or profitability. PROFIT is not used to infer net profit."
)
page()
h("4. Product rankings")
fig("products.png")
p(
    "Figure 1. Top seven UPCs per category, ranked independently by total nominal dollar sales over all retained weeks. Labels preserve the source product descriptions and package sizes. Each bar represents a distinct UPC; repeated names are not combined. Source: products.csv.",
    "Small2",
)
p(
    "Soft-drink UPC 420, PEPSI COLA CANS (24/12O), leads dollar sales at <b>$24.38 million</b> over 245 observed weeks. UPC 1200000230, PEPSI COLA N/R (2 LT), leads movement with <b>10,042,521 units</b> over 390 weeks. The difference illustrates why unit and dollar rankings answer different questions."
)
p(
    "Cookie UPC 4400000551, NABISCO CHIPS AHOY (18 OZ), leads both measures, with <b>$7.25 million</b> and <b>3,015,123 units</b>. The top five UPCs account for 15.36% of soft-drink sales and 17.11% of cookie sales. These are UPC concentration measures, not brand shares. Products with longer observed histories have more opportunities to accumulate sales."
)
page()
h("5. Weekly trends and missing periods")
fig("weekly.png")
p(
    "Figure 2. Weekly totals, complete-range four-week means, and contributing-store counts. Source: weekly.csv. The numerical window includes WEEK offsets -3 through 0, and an observed-week count distinguishes incomplete ranges.",
    "Small2",
)
p(
    "Soft-drink sales show larger weekly swings and higher totals toward the end of the index. The peak is WEEK 393 at <b>$3,092,813.55</b>, with 87 contributing stores. Cookie sales peak at WEEK 392 at <b>$715,894.94</b>, also with 87 stores. These nearby peaks do not establish a calendar holiday or promotion explanation."
)
p(
    "Soft drinks have no retained observations at WEEK 219 or 254-261. Cookies have gaps at WEEK 219 and 266-275. Lines break across those gaps. Store coverage also varies, so higher totals alone cannot identify same-store growth. The output includes sales per contributing store; a fixed store-and-product panel would provide a stronger trend comparison."
)
page()
h("6. Price and recorded promotions")
fig("price.png", 470)
p(
    "Figure 3. Equal-weight averages across store-UPC pairs with both low and high positive-price bands. Soft drinks: 45,216 pairs, 37.06 versus 9.75 units. Cookies: 25,865 pairs, 10.23 versus 4.81 units. Source: price_paired.csv.",
    "Small2",
)
fig("promotions.png", 470)
p(
    "Figure 4. For each code, compare its store-UPC mean with the blank-code mean for the same eligible groups. Pair counts (soft drinks / cookies): B 84,243 / 59,820; C 11,508 / 1,913; S 79,622 / 28,128. Blank means unknown promotion status, not untreated control [2]. Source: promotion_paired.csv.",
    "Small2",
)
p(
    "The estimated differences remain descriptive. Time-varying demand, stockpiling, availability, seasonality and promotion selection can affect both prices and movement. Coupon pairs are a selected, smaller subset. Code-specific baselines differ because eligible pairs differ. No elasticity or causal uplift is estimated.",
    "Small2",
)
page()
h("7. Correctness and sensitivity")
table(
    [
        ["Check", "Observed result"],
        ["Source manifest", "Full file sizes and record counts match proposal"],
        ["Fact-key audit", "No exact normalized duplicates or conflicting valid keys"],
        [
            "Product join",
            "All facts matched; exact row/unit/decimal-sales conservation",
        ],
        [
            "Independent sample",
            "20,000 raw rows checked with Python Decimal; all totals agree",
        ],
        [
            "Adversarial fixture",
            "7 assertions pass, including conflicting keys and a week gap",
        ],
        [
            "Hex PRICE sensitivity",
            "Aggregate sales difference below one cent per category",
        ],
    ],
    [170, 325],
)
p(
    "The independent sample uses the first 10,000 records from each source. It validates arithmetic and filters without sharing Spark expressions. Because the files are sorted, this is a correctness sample, not a representative sample for inference. Full-data checks independently reconcile counts before and after joins, duplicate processing, and common-support construction."
)
sub("Finite decimal precision")
p(
    "PRICE_HEX encodes the underlying binary floating-point value. Across every curated row, replacing the working decimal PRICE with the decoded hexadecimal value changes soft-drink sales by about <b>-$0.001508</b> and cookie sales by <b>+$0.000051</b>. The sum of absolute row-level differences is about $0.01086 and $0.000071, respectively. The largest bundle-price difference is $0.0000005. These calculations use bounded Arrow batches and floating-point arithmetic for sensitivity differences only."
)
sub("Price-band support")
p(
    "Positive-price analysis includes 10,741,743 soft-drink and 7,568,429 cookie records. Of 104,574 soft-drink and 78,134 cookie store-UPC groups, 37,693 and 34,606 have equal tercile thresholds. The implementation labels these groups tied and reports them separately. It does not force three bands when prices are repeated. Paired low-versus-high comparisons additionally require observations in both bands."
)
sub("Zero-price sensitivity")
p(
    "All 4,113 raw zero-price positive-movement rows already fail the OK criterion. Relaxing only the extra zero-price quarantine rule therefore adds no valid rows. Retained zero-price rows have zero units and zero sales. The baseline keeps them for coverage but excludes them from positive-price comparisons."
)
page()
h("8. Distributed execution and performance")
p(
    "The full pipeline reads splittable uncompressed CSVs, persists intermediate audits on disk, shuffles duplicate and group keys, broadcasts the small product dimension, and writes Parquet partitions by category. Store-week and within-product analyses redistribute records by their grouping keys. Four-week windows require ordering by WEEK within category or category-store. Saved physical plans expose scans, exchanges, joins, aggregates and windows."
)
if cluster:
    p(
        f'The NYU YARN run completed as <b>{cluster["application_id"]}</b>, using Spark {cluster["spark"]}. The configured allocation was two executors, two cores and 4 GB per executor, with a 4 GB driver and dynamic allocation disabled. Measured pipeline time after Spark initialization was <b>{cluster["elapsed_seconds"]:.1f} seconds</b>.'
    )
else:
    p(
        "The local full-data reference run completed with Spark 3.5.3, local[4], a 4 GB driver and 64 initial shuffle partitions. Cluster evidence must be read together with the supplied execution record; no unobserved cluster timing is asserted."
    )
table(
    [
        ["Full-pipeline measurement", "Local[4]", "YARN, 2 executors"],
        ["Pipeline seconds", "262.981", "591.681"],
        ["Successful / failed tasks", "1,453 / 0", "1,647 / 0"],
        ["Input bytes across reads", "9.192 GB", "8.976 GB"],
        ["Shuffle read / write", "3.405 / 3.042 GB", "3.401 / 3.018 GB"],
        ["Memory / disk spill", "9.463 / 0.776 GB", "0 / 0 GB"],
    ],
    [235, 130, 130],
)
p(
    "The YARN event log confirms executor IDs 1 and 2, a 586.258-second task span and 12.446 seconds from application start to first task. That last interval combines startup and initial planning; queue delay was not separately instrumented. Local and cluster hardware/storage differ, so their elapsed times are not a controlled scaling comparison.",
    "Small2",
)
p(
    "Input bytes count repeated reads, not unique source bytes. Local Parquet totals 342,011,199 bytes in 128 files (2.15-3.20 MB each), below the proposed 64-128 MiB target. Compaction should reduce small-file overhead. Local spill measures deserialized memory and serialized disk bytes separately.",
    "Small2",
)

benchfile = ROOT / "evidence/benchmark_summary.json"
if benchfile.exists():
    bench = json.loads(benchfile.read_text())
    table(
        [["Executors (2 cores each)", "Trial seconds", "Median seconds"]]
        + [
            [
                str(b["executors"]),
                ", ".join(f"{t:.2f}" for t in b["seconds"]),
                f'{sorted(b["seconds"])[1]:.2f}',
            ]
            for b in bench
        ],
        [165, 220, 110],
    )
    p(
        "The separate benchmark scans all curated rows, aggregates store-week sales, computes range windows and forces checksum totals. Three trials run per allocation. Spark caching is disabled; JIT and OS/HDFS cache effects remain. Trial 1 includes query warmup. This replaces the proposed end-to-end scaling benchmark with a narrower, repeatable analytical workload. All completed trial checksums match exactly. The shared-cluster run order was 1, 2, then 4 executors. These measurements show achieved runtimes, not a causal resource-scaling estimate.",
        "Small2",
    )
else:
    p(
        "The benchmark script measures a separate uncached curated-Parquet scan, store-week aggregation and range-window workload. It differs from the proposed full cleaning/join benchmark. Only completed trials with matching checksums should be interpreted; no unmeasured speedup is claimed.",
        "Small2",
    )
page()
h("9. Code execution and live demo")
p(
    "The submitted code package contains acquisition, Spark analysis, validation, benchmark, sensitivity, figure and report scripts. The README explains high-level logic and commands. Output directories must be new to preserve previous evidence."
)
if repo:
    p(
        f'Code repository: <link href="{repo}" color="#176B87">{repo}</link><br/>README: <link href="{repo}#readme" color="#176B87">{repo}#readme</link>'
    )
else:
    p(
        "Repository status: no repository URL has been supplied or published. The complete source and README are included in the downloadable project package. A repository/README URL remains a submission requirement to resolve before handing in this report."
    )
sub("Reproduce the full pipeline")
code(
    'python download.py --out data/raw\nspark-submit --master "local[4]" --driver-memory 4g \\\n  pipeline.py --raw "$PWD/data/raw" \\\n  --out "$PWD/data/run01" --evidence "$PWD/evidence/run01"\n\n# On Dataproc, with Spark already installed:\nbash cluster_run.sh new_run_id'
)
p(
    "Local setup requires Python 3.9+ and Spark 3.5.3 with a compatible Java runtime. Install the pinned Spark dependency and supporting libraries from requirements.txt. Set PYSPARK_PYTHON to the active environment. The NYU environment uses its supplied Spark and Python. Acquisition, Spark initialization and query timing are distinct stages."
)
sub("Demonstrate completed HDFS data")
code(
    "spark-submit --master yarn --deploy-mode client \\\n  --conf spark.dynamicAllocation.enabled=false \\\n  --num-executors 2 --executor-cores 2 --executor-memory 4g \\\n  demo.py --curated \\\n  hdfs:///user/bz3046_nyu_edu/dominicks_sales/runs/full_01/curated"
)
p(
    "The demo prints full-data totals, top-five UPCs, a rolling-window example around a missing week, and the physical plan. Show the source manifest and quality audit first. The companion demo guide allocates 15 minutes and includes likely questions. A saved-output fallback should be clearly labeled if shared-cluster scheduling delays a live execution."
)
sub("Outputs to inspect")
p(
    "source_manifest.json; evidence/local_full/*.csv; join_audit.json; schema.json; join_plan.txt; window_plan.txt; precision_sensitivity.json; figures/*.png; and the cluster evidence summary. HDFS stores quarantined facts, curated Parquet and store-week rolling results. Raw data are not embedded in the code archive.",
    "Small2",
)
page()
h("10. Challenges, lessons and improvements")
sub("Technical challenges and resolutions")
p(
    "<b>Unavailable local Java/Spark.</b> An isolated workspace environment supplied Spark 3.5.3 and a Java runtime. A Python bytecode-cache permission failure required a workspace cache path. The local reference run used Java 21; the observed NYU runtime uses Java 11. Neither required changing the data-analysis logic."
)
p(
    "<b>Browser SSH file transfer.</b> The initial upload failed authentication although the terminal connected. Reconnecting restored shell access, and project scripts were entered through the authenticated terminal. Source downloads then ran directly on the master into /tmp before HDFS ingestion. This avoided relying on the small home directory for raw CSVs."
)
p(
    "<b>Interpretation of source fields.</b> Treating PRICE as a per-item price would overstate bundle sales. Treating blank SALE as no promotion would mislabel the baseline. The codebook-guided formulas and explicit labels prevent those errors. Product descriptions can repeat across UPCs, so charts include UPC identifiers."
)
p(
    "<b>Repeated scans and spill.</b> Audits and conflict detection cause substantial shuffles and disk activity. Disk persistence keeps large facts off the driver but is not free. Parquet reduces the repeated analytical workload, and small dimensions use broadcast joins. Measured spill motivates tuning partition sizes and resource allocation rather than claiming Spark is automatically faster."
)
sub("Changes from the revised proposal")
p(
    "PySpark, Spark SQL, HDFS and Parquet remain the core design. The HDFS owner is bz3046_nyu_edu instead of the proposed jw10014_nyu_edu because this was the accessible account. Direct /tmp acquisition and HDFS put replace GCS ingest/distcp. A complete local run provides an additional reference. The scaling experiment uses curated scan/aggregate/window queries instead of rerunning every cleaning stage. Tied price thresholds form a separately reported group rather than artificially split bands."
)
sub("Lessons and future improvements")
p(
    "Data definitions and coverage checks matter as much as distributed execution. Reproducible manifests, fresh output paths and conserved totals make failures detectable. Future work should build a fixed store-UPC panel, decode calendar weeks explicitly, normalize package volume where reliable, compare alternate price-band thresholds, and use an identified design before estimating causal promotion or price effects. Performance work should randomize allocation order, repeat independent applications, inspect skew, and tune output file sizes with measured executor resources."
)
page()
h("11. Limitations and supporting material")
p(
    "The report does not claim that a class presentation, live demonstration or Brightspace submission has already occurred. The demo guide identifies material to emphasize within 15 minutes. Additional evidence that may not fit in the presentation includes the full quarantine accounting, decimal sensitivity, duplicate-key policy, gap-aware windows, matched-group denominators and task-level metrics."
)
p(
    "This analysis covers two categories in one historical chain. Missing records may reflect unavailability or reporting changes. Common store-week support does not fix changing assortment. Nominal trends mix price, quantity, package and coverage changes. The promotion variable is incompletely recorded; undocumented code G is retained in coverage tables and excluded from documented-code pairs. Descriptive averages do not control for unobserved demand or price endogeneity."
)
sub("Evidence map")
table(
    [
        ["Claim or deliverable", "Supporting file"],
        ["Data size and provenance", "source_manifest.json"],
        [
            "Validation and exclusions",
            "quality.csv; conflicts.csv; sample_validation.json",
        ],
        [
            "Sales, coverage and rankings",
            "categories.csv; common_support.csv; products.csv",
        ],
        [
            "Time and within-product patterns",
            "weekly.csv; price_paired.csv; promotion_paired.csv",
        ],
        ["Precision and execution", "precision_sensitivity.json; event_metrics.json"],
        [
            "Reproduction and demonstration",
            "README.md; pipeline.py; benchmark.py; demo.py",
        ],
    ],
    [225, 270],
)
sub("References")
p(
    '[1] James M. Kilts Center, University of Chicago Booth School of Business. Dominick\'s dataset. <link href="https://www.chicagobooth.edu/research/kilts/research-data/dominicks" color="#176B87">Dataset and downloads</link>. Retrieved December 9, 2026. Exact source URLs and hashes appear in source_manifest.json.',
    "Small2",
)
p(
    '[2] Kilts Center. Dominick\'s Data Manual, updated October 2018, pp. 9-11. <link href="https://www.chicagobooth.edu/-/media/enterprise/centers/kilts/datasets/dominicks-dataset/dominicks-manual-and-codebook_kiltscenter" color="#176B87">Manual and codebook</link>. Field definitions, bundle arithmetic and promotion caveats.',
    "Small2",
)
p(
    '[3] Apache Spark 3.5.3 documentation. <link href="https://archive.apache.org/dist/spark/docs/3.5.3/sql-performance-tuning.html" color="#176B87">SQL performance tuning</link>. Broadcast joins, partition controls and adaptive execution.',
    "Small2",
)
p(
    "[4] Project inputs: revised proposal dated October 30, 2026; Final Project Report Expectations; Final Project Grading Rubric. Course materials supplied with the task.",
    "Small2",
)
p(
    "Acknowledgment: James M. Kilts Center, University of Chicago Booth School of Business. All numeric findings in this report derive from executed project code and the provided source files.",
    "Small2",
)


def footer(c, d):
    c.setStrokeColor(colors.HexColor("#D9E0E3"))
    c.line(48, 44, 547, 44)
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#53646C"))
    c.drawString(48, 31, "CS-GY 6513-C  |  Dominick's weekly retail sales")
    c.drawRightString(547, 31, str(d.page))


SimpleDocTemplate(
    str(OUT / "Final_Project_Report.pdf"),
    pagesize=(595, 842),
    rightMargin=48,
    leftMargin=48,
    topMargin=46,
    bottomMargin=57,
    title="Distributed Analysis of Weekly Retail Sales",
    author="Bojun Zhang; Jixian Wu; Difu Chen",
).build(story, onFirstPage=footer, onLaterPages=footer)
(OUT / "Final_Project_Report.html").write_text(
    '<!doctype html><html><head><meta charset="utf-8"><title>Dominicks final report</title><style>body{max-width:900px;margin:40px auto;font:16px/1.6 Georgia;color:#173545}table{border-collapse:collapse;width:100%;font:14px/1.5 Arial}td{padding:9px;border-bottom:1px solid #ccd6dc}tr:first-child{background:#edf2f4}img{max-width:100%}pre{font-size:13px;white-space:pre-wrap;background:#f3f5f6;padding:16px}hr{margin:45px 0;border:0;border-top:1px solid #ccd6dc}</style></head><body>'
    + "".join(htmlparts)
    + "</body></html>"
)
print(OUT / "Final_Project_Report.pdf")
