from pathlib import Path
import argparse
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak,
    Table,
    TableStyle,
    Preformatted,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

R = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--output-dir", default=str(R / "reports"))
args = ap.parse_args()
O = Path(args.output_dir).resolve()
O.mkdir(parents=True, exist_ok=True)
S = getSampleStyleSheet()
S["Heading2"].fontSize=11.5
S["Heading2"].leading=14
S["Heading2"].spaceBefore=8
S["Heading2"].spaceAfter=5
S["Heading2"].keepWithNext=True
S.add(ParagraphStyle(name="B", fontSize=10.2, leading=14, spaceAfter=8))
S.add(ParagraphStyle(name="C", fontName="Courier", fontSize=8, leading=11))
story = []


def p(t):
    story.append(Paragraph(t, S["B"]))


def h(t):
    story.append(Paragraph(t, S["Heading1"]))
    story.append(Spacer(1, 10))


def sub(t):
    story.append(Paragraph(t, S["Heading2"]))


def code(t):
    story.append(Preformatted(t, S["C"]))
    story.append(Spacer(1, 12))


h("Demo and Q&A guide")
p(
    "Distributed Analysis of Weekly Retail Sales<br/>CS-GY 6513-C, Fall 2026<br/>Bojun Zhang, Jixian Wu, Difu Chen"
)
p(
    "Suggested speaking assignments below are a rehearsal plan, not a record of individual contributions. Every team member should understand the full pipeline and attend the assigned demonstration."
)
for title, txt in [
    (
        "0:00-2:00 | Problem and data | Bojun",
        "Explain the four questions and show source_manifest.json. State 31,178,308 raw records and 2.130 GB of original CSV. Explain store-UPC-week grain and historical nominal dollars.",
    ),
    (
        "2:00-5:00 | Pipeline and correctness | Jixian",
        "Show the pipeline stages and quality.csv. Walk through $2 × 6 / 3 = $4. Explain OK flags, missing rows, duplicate conflicts, zero movement and join conservation.",
    ),
    (
        "5:00-9:00 | Live execution | Difu",
        "Submit demo.py over the full curated HDFS dataset. Show category totals, product rankings, the missing-week rolling example, and a physical plan. While YARN starts, show the completed audit files and identify them as saved evidence.",
    ),
    (
        "9:00-12:00 | Findings | Bojun and Jixian",
        "Use report figures: category ratio about 3.90, matched store-week support, different unit/dollar leaders, gaps, and paired price/promotion associations. Explain why blank SALE is not a no-promotion control.",
    ),
    (
        "12:00-14:00 | Performance and limitations | Difu",
        "Show achieved executor configurations and trial times. Separate full pipeline time from the curated-query benchmark. Discuss warmup, OS/HDFS caches, spill and small Parquet files.",
    ),
    (
        "14:00-15:00 | Conclusion and handoff | All",
        "State what the pipeline establishes and what it cannot establish. Show the repository README and evidence paths. Leave the final screen ready for questions.",
    ),
]:
    sub(title)
    p(txt)
story.append(PageBreak())
h("Live demonstration commands")
p(
    "Run on the Dataproc master. The completed project is under ~/dominicks_final_20261209. If demo.py is not there yet, copy it from the final code package or clone the repository. The full pipeline must finish before running these queries."
)
code(
    "cd ~/dominicks_final_20261209\nhdfs dfs -ls /user/bz3046_nyu_edu/dominicks_sales/runs/full_01\ncat evidence/full_01/quality.csv\ncat evidence/full_01/join_audit.json"
)
code(
    "spark-submit --master yarn --deploy-mode client \\\n  --conf spark.dynamicAllocation.enabled=false \\\n  --num-executors 2 --executor-cores 2 --executor-memory 4g \\\n  demo.py --curated \\\n  hdfs:///user/bz3046_nyu_edu/dominicks_sales/runs/full_01/curated"
)
sub("Expected headline results")
p(
    "Soft drinks: 17,476,933 rows, 297,652,512 units, $483,049,971.47.<br/>Cookies: 13,179,322 rows, 62,256,181 units, $123,828,335.12.<br/>Both have 93 stores. WEEK 219 is absent from the cleaned data in both categories. A four-week range near that gap must report fewer than four observations."
)
sub("Before the demo")
p(
    "Verify your NYU session and HDFS paths. Run the short demonstration once in the assigned environment. Open the report figures, README and completed outputs. Verify that the public repository link opens and contains the final code and README. Keep the downloadable code archive available for submission."
)
sub("If the shared cluster is delayed")
p(
    "Check the YARN application state and distinguish queued startup from execution. Show saved results while waiting and label them clearly. Do not restart the entire cleaning pipeline during the 15-minute slot. Use a fresh output path for any pipeline rerun; do not overwrite the audited run."
)
story.append(PageBreak())
h("Likely questions and precise answers")
qa = [
    (
        "Why use Spark for a dataset that fits on a laptop?",
        "The course objective is a distributed implementation. The full workload uses partitioned scans, shuffles, broadcast enrichment and ordered windows. A local reference run proves the dataset does not inherently require a cluster. We report achieved performance instead of assuming speedup.",
    ),
    (
        "How do you meet the 1 GB requirement?",
        "The two original extracted movement CSVs total 2,130,298,445 bytes. ZIP archives are smaller, and we do not add duplicate representations or synthetic data. The manifest proves source bytes and counts.",
    ),
    (
        "Why divide by QTY?",
        "PRICE is the price of a bundle and MOVE counts sold units of the UPC. PRICE × MOVE / QTY is the documented sales formula. Multipack size in the UPC description is a separate concept from QTY.",
    ),
    (
        "Why retain zero-movement rows?",
        "They are observed weeks with no recorded movement. Removing them changes coverage and average units. All retained zero-price rows have zero movement, and positive-price comparisons exclude them.",
    ),
    (
        "Why do exclusion counts appear to overlap?",
        "Reasons are independent flags. For example, zero-price positive-movement records already have OK=0. We report the union of rejected rows, not a sum of every flag.",
    ),
    (
        "Does promotion cause the observed higher sales?",
        "The data support an association only. Recorded promotions are selected, timing may respond to demand, and blank SALE can still contain promotions. Within-store-UPC pairing controls identity but not time-varying confounding.",
    ),
    (
        "How are price terciles defined?",
        "Approximate one-third and two-thirds thresholds within category-store-UPC among positive-price rows. Equal thresholds form a separate tied group. Paired summaries require both low and high bands and weight each eligible group equally.",
    ),
    (
        "Why use rangeBetween instead of rowsBetween?",
        "rangeBetween(-3,0) represents the current WEEK and three numerical predecessors. rowsBetween(-3,0) would silently cross a long missing interval by taking four observations.",
    ),
    (
        "What does common support fix?",
        "It aligns the store-week pairs available in both categories. It does not equalize products, package sizes, availability, or consumer preferences.",
    ),
    (
        "What is the most useful next improvement?",
        "Compact the small Parquet files and benchmark randomized, independent applications. For business inference, build a fixed store-UPC panel and a credible identification design before estimating causal price effects.",
    ),
]
for q, a in qa:
    sub(q)
    p(a)


def foot(c, d):
    c.setFont("Helvetica", 8)
    c.drawString(45, 27, "Dominick's project demo guide")
    c.drawRightString(550, 27, str(d.page))


SimpleDocTemplate(
    str(O / "Demo_and_QA_Guide.pdf"),
    pagesize=(595, 842),
    leftMargin=45,
    rightMargin=45,
    topMargin=42,
    bottomMargin=48,
).build(story, onFirstPage=foot, onLaterPages=foot)
