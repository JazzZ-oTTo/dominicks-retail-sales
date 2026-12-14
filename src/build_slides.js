// Editable PowerPoint charts and diagrams from the independently verified run.
const fs = require("fs");
const path = require("path");
const pptxgen = require("../tools/node_modules/pptxgenjs");
const JSZip = require("../tools/node_modules/jszip");
async function applyTheme(file, theme) {
  const z = await JSZip.loadAsync(fs.readFileSync(file));
  const slots = [
    "dk1",
    "lt1",
    "dk2",
    "lt2",
    "accent1",
    "accent2",
    "accent3",
    "accent4",
    "accent5",
    "accent6",
    "hlink",
    "folHlink",
  ];
  const colors =
    '<a:clrScheme name="' +
    theme.name +
    '">' +
    slots
      .map(
        (k) =>
          "<a:" +
          k +
          '><a:srgbClr val="' +
          theme.colors[k] +
          '"/></a:' +
          k +
          ">",
      )
      .join("") +
    "</a:clrScheme>";
  const original = await z.file("ppt/theme/theme1.xml").async("string");
  z.file(
    "ppt/theme/theme1.xml",
    original.replace(/<a:clrScheme\b[\s\S]*?<\/a:clrScheme>/, colors),
  );
  fs.writeFileSync(
    file,
    await z.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }),
  );
}
const root = path.resolve(__dirname, "..");
const data = JSON.parse(
  fs.readFileSync(path.join(root, "delivery/presentation_data.json"), "utf8"),
);
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.author = "Bojun Zhang; Jixian Wu; Difu Chen";
pres.subject = "CS-GY 6513-C final project";
pres.title = "Distributed Analysis of Weekly Retail Sales";
pres.lang = "en-US";
const THEME = {
  name: "Retail Research",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: "202333",
    lt1: "FFFFFF",
    dk2: "626875",
    lt2: "F4F1F7",
    accent1: "57068C",
    accent2: "B47700",
    accent3: "788395",
    accent4: "9F83B5",
    accent5: "D2B77E",
    accent6: "BBC2CC",
    hlink: "57068C",
    folHlink: "8B62A8",
  },
};
pres.theme = {
  headFontFace: THEME.headFontFace,
  bodyFontFace: THEME.bodyFontFace,
};
const C = pres.SchemeColor;
pres.defineSlideMaster({
  title: "COVER",
  background: { color: C.background1 },
  objects: [
    {
      placeholder: {
        options: {
          name: "title",
          type: "title",
          x: 0.65,
          y: 1.0,
          w: 11.8,
          h: 1.65,
          fontSize: 38,
          bold: true,
          color: C.accent1,
          margin: 0,
        },
      },
    },
    {
      placeholder: {
        options: {
          name: "subtitle",
          type: "body",
          x: 0.65,
          y: 2.9,
          w: 11.6,
          h: 1.0,
          fontSize: 21,
          color: C.text1,
          margin: 0,
        },
      },
    },
  ],
  slideNumber: { x: 12.2, y: 7.12, color: C.text2, fontSize: 10 },
});
pres.defineSlideMaster({
  title: "BODY",
  background: { color: C.background1 },
  objects: [
    {
      placeholder: {
        options: {
          name: "title",
          type: "title",
          x: 0.6,
          y: 0.4,
          w: 12.1,
          h: 0.65,
          fontSize: 36,
          bold: true,
          color: C.accent1,
          margin: 0,
        },
      },
    },
    {
      placeholder: {
        options: {
          name: "subtitle",
          type: "body",
          x: 0.6,
          y: 1.12,
          w: 12.1,
          h: 0.5,
          fontSize: 15,
          color: C.text2,
          margin: 0,
        },
      },
    },
    {
      text: {
        text: "CS-GY 6513-C  |  Fall 2026",
        options: {
          x: 0.6,
          y: 7.13,
          w: 6,
          h: 0.18,
          fontSize: 10,
          color: C.text2,
          margin: 0,
          isTextBox: true,
        },
      },
    },
  ],
  slideNumber: { x: 12.2, y: 7.1, color: C.text2, fontSize: 10 },
});
function text(s, t, x, y, w, h, size = 18, extra = {}) {
  s.addText(t, {
    x,
    y,
    w,
    h,
    fontSize: size,
    color: C.text1,
    margin: 0,
    breakLine: false,
    isTextBox: true,
    objectName: "Body text",
    ...extra,
  });
}
function block(s, title, body, x, y, w, h) {
  s.addShape(pres.ShapeType.rect, {
    x,
    y,
    w,
    h,
    fill: { color: C.background2 },
    line: { color: C.background2 },
    objectName: title + " panel",
  });
  text(s, title, x + 0.2, y + 0.18, w - 0.4, 0.45, 20, {
    bold: true,
    color: C.accent1,
    objectName: "Panel heading",
  });
  text(s, body, x + 0.2, y + 0.85, w - 0.4, h - 1.0, 17);
}
function notes(s, cue, sources) {
  s.addNotes("Notes\n" + cue + "\n\nSources\n" + sources);
}
function slide(title, subtitle, section = "Analysis") {
  const s = pres.addSlide({ masterName: "BODY", sectionTitle: section });
  s.addText(title, { placeholder: "title", objectName: "Title" });
  s.addText(subtitle, { placeholder: "subtitle", objectName: "Subtitle" });
  return s;
}
function chartOpts(x, y, w, h, extra = {}) {
  return {
    x,
    y,
    w,
    h,
    showTitle: false,
    showLegend: true,
    legendPos: "b",
    legendFontFace: "+mn-lt",
    legendFontSize: 12,
    catAxisLabelFontFace: "+mn-lt",
    valAxisLabelFontFace: "+mn-lt",
    catAxisLabelFontSize: 12,
    valAxisLabelFontSize: 11,
    catAxisLabelColor: "626875",
    valAxisLabelColor: "626875",
    valGridLine: { color: "E5E3EA", width: 0.5 },
    catGridLine: { style: "none" },
    showBorder: false,
    chartColors: ["57068C", "B47700", "788395"],
    showValue: false,
    showCatName: false,
    showSerName: false,
    ...extra,
  };
}
pres.addSection({ title: "Introduction" });
let s = pres.addSlide({ masterName: "COVER", sectionTitle: "Introduction" });
s.addText("Distributed Analysis\nof Weekly Retail Sales", {
  placeholder: "title",
  objectName: "Title",
});
s.addText(
  "Dominick's soft drinks and cookies\nA full-data Spark workflow with independently checked results",
  { placeholder: "subtitle", objectName: "Subtitle" },
);
text(
  s,
  "Bojun Zhang  bz3046\nJixian Wu  jw10014\nDifu Chen  dc5902",
  0.65,
  4.2,
  7,
  1.1,
  18,
);
text(s, "CS-GY 6513-C, Fall 2026", 0.65, 6.6, 9, 0.3, 15, { color: C.text2 });
notes(
  s,
  "Introduce the research question: how do historical sales patterns differ across products, prices, promotions and observed weeks? Explain that the new run uses original inputs and our own HDFS namespace. Speaking roles remain a team decision.",
  "Revised proposal; evidence/source_manifest.json; evidence/verified_summary.json.",
);
s = slide(
  "Questions and data scope",
  "Historical Chicago-area chain observations; weekly store-UPC records",
  "Introduction",
);
block(
  s,
  "31.18 million records",
  "Two complete movement files\n2.130 GB uncompressed\n93 stores per category",
  0.65,
  1.95,
  5.2,
  2.2,
);
block(
  s,
  "Four questions",
  "Which products lead sales?\nHow do the categories compare?\nHow do weekly patterns change?\nHow do price/promotion weeks differ?",
  6.2,
  1.95,
  6.45,
  2.2,
);
text(s, "One row = category × store × UPC × week", 0.8, 4.75, 11.8, 0.6, 25, {
  bold: true,
});
text(
  s,
  "MOVE counts the selling unit of a UPC. Multipacks and single bottles are different units.\nSales are historical nominal USD; the week index has not been converted to calendar dates.",
  0.8,
  5.65,
  11.5,
  0.8,
  17,
);
notes(
  s,
  "Explain why the grain matters: records are neither customer receipts nor shopper baskets. The data exceed 1 GB using original extracted movement bytes alone; do not add ZIP and CSV sizes.",
  "source_manifest.json; original Kilts codebook pp. 9-11.",
);
pres.addSection({ title: "Methods" });
s = slide(
  "Pipeline and measurement",
  "Shared HDFS storage; distributed PySpark computation; compact outputs only",
  "Methods",
);
const stages = [
  ["Original files", "Hashes and schema"],
  ["Validated facts", "Reject and deduplicate"],
  ["Product join", "Conserve totals"],
  ["Parquet", "Shared curated data"],
  ["Analysis", "Groups and windows"],
];
stages.forEach((v, i) => {
  let x = 0.65 + i * 2.5;
  s.addShape(pres.ShapeType.rect, {
    x,
    y: 2,
    w: 2.1,
    h: 1.65,
    fill: { color: C.background2 },
    line: { color: C.background2 },
    objectName: v[0] + " stage",
  });
  text(s, v[0], x + 0.15, 2.15, 1.8, 0.65, 17, {
    bold: true,
    color: C.accent1,
  });
  text(s, v[1], x + 0.15, 2.95, 1.8, 0.5, 14);
  if (i < 4)
    s.addShape(pres.ShapeType.chevron, {
      x: x + 2.18,
      y: 2.65,
      w: 0.18,
      h: 0.3,
      fill: { color: C.text2 },
      line: { color: C.text2 },
      objectName: "Pipeline connector",
    });
});
text(s, "Dollar sales = PRICE × MOVE / QTY", 0.85, 4.35, 11.8, 0.6, 29, {
  bold: true,
});
text(
  s,
  "Example: a $2 bundle of 3 selling units, with MOVE = 6, gives $4 in sales",
  0.85,
  5.2,
  11.8,
  0.5,
  20,
);
text(
  s,
  "Pandas and plotting receive summary tables, never the complete fact dataset",
  0.85,
  6.15,
  11.8,
  0.4,
  16,
  { color: C.text2 },
);
notes(
  s,
  "PRICE is a bundle price, and QTY is the pricing bundle size. The package size of a UPC is a separate concept. The small product dimension is broadcast. Explain the roles of HDFS, YARN and Spark without conflating storage with computation.",
  "src/retail.py; join_audit.json; original codebook pp. 9-11.",
);
s = slide(
  "Quality checks before interpretation",
  "Rejected reasons overlap; the union is the excluded count",
  "Methods",
);
const retainedM = data.retained / 1e6,
  rejectedM = data.rejected / 1e6;
s.addChart(
  pres.ChartType.bar,
  [
    {
      name: "Records (millions)",
      labels: ["Retained", "Rejected"],
      values: [retainedM, rejectedM],
    },
  ],
  chartOpts(0.75, 2.0, 7.2, 2.5, {
    barDir: "bar",
    showLegend: false,
    catAxisLabelFontSize: 14,
    catAxisLabelColor: "202333",
    showValue: true,
    dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.00",
    showTitle: true,
    title: "Original records after validation (millions)",
    titleFontSize: 17,
  }),
);
block(
  s,
  "Metadata distinction",
  `${data.unmatched} unmatched fact rows\n${data.missing_description} matched rows with no description`,
  8.3,
  2.05,
  4.3,
  2.35,
);
text(
  s,
  "Checks: valid numbers and keys; OK flag; positive QTY; safe zero-price handling;\nexact duplicates and conflicting keys; counts, units and sales conserved by joins",
  0.85,
  5,
  11.6,
  0.9,
  18,
);
text(
  s,
  "Adversarial fixtures + 20,000-row independent sample + full-source Decimal reconciliation",
  0.85,
  6.25,
  11.6,
  0.4,
  16,
  { color: C.text2 },
);
notes(
  s,
  "Do not equate a missing description with an unmatched dimension key. Carry a marker from the product table. Explain why observed zero movement is retained and missing weeks are not imputed as zeros.",
  "quality.csv; metadata_quality.csv; fixture/fixture_validation.json; independent_full_validation.json.",
);
pres.addSection({ title: "Results" });
s = slide(
  "Category sales and product leaders",
  "Historical cumulative nominal sales; not annual or total-chain revenue",
  "Results",
);
s.addChart(
  pres.ChartType.bar,
  [
    {
      name: "All retained observations",
      labels: data.category.map((x) => x.category),
      values: data.category.map((x) => x.sales_m),
    },
    {
      name: "Common store-week support",
      labels: data.category.map((x) => x.category),
      values: data.category.map((x) => x.common_m),
    },
  ],
  chartOpts(0.65, 1.95, 8, 4.5, {
    barDir: "col",
    barGrouping: "clustered",
    showValue: true,
    dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.0",
    valAxisTitle: "Nominal sales ($ millions)",
    showValAxisTitle: true,
  }),
);
const ratio = data.category[0].sales_m / data.category[1].sales_m;
block(
  s,
  "Highest-sales products",
  data.leaders
    .map((x) => `${x.name} (${x.size})\n$${x.sales_m.toFixed(2)}m`)
    .join("\n\n"),
  9,
  2.05,
  3.6,
  3.25,
);
text(s, ratio.toFixed(2) + "× category sales ratio", 9, 5.6, 3.6, 0.7, 22, {
  bold: true,
});
text(
  s,
  data.common_store_weeks.toLocaleString("en-US") + " aligned store-week pairs",
  9,
  6.4,
  3.6,
  0.5,
  15,
  { color: C.text2 },
);
notes(
  s,
  "Common support aligns store-week observations but not assortment, package sizes or product availability. Product and weekly sales tables independently sum to these category totals. The leaders are specific UPC packages; use their preserved source identifiers when asked.",
  "categories.csv; common_support.csv; products.csv; verified_summary.json summary_reconciliation.",
);
s = slide(
  "Weekly sales and reporting gaps",
  "Four-week numerical ranges; only complete ranges are plotted",
  "Results",
);
s.addChart(
  pres.ChartType.line,
  [
    {
      name: "Soft drinks",
      labels: Array.from({ length: 399 }, (_, i) =>
        i === 0 || i === 398 || (i + 1) % 50 === 0 ? String(i + 1) : "",
      ),
      values: data.weekly.sdr,
    },
    {
      name: "Cookies",
      labels: Array.from({ length: 399 }, (_, i) =>
        i === 0 || i === 398 || (i + 1) % 50 === 0 ? String(i + 1) : "",
      ),
      values: data.weekly.coo,
    },
  ],
  chartOpts(0.65, 1.9, 12.0, 4.3, {
    lineDataSymbol: "none",
    lineSize: 2,
    catAxisLabelFrequency: "1",
    catAxisTitle: "Source WEEK index",
    showCatAxisTitle: true,
    catAxisMajorTickMark: "none",
    catAxisMinorTickMark: "none",
    showCatName: false,
    valAxisTitle: "Nominal sales ($ millions)",
    showValAxisTitle: true,
    displayBlanksAs: "gap",
  }),
);
text(
  s,
  "Missing WEEK 219 must remain a gap. Coverage and assortment can change over time.",
  0.85,
  6.4,
  11.7,
  0.45,
  17,
  { color: C.text2 },
);
notes(
  s,
  "Use the PDF figure to show contributing store counts if asked. rangeBetween(-3,0) differs from taking the last four observed rows. Calendar seasons and holidays are not inferred from the numeric WEEK index.",
  "weekly.csv; window_plan.txt; src/retail.py numeric range window.",
);
s = slide(
  "Price and recorded promotion associations",
  "Equal-weight comparisons within store-UPC groups; descriptive relationships",
  "Results",
);
s.addChart(
  pres.ChartType.bar,
  [
    {
      name: "Low price band",
      labels: data.price.map((x) => x.category),
      values: data.price.map((x) => x.low),
    },
    {
      name: "High price band",
      labels: data.price.map((x) => x.category),
      values: data.price.map((x) => x.high),
    },
  ],
  chartOpts(0.65, 2, 5.7, 3.8, {
    barDir: "col",
    barGrouping: "clustered",
    showTitle: true,
    title: "Price bands",
    titleFontSize: 19,
    showValue: true,
    dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.0",
  }),
);
let promS = data.promotion
  .filter((x) => x.category === "sdr")
  .sort((a, b) => a.SALE.localeCompare(b.SALE));
s.addChart(
  pres.ChartType.bar,
  [
    {
      name: "Recorded promotion",
      labels: promS.map((x) => x.SALE),
      values: promS.map((x) => x.coded_mean),
    },
    {
      name: "Paired blank-code weeks",
      labels: promS.map((x) => x.SALE),
      values: promS.map((x) => x.blank_mean),
    },
  ],
  chartOpts(6.85, 2, 5.7, 3.8, {
    barDir: "col",
    barGrouping: "clustered",
    showTitle: true,
    title: "Soft-drink promotion codes",
    titleFontSize: 19,
    showValue: true,
    dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.0",
  }),
);
text(
  s,
  "Vertical axes: mean selling units per observed week. Blank SALE is unknown promotion status.\nPairing controls store/product identity, not demand changes, seasonality or promotion selection.",
  0.85,
  6.15,
  11.8,
  0.65,
  16,
  { color: C.text2 },
);
notes(
  s,
  "Do not call these estimates causal uplift or elasticity. Price thresholds are approximate within-group terciles. Equal thresholds form tied groups; low/high pairing requires both bands. Each promotion code has a different eligible baseline. B is Bonus Buy, C is Coupon, S is a price reduction.",
  "price_paired.csv; price_thresholds.csv; promotion_paired.csv; original codebook.",
);
pres.addSection({ title: "Execution" });
s = slide(
  "Measured distributed execution",
  "Raw CSV validation, deduplication, join, aggregation and range-window workload",
  "Execution",
);
s.addChart(
  pres.ChartType.bar,
  [
    {
      name: "Median query time",
      labels: data.benchmark.map((x) => String(x.executors) + " executors"),
      values: data.benchmark.map((x) => x.median_seconds),
    },
  ],
  chartOpts(0.65, 2, 7.2, 4.1, {
    barDir: "col",
    showLegend: false,
    showValue: true,
    dataLabelPosition: "outEnd",
    dataLabelFormatCode: '0.0"s"',
    valAxisTitle: "Seconds",
    showValAxisTitle: true,
  }),
);
block(
  s,
  "9 fresh applications",
  "Three trials per allocation\nOrder shuffled within each round\nAll checksums agree exactly",
  8.35,
  2.0,
  4.25,
  2.55,
);
text(
  s,
  "2 cores and 4 GB per executor\nNo Spark cache across applications\nOS/HDFS caches and cluster load remain",
  8.55,
  5.0,
  4.0,
  1.1,
  17,
);
notes(
  s,
  "Distinguish the full pipeline duration from this timed logical workload. Application startup, acquisition, artifact writes and price/promotion analysis are excluded. The allocation order and all per-trial JSON records are preserved. Avoid claiming a controlled causal speedup.",
  "benchmark_results.json; benchmark_order.json; verified_summary.json event_metrics and yarn_states.",
);
s = slide(
  "Live demo on our full HDFS dataset",
  "Show an actual new application and explain its output",
  "Execution",
);
block(
  s,
  "1. Read the full data",
  "Category totals\nProduct-key matches\nMissing descriptions",
  0.7,
  2.1,
  3.75,
  2.5,
);
block(
  s,
  "2. Inspect results",
  "Top three UPCs\nThe missing-week window\nExact source and application ID",
  4.8,
  2.1,
  3.75,
  2.5,
);
block(
  s,
  "3. Show the plan",
  "Parquet scan\nAggregation and exchange\nDistributed execution",
  8.9,
  2.1,
  3.75,
  2.5,
);
text(
  s,
  "Account: jw10014_nyu_edu\nHDFS: " + data.hdfs_base + "/full/curated",
  0.85,
  5.3,
  11.8,
  0.9,
  15,
);
notes(
  s,
  "Switch from PowerPoint to the cluster terminal and run the README command. The full workflow was rehearsed separately. If the shared queue delays admission, show labelled saved evidence while waiting; do not describe saved results as live. Timing and speaking roles are intentionally unassigned.",
  "src/demo.py; evidence/demo_rehearsal.log; README.md live demonstration.",
);
s = slide(
  "Conclusions and remaining limitations",
  "A reproducible sales analysis with explicit measurement boundaries",
  "Execution",
);
block(
  s,
  "What the evidence supports",
  "Traceable full-data sales totals\nStable category comparison on common support\nWithin-product descriptive associations",
  0.7,
  2.05,
  5.95,
  2.9,
);
block(
  s,
  "What needs a different study",
  "Causal price or promotion effects\nFixed-panel growth comparisons\nPhysical-volume and calendar interpretations",
  6.95,
  2.05,
  5.65,
  2.9,
);
text(
  s,
  "Next: fixed store-UPC panels, verified calendar mapping, and performance trials across days\nQuestions",
  0.85,
  5.6,
  11.8,
  0.9,
  20,
  { bold: true },
);
notes(
  s,
  "Be prepared to explain every stage at a high level. Future work should follow the identified limitations rather than adding unsupported claims. Thank the Kilts Center for the original academic dataset.",
  "Final report sections 5-8; source_manifest.json; README.md.",
);
async function main() {
  const output = path.join(root, "delivery/Dominicks_Final_Presentation.pptx");
  await pres.writeFile({ fileName: output });
  await applyTheme(output, THEME);
  console.log(output);
}
main().catch((e) => {
  console.error(e);
  process.exit(1);
});
