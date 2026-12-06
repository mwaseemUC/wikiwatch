// WikiWatch final deck. Every number comes from eda/output/query_results, ai/output, eda/output/ask_it_twice_*.md
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const OUT = process.argv[2];
// No speaker notes: the full talk track is in docs/recording_script.md

const THEME = {
  name: "WikiWatch",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: "1E2430", lt1: "FFFFFF", dk2: "5B6472", lt2: "F2F3F5",
    accent1: "D9531E", accent2: "1E2430", accent3: "9AA5B4", accent4: "2A8C82", accent5: "E9B949", accent6: "DDE2E8",
    hlink: "D9531E", folHlink: "A33F17",
  },
};
const HEX = THEME.colors;
const MONO = "Courier New";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "WikiWatch: final presentation";
pres.author = "Mohammed Afnan Waseem";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "WW_TITLE",
  background: { color: HEX.lt2 },
  objects: [],
});
pres.defineSlideMaster({
  title: "WW_CONTENT",
  background: { color: HEX.lt2 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "kicker", type: "body", x: 0.6, y: 0.35, w: 12.1, h: 0.35, fontFace: MONO,
        fontSize: 12, bold: true, color: C.accent1, margin: 0, valign: "middle" }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.72, w: 12.1, h: 1.0, fontSize: 28, bold: true,
        color: C.text1, margin: 0, valign: "top", align: "left" }, text: "" } },
    { text: { text: "WikiWatch  |  ADSP 32030 final  |  Mohammed Afnan Waseem", options: { x: 0.6, y: 7.05, w: 8, h: 0.3,
        fontSize: 10, color: C.text2, margin: 0, fontFace: MONO } } },
  ],
  slideNumber: { x: 12.2, y: 7.05, w: 0.5, h: 0.3, fontSize: 10, color: HEX.dk2, fontFace: MONO, align: "right" },
});

let n = 0; // slide counter
function content(section, kicker, title) {
  const s = pres.addSlide({ masterName: "WW_CONTENT", sectionTitle: section });
  n++;
  s.addText(kicker, { placeholder: "kicker" });
  s.addText(title, { placeholder: "title" });
  return s;
}
function card(s, x, y, w, h, name, fill) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill || C.background1 },
    line: { color: HEX.accent6, width: 0.75 }, objectName: name });
}
function stat(s, x, y, w, big, label, opts = {}) {
  s.addText(big, { x, y, w, h: 0.75, fontSize: opts.size || 36, bold: true, color: opts.color || C.accent1, margin: 0,
    isTextBox: true, valign: "bottom", fit: "none" });
  s.addText(label, { x, y: y + 0.8, w, h: opts.lh || 0.7, fontSize: 13, color: C.text2, margin: 0, isTextBox: true,
    valign: "top" });
}
function para(s, runs, x, y, w, h, size = 15) {
  s.addText(runs, { x, y, w, h, fontSize: size, color: C.text1, margin: 0, isTextBox: true, valign: "top",
    paraSpaceAfter: 8 });
}
const B = (t) => ({ text: t, options: { bold: true } });
const T = (t, o = {}) => ({ text: t, options: o });
const chartBase = (extra) => Object.assign({
  catAxisLabelColor: HEX.dk2, valAxisLabelColor: HEX.dk2, catAxisLabelFontSize: 11, valAxisLabelFontSize: 10,
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt",
  dataLabelFontSize: 11, dataLabelColor: HEX.dk1, showValue: true, dataLabelPosition: "outEnd",
  valGridLine: { color: "E3E6EA", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
  titleFontFace: "+mn-lt", titleColor: HEX.dk1, titleFontSize: 13,
}, extra);

// 1. Title -----------------------------------------------------------------------------------------
{
  pres.addSection({ title: "Opening" });
  const s = pres.addSlide({ masterName: "WW_TITLE", sectionTitle: "Opening" });
  n++;
  s.addText("ADSP 32030  |  FINAL PROJECT  |  DECEMBER 2026", { x: 0.6, y: 0.5, w: 10, h: 0.35, fontFace: MONO,
    fontSize: 12, bold: true, color: C.accent1, margin: 0, isTextBox: true });
  s.addText("WikiWatch", { x: 0.6, y: 1.0, w: 10, h: 1.3, fontSize: 72, bold: true, color: C.text1, margin: 0,
    isTextBox: true });
  s.addText("A live board of Wikipedia pages under attack, checked against real reverts", { x: 0.6, y: 2.35, w: 11,
    h: 0.6, fontSize: 22, color: C.text2, margin: 0, isTextBox: true });
  const cards = [
    ["85,863,830", "edit events streamed and processed, Nov 8 to Dec 6"],
    ["13.1x", "how much more often the board's top 20 hold a still-live bad edit than 20 random pages"],
    ["12 of 12", "edits Claude called vandalism, reading only the diff, that were really reverted"],
  ];
  cards.forEach(([big, lab], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 3.55, 3.8, 2.0, "stat card " + (i + 1));
    stat(s, x + 0.3, 3.7, 3.3, big, lab, { size: 34, lh: 0.75 });
  });
  s.addText("Mohammed Afnan Waseem  |  mwaseem@uchicago.edu", { x: 0.6, y: 6.25, w: 8, h: 0.35, fontSize: 14,
    color: C.text1, margin: 0, isTextBox: true });
  s.addText("Live board: wikiwatch-dashboard.vercel.app  |  Code: github.com/mwaseemUC/wikiwatch", { x: 0.6, y: 6.65,
    w: 11, h: 0.35, fontFace: MONO, fontSize: 11, color: C.text2, margin: 0, isTextBox: true });
}

// 2. Problem -----------------------------------------------------------------------------------------
{
  pres.addSection({ title: "Problem and answer" });
  const s = content("Problem and answer", "01 / THE PROBLEM",
    "Vandalism stays live until a volunteer notices it. Patrollers need to know where to look first");
  para(s, [
    B("Who has the problem: "), T("volunteer patrollers, and every search engine and AI pipeline that reads Wikipedia.", { breakLine: true }),
    B("Why it matters: "), T("of edits later reverted by someone else, the median one stays live 68 min, and 51.2% stay live over an hour.", { breakLine: true }),
    B("What we built: "), T("a ranked board of page-hours under attack (revert bursts, temporary-account spikes, large deletions), refreshed in the cloud every 12 hours."),
  ], 0.6, 2.0, 5.6, 4.2, 16);
  card(s, 6.6, 1.95, 6.1, 4.85, "board card");
  s.addText("Pages under attack  |  latest 24 h on the live board", { x: 6.85, y: 2.1, w: 5.6, h: 0.35, fontSize: 13,
    bold: true, color: C.text1, margin: 0, isTextBox: true });
  const rows = [
    ["enwiki", "Bigg Boss (Hindi TV series) season 20", 86.0, "61 temporary-account edits, 5 reverts"],
    ["enwiki", "User talk:JBW/Open", 81.0, "edit war: 15 reverts by 9 users"],
    ["kuwiki", "Albert Einstein", 72.0, "edit war: 20 reverts by 2 users"],
    ["enwiki", "James Woods", 69.4, "edit war: 13 reverts by 6 users"],
    ["enwiki", "Dik Dik", 55.0, "edit war: 9 reverts by 7 users"],
  ];
  rows.forEach(([w, t, sc, why], i) => {
    const y = 2.6 + i * 0.8;
    s.addText(String(i + 1).padStart(2, "0"), { x: 6.85, y, w: 0.45, h: 0.35, fontFace: MONO, fontSize: 13, bold: true,
      color: C.accent1, margin: 0, isTextBox: true });
    s.addText([B(t), T("  " + w, { color: HEX.dk2, fontSize: 11 })], { x: 7.3, y, w: 3.9, h: 0.35, fontSize: 13,
      color: C.text1, margin: 0, isTextBox: true, fit: "shrink" });
    s.addText(why, { x: 7.3, y: y + 0.33, w: 3.9, h: 0.3, fontSize: 11, color: C.text2, margin: 0, isTextBox: true });
    s.addShape(pres.shapes.RECTANGLE, { x: 11.25, y: y + 0.1, w: 1.15 * sc / 86, h: 0.18, fill: { color: C.accent1 },
      line: { type: "none" }, objectName: "score bar " + (i + 1) });
    s.addText(sc.toFixed(sc % 1 ? 1 : 0), { x: 11.25, y: y + 0.32, w: 1.2, h: 0.28, fontSize: 11, color: C.text2,
      margin: 0, isTextBox: true });
  });
  s.addText("attack score, 01_pages_under_attack.sql, run of Dec 6", { x: 6.85, y: 6.42, w: 5.6, h: 0.3, fontFace: MONO,
    fontSize: 10, color: C.text2, margin: 0, isTextBox: true });
}

// 3. Answer up front ----------------------------------------------------------------------------------
{
  const s = content("Problem and answer", "02 / THE ANSWER IN ONE SLIDE",
    "The board points at live bad edits 13.1x better than chance, and Claude adds a precise second check");
  const cards = [
    ["11.8% vs 0.9%", "of shown pages hold a bad edit still live at the end of the hour: board top 20 vs 20 random pages, 683 hours"],
    ["1 h 45 min", "median time the board shows that page before someone reverts the bad edit (random pages: 9 h 21 min)"],
    ["31.1%", "of 269,742 tagged reverts are caught by an English comment regex; MediaWiki's revert tags see all of them"],
    ["1.000", "Claude's precision on 81 scored edits: 12 called vandalism, 12 really reverted; ROC AUC 0.920"],
  ];
  cards.forEach(([big, lab], i) => {
    const x = 0.6 + (i % 2) * 6.15, y = 2.0 + Math.floor(i / 2) * 2.45;
    card(s, x, y, 5.95, 2.2, "answer card " + (i + 1));
    stat(s, x + 0.35, y + 0.2, 5.3, big, lab, { size: 36, lh: 1.0 });
  });
}

// 4. Data -------------------------------------------------------------------------------------------
{
  pres.addSection({ title: "Data and EDA" });
  const s = content("Data and EDA", "03 / THE DATA",
    "Two public Wikimedia feeds over four weeks: 85.9 million edit events");
  const cards = [
    ["85,863,830", "recentchange events, every edit on every wiki, Nov 8 to Dec 6"],
    ["24,081,217", "page_change events with MediaWiki's own revert tags, Nov 22 to Dec 6"],
    ["0", "rows lost or doubled: bronze row counts equal the collector's totals"],
    ["364,213", "reverts found, tag first, comment regex only as a fallback"],
  ];
  cards.forEach(([big, lab], i) => {
    const x = 0.6 + (i % 2) * 3.35, y = 2.0 + Math.floor(i / 2) * 2.4;
    card(s, x, y, 3.15, 2.15, "data card " + (i + 1));
    stat(s, x + 0.25, y + 0.15, 2.7, big, lab, { size: 28, lh: 1.0 });
  });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 7.5, y: 2.0, w: 5.2, h: 4.55, rectRadius: 0.08,
    fill: { color: C.text1 }, line: { type: "none" }, objectName: "code panel" });
  s.addText([
    T("// page_change: one edit, with its revert tag", { color: HEX.accent3, breakLine: true }),
    T("{ \"meta\": { \"id\", \"dt\" },", { breakLine: true }),
    T("  \"wiki_id\", \"page\": { \"page_id\", \"page_title\" },", { breakLine: true }),
    T("  \"performer\": { \"edit_count\", \"is_temp\" },", { breakLine: true }),
    T("  \"revision\": { \"rev_id\",", { breakLine: true }),
    T("    \"revert\": {", { color: HEX.accent5, breakLine: true }),
    T("      \"method\": undo | rollback | manual,", { color: HEX.accent5, breakLine: true }),
    T("      \"rev_reverted_oldest_id\",", { color: HEX.accent5, breakLine: true }),
    T("      \"rev_reverted_newest_id\" } } }", { color: HEX.accent5, breakLine: true }),
    T(" ", { breakLine: true }),
    T("// joined to recentchange on (wiki, rev_id)", { color: HEX.accent3, breakLine: true }),
    T("// the same in every language: no regex", { color: HEX.accent3 }),
  ], { x: 7.8, y: 2.2, w: 4.7, h: 4.2, fontFace: MONO, fontSize: 12, color: C.background1, margin: 0,
    isTextBox: true, valign: "top" });
  s.addText("Wikimedia EventStreams: free, no key, CC BY-SA 4.0, about 7 days of history",
    { x: 0.6, y: 6.7, w: 6.7, h: 0.3, fontSize: 11, color: C.text2, margin: 0, isTextBox: true });
}


// 5. Challenges ---------------------------------------------------------------------------------------
{
  const s = content("Data and EDA", "04 / WHAT MADE IT HARD",
    "A stream that forgets after 7 days, delivers twice, and runs on free tiers");
  const ch = [
    ["7-day memory", "The feed keeps about 7 days. The collector started early and always resumes from a saved position (Last-Event-ID).",
      "It merges two data-center topics; a quiet one once stopped the run early. Now each topic is tracked and continuity is checked on every resume."],
    ["Repeats and gaps", "A resumed stream can deliver an event twice, and the server closes the connection about every 15 minutes.",
      "Silver dedupes with an insert-only MERGE on event_id (1 duplicate found). Bronze row counts equal the collector's totals."],
    ["Free tiers", "Databricks Free Edition: serverless only, limited internet, a daily quota. Atlas M0: 512 MB.",
      "Tested first that Databricks reaches the stream; 12 h schedule. Full history stays in Delta, only the hot slice goes to Atlas."],
  ];
  ch.forEach(([h, prob, fix], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 2.0, 3.85, 3.75, "challenge " + (i + 1));
    s.addText(String(i + 1).padStart(2, "0") + "  " + h, { x: x + 0.25, y: 2.15, w: 3.4, h: 0.45, fontSize: 18, bold: true,
      color: C.accent1, margin: 0, isTextBox: true });
    para(s, [B("Problem: "), T(prob, { breakLine: true }), B("Handled: "), T(fix)], x + 0.25, 2.7, 3.4, 3.0, 14);
  });
  s.addText("Big data by volume and velocity: about 36 events/s nonstop, 85.9 M events in 4 weeks. Hence Spark on Delta",
    { x: 0.6, y: 6.05, w: 12.1, h: 0.4, fontFace: MONO, fontSize: 11, color: C.text2, margin: 0, isTextBox: true });
}

// 6. EDA shape -----------------------------------------------------------------------------------------
{
  const s = content("Data and EDA", "05 / EDA: SHAPE AND DISTRIBUTIONS",
    "A feed that never stops, dominated by bots, with a heavy tail of edit sizes");
  const st = [["64.4 M", "events, Nov 8 to 29 (DuckDB)"], ["853", "wikis; 26.8 M pages; 621,406 users"],
    ["0", "empty hours; 30.76 to 41.95 events/s by hour"], ["43.3%", "of events are bots; 50.4% are edits"]];
  st.forEach(([b, l], i) => {
    const x = 0.6 + i * 3.06;
    card(s, x, 1.85, 2.9, 1.3, "eda stat " + (i + 1));
    s.addText(b, { x: x + 0.2, y: 1.9, w: 2.6, h: 0.6, fontSize: 26, bold: true, color: C.accent1, margin: 0, isTextBox: true, valign: "bottom" });
    s.addText(l, { x: x + 0.2, y: 2.55, w: 2.6, h: 0.5, fontSize: 12, color: C.text2, margin: 0, isTextBox: true, valign: "top" });
  });
  s.addImage({ path: "EDA02_events_per_sec_by_hour.png", x: 0.6, y: 3.35, w: 5.95, h: 2.975, altText: "Events per second by hour of day" });
  s.addImage({ path: "EDA08_byte_delta_hist.png", x: 6.75, y: 3.35, w: 5.95, h: 2.975, altText: "Histogram of edit size, log scale" });
  s.addText("Largest edits remove about 2.09 MB: archiving bots and self-cleanups, not vandals. 1,097,775 edits change 0 bytes. Source: eda/output/eda_summary.md",
    { x: 0.6, y: 6.45, w: 12.1, h: 0.4, fontSize: 11, color: C.text2, margin: 0, isTextBox: true });
}

// 7. What EDA changed ----------------------------------------------------------------------------------
{
  const s = content("Data and EDA", "06 / WHAT EDA CHANGED",
    "Six things the data showed, and the design choice each one forced");
  const f = [
    ["page_id is null on 100% of recentchange rows", "Pages keyed on (wiki, title)"],
    ["0 IP edits; temporary accounts are 4.2% of human edits", "\"Anonymous\" means temporary account"],
    ["Only 24.4% of regex reverts name the revision; regex reads only English", "Revert tags from page_change"],
    ["13.0% of reverts are self-reverts", "Score excludes self-reverts"],
    ["Commons 35.5% + Wikidata 15.3% of events; bots 43.3%", "Board covers Wikipedias, ignores bots"],
    ["Biggest deletions are bot archiving (about 2 MB)", "Bytes removed enter the score as log10"],
  ];
  f.forEach(([saw, did], i) => {
    const x = 0.6 + (i % 2) * 6.15, y = 1.95 + Math.floor(i / 2) * 1.55;
    card(s, x, y, 5.95, 1.4, "eda finding " + (i + 1));
    s.addText(saw, { x: x + 0.25, y: y + 0.12, w: 5.45, h: 0.6, fontSize: 13, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
    s.addText("-> " + did, { x: x + 0.25, y: y + 0.8, w: 5.45, h: 0.45, fontSize: 15, bold: true, color: C.accent1, margin: 0, isTextBox: true });
  });
}

// 8. Architecture -------------------------------------------------------------------------------------
{
  pres.addSection({ title: "System" });
  const s = content("System", "07 / ARCHITECTURE",
    "One scheduled Databricks job carries every edit from the feed to the board");
  const steps = [
    ["EventStreams", "2 SSE feeds", "src"],
    ["01 collect", "resume from saved position", "db"],
    ["02 bronze", "Auto Loader, raw JSON", "db"],
    ["03 silver", "MERGE dedupe, tags joined", "db"],
    ["04 gold", "1 h scores, 5 min stream, truth", "db"],
    ["05 export", "top 100 per hour", "db"],
    ["06 load", "Atlas + Search index", "atlas"],
    ["Board", "Vercel, read-only API", "web"],
  ];
  const w = 1.42, gap = 0.12, y = 2.75;
  steps.forEach(([t, sub, kind], i) => {
    const x = 0.6 + i * (w + gap);
    const dark = kind === "db";
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 1.25, rectRadius: 0.08,
      fill: { color: dark ? C.text1 : C.background1 }, line: { color: dark ? HEX.dk1 : HEX.accent1, width: 1.25 },
      objectName: "step " + t });
    s.addText(t, { x: x + 0.1, y: y + 0.12, w: w - 0.2, h: 0.38, fontSize: 13, bold: true,
      color: dark ? C.background1 : C.text1, margin: 0, isTextBox: true });
    s.addText(sub, { x: x + 0.1, y: y + 0.5, w: w - 0.2, h: 0.68, fontSize: 10.5,
      color: dark ? HEX.accent6 : C.text2, margin: 0, isTextBox: true, valign: "top" });
    if (i < steps.length - 1) {
      s.addShape(pres.shapes.LINE, { x: x + w, y: y + 0.62, w: gap, h: 0, line: { color: HEX.accent1, width: 1.5,
        endArrowType: "triangle" }, objectName: "arrow " + i });
    }
  });
  // platform brackets
  const br = [["Databricks Free Edition: one job, 6 tasks, serverless, every 12 h", 1, 6], ["Atlas M0", 6, 7],
    ["Vercel", 7, 8]];
  br.forEach(([lab, a, b]) => {
    const x0 = 0.6 + a * (w + gap), x1 = 0.6 + b * (w + gap) - gap;
    s.addShape(pres.shapes.LINE, { x: x0, y: 2.45, w: x1 - x0, h: 0, line: { color: HEX.dk2, width: 1 },
      objectName: "bracket " + lab });
    s.addText(lab, { x: x0, y: 2.05, w: x1 - x0, h: 0.35, fontFace: MONO, fontSize: 11, bold: true, color: C.text2,
      margin: 0, isTextBox: true, fit: "shrink" });
  });
  const lower = [
    ["Claude Code + MongoDB MCP", "Reads Atlas as a read-only user, labels sampled edits blind, scored against truth in Delta."],
    ["Ask it twice", "Edits per wiki-hour from Spark SQL, MQL on Atlas and DuckDB on the raw files must agree."],
    ["GitHub", "All code, SQL, notebooks, job definition, the labeling skill and agent instructions."],
  ];
  lower.forEach(([t, d], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 4.55, 3.85, 1.85, "lower card " + (i + 1));
    s.addText(t, { x: x + 0.25, y: 4.7, w: 3.4, h: 0.4, fontSize: 15, bold: true, color: C.accent1, margin: 0,
      isTextBox: true });
    s.addText(d, { x: x + 0.25, y: 5.15, w: 3.4, h: 1.15, fontSize: 13, color: C.text1, margin: 0, isTextBox: true,
      valign: "top" });
  });
}

// 6. Data model -------------------------------------------------------------------------------------
{
  const s = content("System", "08 / DATA MODEL",
    "Four layers, each with one job and one check that passed");
  const hd = (t) => ({ text: t, options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk1 }, fontSize: 12 } });
  const c = (t, o = {}) => ({ text: t, options: Object.assign({ fontSize: 12, color: HEX.dk1 }, o) });
  const rows = [
    [hd("Layer"), hd("Tables"), hd("Job"), hd("Check")],
    [c("Bronze", { bold: true }), c("bronze_events, bronze_page_change"), c("Raw JSON as delivered; Auto Loader picks up only new files"),
      c("Row counts equal the collector's totals (64,386,426 and 12,383,160 at the first build)")],
    [c("Silver", { bold: true }), c("silver_edits, silver_page_change, silver_revert_links"),
      c("Typed, deduped by insert-only MERGE; revert tags joined on (wiki, rev_id); every revert linked to the edits it undid"),
      c("Distinct ids = rows; 1 duplicate delivery removed")],
    [c("Gold", { bold: true }), c("gold_page_window, gold_page_window_5m, gold_wiki_hour, edit_truth"),
      c("1 h page scores with a 7-day baseline; 5 min Structured Streaming windows with a watermark; ground truth"),
      c("Spark = MQL = DuckDB on edits per wiki-hour")],
    [c("Hot", { bold: true }), c("Atlas flagged_pages (+ Search), meta"),
      c("Top 100 flagged Wikipedia page-hours per hour, edits embedded, 8-day TTL"),
      c("Board reads it read-only; truth is never loaded")],
  ];
  s.addTable(rows, { x: 0.6, y: 2.0, w: 12.1, colW: [1.2, 3.1, 4.3, 3.5], border: { type: "solid", color: "DDE2E8", pt: 0.75 },
    fill: { color: HEX.lt1 }, valign: "middle", margin: [0.08, 0.1, 0.08, 0.1], rowH: [0.45, 0.95, 1.05, 1.05, 0.85] });
  s.addText("Attack score = 3 x reverts (self-reverts excluded) + temporary-account edits + 2 x extra reverting users + 2 x log10(1 + bytes removed) + min(burst ratio, 10)",
    { x: 0.6, y: 6.35, w: 12.1, h: 0.55, fontFace: MONO, fontSize: 10.5, color: C.text2, margin: 0, isTextBox: true });
}


// 10. Queries and performance -------------------------------------------------------------------------
{
  const s = content("System", "09 / QUERIES AND PERFORMANCE",
    "Spark SQL and MQL queries, built to touch only the data each run needs");
  card(s, 0.6, 1.95, 6.0, 4.8, "queries card");
  s.addText("What the queries do (queries/)", { x: 0.85, y: 2.1, w: 5.5, h: 0.4, fontSize: 16, bold: true, color: C.text1, margin: 0, isTextBox: true });
  const q = [
    ["Join two feeds", "recentchange x page_change on (wiki, rev_id) for revert tags"],
    ["Range links", "each revert linked to every revision in its undone range"],
    ["Window functions", "top pages per hour, trailing 168 h baselines, edit wars"],
    ["Backtest", "board top 20 vs 20 random pages per hour, 683 hours"],
    ["MQL + Atlas Search", "aggregation pipelines and $search on titles and comments"],
    ["Ask it twice", "same metric in Spark SQL, MQL and DuckDB"],
  ];
  q.forEach(([h, d], i) => {
    const y = 2.6 + i * 0.66;
    s.addText([B(h + ": "), T(d)], { x: 0.85, y, w: 5.5, h: 0.6, fontSize: 13, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
  });
  const p = [
    ["Partitioned by date", "MERGE dedupe and the gold rebuild (replaceWhere, last 3 days) touch only recent partitions"],
    ["Equi-join, not range join", "revert links join on (wiki, title) then filter the revision range"],
    ["Incremental reads", "Auto Loader checkpoints + availableNow: each run reads only new files"],
    ["17 min 27 s", "first full run of all 6 tasks on serverless"],
  ];
  p.forEach(([h, d], i) => {
    const y = 1.95 + i * 1.22;
    card(s, 6.9, y, 5.8, 1.1, "perf card " + (i + 1));
    s.addText(h, { x: 7.15, y: y + 0.1, w: 5.3, h: 0.38, fontSize: 15, bold: true, color: C.accent1, margin: 0, isTextBox: true });
    s.addText(d, { x: 7.15, y: y + 0.5, w: 5.3, h: 0.55, fontSize: 12, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
  });
}

// 11. Runs in the cloud + ask it twice -----------------------------------------------------------------
{
  const s = content("System", "10 / IT RUNS, AND IT IS RIGHT",
    "It runs in the cloud every 12 hours, and three engines agree to the edit");
  card(s, 0.6, 2.0, 5.9, 3.95, "job card");
  s.addText("Scheduled Databricks job", { x: 0.9, y: 2.15, w: 5.4, h: 0.4, fontSize: 16, bold: true, color: C.text1,
    margin: 0, isTextBox: true });
  para(s, [
    B("First run: "), T("6 of 6 tasks succeeded in 17 min 27 s.", { breakLine: true }),
    B("Cloud collector: "), T("resumed from the saved position with continuity checked on every stream topic (801,657 + 193,139 events caught up).", { breakLine: true }),
    B("Since then: "), T("every 12 hours, no laptop. Latest load Dec 6, 12:27 UTC: 19,696 flagged page-hours in Atlas.", { breakLine: true }),
    B("Why 12 h: "), T("Free Edition's daily compute quota. The same code runs every few minutes on a paid tier."),
  ], 0.9, 2.65, 5.35, 3.85, 14);
  s.addText("Ask it twice: enwiki edits on Nov 25, per UTC hour", { x: 6.9, y: 2.0, w: 5.8, h: 0.4, fontSize: 16,
    bold: true, color: C.text1, margin: 0, isTextBox: true });
  const eng = [["Spark SQL", "gold_wiki_hour in Delta"], ["MQL", "edits_day in Atlas"], ["DuckDB", "raw files on disk"]];
  eng.forEach(([e, d], i) => {
    const y = 2.55 + i * 1.1;
    card(s, 6.9, y, 5.8, 0.95, "engine " + e);
    s.addText(e, { x: 7.15, y: y + 0.1, w: 2.2, h: 0.4, fontSize: 15, bold: true, color: C.text1, margin: 0,
      isTextBox: true });
    s.addText(d, { x: 7.15, y: y + 0.5, w: 2.6, h: 0.35, fontSize: 12, color: C.text2, margin: 0, isTextBox: true });
    s.addText("254,579", { x: 9.9, y: y + 0.12, w: 2.6, h: 0.7, fontSize: 30, bold: true, color: C.accent1, margin: 0,
      isTextBox: true, align: "right" });
  });
  s.addText("24 hours compared, 0 hours disagree", { x: 6.9, y: 5.9, w: 5.8, h: 0.45, fontSize: 16, bold: true,
    color: C.accent4, margin: 0, isTextBox: true });
}

// 8. Tags vs regex -------------------------------------------------------------------------------------
{
  pres.addSection({ title: "Findings" });
  const s = content("Findings", "11 / WHY REVERT TAGS",
    "An English comment regex misses 68.9% of reverts and nearly all outside English");
  const wikis = ["enwiki", "jawiki", "eswiki", "zhwiki", "dewiki", "itwiki", "trwiki", "frwiki", "plwiki", "ruwiki", "arwiki", "fawiki", "cywiki"];
  const vals = [65.2, 59.0, 41.8, 16.7, 4.0, 2.3, 1.5, 1.4, 0.6, 0.4, 0.3, 0.3, 0.0];
  s.addChart(pres.charts.BAR, [{ name: "regex recall %", labels: wikis, values: vals }], chartBase({
    x: 0.6, y: 1.95, w: 7.2, h: 4.95, barDir: "bar", catAxisOrientation: "maxMin", chartColors: [HEX.accent1],
    valAxisMaxVal: 80, valAxisMinVal: 0, valAxisHidden: true, valGridLine: { style: "none" }, barGapWidthPct: 45,
    showTitle: true, title: "Share of tagged reverts the regex also finds (%), 04_regex_vs_tags.sql",
    dataLabelFormatCode: "0.0",
  }));
  const st = [
    ["92.0%", "precise when the regex fires (83,758 of 91,000)"],
    ["3.3%", "of 136,181 manual reverts caught: they carry no standard comment"],
    ["58.7%", "of manual-revert links are self-reverts, so the score excludes self-reverts"],
  ];
  st.forEach(([b, l], i) => {
    const y = 1.95 + i * 1.65;
    card(s, 8.2, y, 4.5, 1.5, "regex stat " + (i + 1));
    stat(s, 8.45, y + 0.05, 4.0, b, l, { size: 30, lh: 0.6 });
  });
}

// 9. Who gets reverted ---------------------------------------------------------------------------------
{
  const s = content("Findings", "12 / WHO GETS REVERTED, AND HOW FAST",
    "Temporary-account edits are reverted 28.5x as often as those of editors with 1,000+ edits");
  s.addChart(pres.charts.BAR, [{ name: "reverted %", labels: ["Temporary account", "Registered, < 10 edits",
    "Registered, 10-99", "Registered, 100-999", "Registered, 1,000+"], values: [21.647, 16.446, 6.844, 2.537, 0.76] }],
  chartBase({
    x: 0.6, y: 1.95, w: 7.2, h: 4.7, barDir: "bar", catAxisOrientation: "maxMin", chartColors: [HEX.accent1],
    valAxisHidden: true, valGridLine: { style: "none" }, valAxisMaxVal: 26, valAxisMinVal: 0, barGapWidthPct: 40,
    showTitle: true, title: "Human edits reverted by someone else (%), 05_editor_risk.sql", dataLabelFormatCode: "0.0#",
  }));
  s.addText("385,361 temporary-account edits; 3,172,143 from editors with 1,000+ edits", { x: 0.6, y: 6.65, w: 7.2,
    h: 0.3, fontSize: 11, color: C.text2, margin: 0, isTextBox: true });
  const st = [
    ["68 min", "median time a reverted edit stays live (4,101 s, 284,925 edits)"],
    ["51.2%", "stay live more than an hour; 16.9% are gone within a minute"],
    ["19 min vs 3 h 41 min", "median for temporary-account vs registered editors' edits"],
  ];
  st.forEach(([b, l], i) => {
    const y = 1.95 + i * 1.65;
    card(s, 8.2, y, 4.5, 1.5, "ttr stat " + (i + 1));
    stat(s, 8.45, y + 0.05, 4.0, b, l, { size: i === 2 ? 24 : 30, lh: 0.6 });
  });
}

// 11. Board value ----------------------------------------------------------------------------------------
{
  const s = content("Findings", "13 / DOES THE BOARD HELP?",
    "Backtested over 683 hours, the board's top 20 hold a still-live bad edit 13.1x as often");
  s.addChart(pres.charts.BAR, [{ name: "share", labels: ["Board top 20", "20 random pages"], values: [11.8, 0.9] }],
    chartBase({
      x: 0.6, y: 1.95, w: 5.2, h: 4.6, barDir: "col", chartColors: [HEX.accent1, HEX.accent3], valAxisHidden: true,
      valGridLine: { style: "none" }, valAxisMaxVal: 14, valAxisMinVal: 0, barGapWidthPct: 60, catAxisLabelFontSize: 13,
      showTitle: true, title: "Pages holding a still-live bad edit (%)", dataLabelFormatCode: "0.0",
    }));
  const hd = (t) => ({ text: t, options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk1 }, fontSize: 13 } });
  const c = (t, o = {}) => ({ text: t, options: Object.assign({ fontSize: 13, color: HEX.dk1 }, o) });
  s.addTable([
    [hd(""), hd("Board top 20"), hd("Random 20")],
    [c("Live bad edits shown"), c("3,562", { bold: true, color: HEX.accent1 }), c("153")],
    [c("Median lead before revert"), c("1 h 45 min", { bold: true, color: HEX.accent1 }), c("9 h 21 min")],
    [c("Recall of all live bad edits"), c("2.5%", { bold: true, color: HEX.accent1 }), c("0.11%")],
  ], { x: 6.3, y: 2.0, w: 6.4, colW: [2.8, 1.8, 1.8], border: { type: "solid", color: "DDE2E8", pt: 0.75 },
    fill: { color: HEX.lt1 }, rowH: 0.55, valign: "middle", margin: [0.06, 0.12, 0.06, 0.12] });
  para(s, [
    B("Bad edit: "), T("an edit someone else reverted after the hour ended, so a patroller looking at the board could have caught it sooner.", { breakLine: true }),
    B("Honest limit: "), T("20 pages an hour covers 2.5% of all such edits. The board is a place to start, not a net."),
  ], 6.3, 4.55, 6.4, 2.1, 14);
}

// 12. AI step -----------------------------------------------------------------------------------------
{
  pres.addSection({ title: "AI step and close" });
  const s = content("AI step and close", "14 / AI STEP: CLAUDE VS REAL REVERTS",
    "Reading only the diff, Claude called 12 edits vandalism, and all 12 were really reverted");
  para(s, [
    B("How: "), T("Claude Code reads Atlas through the MongoDB MCP server as a read-only user, samples 100 non-bot edits from flagged pages (27 wikis), and reads each edit's own diff.", { breakLine: true }),
    B("Blind: "), T("no page history, no later revisions; truth lives only in Delta. 0 leaks.", { breakLine: true }),
    B("Scored: "), T("81 edits had truth in the export; 24 of them (29.6%) were really reverted."),
  ], 0.6, 2.0, 4.6, 3.6, 14);
  const hd = (t) => ({ text: t, options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk1 }, fontSize: 12 } });
  const c = (t, o = {}) => ({ text: t, options: Object.assign({ fontSize: 12, color: HEX.dk1 }, o) });
  const hi = { bold: true, color: HEX.accent1 };
  s.addTable([
    [hd("Predictor (n = 81 unless noted)"), hd("Precision"), hd("Recall"), hd("F1")],
    [c("Claude, unclear counted as good faith", { bold: true }), c("1.000", hi), c("0.500", hi), c("0.667", hi)],
    [c("Claude, unclear set aside (n = 67)"), c("1.000"), c("0.706"), c("0.828")],
    [c("Rule: temporary account"), c("0.357"), c("0.833"), c("0.500")],
    [c("Rule: temporary or < 10 edits"), c("0.390"), c("0.958"), c("0.554")],
    [c("Rule: removed >= 200 bytes"), c("0.333"), c("0.208"), c("0.256")],
  ], { x: 5.6, y: 2.0, w: 7.1, colW: [3.8, 1.1, 1.1, 1.1], border: { type: "solid", color: "DDE2E8", pt: 0.75 },
    fill: { color: HEX.lt1 }, rowH: 0.5, valign: "middle", margin: [0.06, 0.1, 0.06, 0.1] });
  card(s, 0.6, 5.0, 4.6, 1.75, "auc card");
  stat(s, 0.85, 5.05, 4.1, "0.920", "ROC AUC of Claude's vandalism probability vs real reverts", { size: 32, lh: 0.6 });
  s.addText("Caveat: a revert stands in for vandalism. Some reverts are good-faith policy fixes, and n = 81 is small. Source: ai/output/score_labels_2026-12-06.md",
    { x: 5.6, y: 5.3, w: 7.1, h: 0.8, fontSize: 12, color: C.text2, margin: 0, isTextBox: true });
}

// 13. Conclusions -----------------------------------------------------------------------------------------
{
  const s = content("AI step and close", "15 / CONCLUSIONS",
    "A cloud pipeline that points patrollers at live vandalism before it is reverted");
  const cols = [
    ["What works", [
      "Board's top 20: 13.1x random at finding still-live bad edits, 1 h 45 min before the revert",
      "Revert tags instead of a regex: the regex alone sees 31.1% of reverts",
      "Claude as a second check: 12 of 12 vandalism calls confirmed",
      "Three engines agree on every hour checked"]],
    ["Limits", [
      "Recall 2.5% at 20 pages an hour",
      "Tags only from Nov 22; earlier weeks use the regex",
      "A revert is a proxy for vandalism",
      "12 h schedule set by the Free Edition quota"]],
    ["Next", [
      "Run the same job every few minutes on a paid tier",
      "Show Claude's label next to each edit on the board",
      "Longer baselines from the Wikimedia dumps",
      "Larger labeled sample for the AI step"]],
  ];
  cols.forEach(([h, items], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 2.0, 3.85, 3.85, "conclusion " + h);
    s.addText(h, { x: x + 0.25, y: 2.15, w: 3.4, h: 0.45, fontSize: 18, bold: true,
      color: i === 0 ? C.accent4 : i === 1 ? C.accent1 : C.text1, margin: 0, isTextBox: true });
    s.addText(items.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < items.length - 1 } })),
      { x: x + 0.25, y: 2.7, w: 3.4, h: 3.05, fontSize: 14, color: C.text1, margin: 0, isTextBox: true, valign: "top",
        paraSpaceAfter: 9 });
  });
  s.addText("Live board: wikiwatch-dashboard.vercel.app  |  Code, SQL, skills: github.com/mwaseemUC/wikiwatch",
    { x: 0.6, y: 6.15, w: 12.1, h: 0.35, fontFace: MONO, fontSize: 12, color: C.text2, margin: 0, isTextBox: true });
}

// 17. Live demo -----------------------------------------------------------------------------------------
{
  const s = content("AI step and close", "16 / LIVE DEMO",
    "The whole project in one walkthrough, from the stream to Claude");
  const steps = [
    ["1", "Pipeline", "Databricks job wikiwatch-pipeline", "Runs every 12 h on its own: collect, bronze, silver, gold, export, load_atlas"],
    ["2", "Board and search", "Vercel board reading MongoDB Atlas", "Top pages with score and reasons, the edits behind each one, and Atlas Search over titles and comments"],
    ["3", "AI step", "Claude Code + MongoDB MCP server", "Read-only user: Claude queries the flagged pages and explains why they were flagged"],
  ];
  steps.forEach(([num, h, tool, body], i) => {
    const x = 0.6 + i * 4.15;
    card(s, x, 2.1, 3.75, 3.0, "demo step " + num);
    s.addShape(pres.shapes.OVAL, { x: x + 0.25, y: 2.35, w: 0.6, h: 0.6, fill: { color: C.accent1 }, line: { color: HEX.accent1 },
      objectName: "step number " + num });
    s.addText(num, { x: x + 0.25, y: 2.35, w: 0.6, h: 0.6, fontSize: 20, bold: true, color: C.background1, align: "center",
      valign: "middle", margin: 0, isTextBox: true });
    s.addText(h, { x: x + 1.0, y: 2.35, w: 2.55, h: 0.6, fontSize: 20, bold: true, color: C.text1, valign: "middle",
      margin: 0, isTextBox: true });
    s.addText(tool, { x: x + 0.25, y: 3.15, w: 3.25, h: 0.6, fontFace: MONO, fontSize: 12, bold: true, color: C.accent4,
      margin: 0, isTextBox: true, valign: "top" });
    s.addText(body, { x: x + 0.25, y: 3.85, w: 3.25, h: 1.7, fontSize: 14, color: C.text1, margin: 0, isTextBox: true,
      valign: "top" });
    if (i < steps.length - 1) s.addText("→", { x: x + 3.75, y: 3.55, w: 0.4, h: 0.6, fontSize: 24, bold: true,
      color: C.accent1, align: "center", valign: "middle", margin: 0, isTextBox: true });
  });
  s.addText("Live board: wikiwatch-dashboard.vercel.app  |  Code, SQL, skills: github.com/mwaseemUC/wikiwatch",
    { x: 0.6, y: 6.15, w: 12.1, h: 0.35, fontFace: MONO, fontSize: 12, color: C.text2, margin: 0, isTextBox: true });
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT, "slides", n);
})();
