#!/usr/bin/env python3
"""WikiWatch EDA: builds staging\\events.parquet, charts and eda_summary.md from the collected raw files.

All SQL lives in eda/queries.sql (read and executed by name). Every number in eda_summary.md is printed
from a query result, with the SQL next to it. Nothing is estimated.

  py eda\\run_eda.py             rebuilds staging only if raw\\ has files newer than events.parquet
  py eda\\run_eda.py --restage   force rebuild of staging
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "output"
QUERIES = HERE / "queries.sql"
DATA_DIR = Path(os.environ.get("WIKIWATCH_DIR", r"C:\wikiwatch-data"))
RAW_DIR = DATA_DIR / "raw"
STAGING = DATA_DIR / "staging"
EVENTS_PQ = STAGING / "events.parquet"
RAW_PQ = STAGING / "events_raw_tmp.parquet"
STATS_JSON = STAGING / "dup_stats.json"

plt.rcParams.update({"figure.dpi": 130, "axes.grid": True, "grid.alpha": 0.3, "axes.spines.top": False,
                     "axes.spines.right": False, "font.size": 10})
BLUE, ORANGE, GREY, RED = "#2b6cb0", "#dd6b20", "#718096", "#c53030"


# ------------------------------------------------------------ queries.sql loader
def load_queries(path):
    queries, cur = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"--\s*name:\s*(\S+)", line)
        if m:
            cur = {"name": m.group(1), "title": m.group(1), "note": "", "sql": []}
            queries[cur["name"]] = cur
            continue
        if cur is None:
            continue
        m = re.match(r"--\s*title:\s*(.*)", line)
        if m and not cur["sql"]:
            cur["title"] = m.group(1).strip()
            continue
        m = re.match(r"--\s*note:\s*(.*)", line)
        if m and not cur["sql"]:
            cur["note"] = m.group(1).strip()
            continue
        if line.startswith("--") and not cur["sql"] and cur["note"]:
            cur["note"] += " " + line[2:].strip()  # note continuation
            continue
        if line.strip() or cur["sql"]:
            cur["sql"].append(line)
    for q in queries.values():
        q["sql"] = "\n".join(q["sql"]).strip()
    return queries


# ------------------------------------------------------------ markdown helpers
def fmt(v):
    if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NaT:
        return "NULL"
    if isinstance(v, (bool, np.bool_)):
        return str(bool(v))
    if isinstance(v, (int, np.integer)):
        return f"{int(v):,}"
    if isinstance(v, (float, np.floating)):
        v = float(v)
        return f"{v:,.1f}" if abs(v) >= 100 else f"{v:.4f}".rstrip("0").rstrip(".")
    s = str(v).replace("|", "\\|").replace("\n", " ").replace("\r", " ")
    return s if len(s) <= 120 else s[:117] + "..."


def md_table(df):
    if df.empty:
        return "_(no rows)_"
    head = "| " + " | ".join(str(c) for c in df.columns) + " |"
    sep = "|" + "|".join("---" for _ in df.columns) + "|"
    rows = ["| " + " | ".join(fmt(v) for v in r) + " |" for r in df.itertuples(index=False, name=None)]
    return "\n".join([head, sep] + rows)


class Report:
    def __init__(self):
        self.parts = []

    def add(self, q, df, hidden=False, sql=None):
        q = dict(q, sql=sql or q["sql"])
        body = f"### {q['title']}\n\n"
        if q["note"] and q["note"] != "hidden":
            body += f"_{q['note']}_\n\n"
        body += (f"_({len(df):,} rows; chart data only, see chart)_\n\n" if hidden else md_table(df) + "\n\n")
        body += f"Query `{q['name']}`:\n\n```sql\n{q['sql']}\n```\n"
        self.parts.append(body)


# ------------------------------------------------------------ main
def main():
    global OUT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--restage", action="store_true", help="force rebuild of staging\\events.parquet")
    ap.add_argument("--out", type=Path, default=OUT, help="output folder for charts and eda_summary.md")
    args = ap.parse_args()
    OUT = args.out

    OUT.mkdir(parents=True, exist_ok=True)
    STAGING.mkdir(parents=True, exist_ok=True)
    Q = load_queries(QUERIES)

    raw_files = list(RAW_DIR.rglob("*.jsonl.gz"))
    if not raw_files:
        sys.exit(f"No raw files under {RAW_DIR}. Run collector.py first.")

    con = duckdb.connect()
    con.execute(f"SET temp_directory='{(STAGING / 'duck_tmp').as_posix()}'")
    con.execute("SET TimeZone='UTC'")
    con.execute("SET preserve_insertion_order=false")  # lets the 30M-row dedupe stream/spill instead of holding order

    subs = {
        "${raw_glob}": (RAW_DIR.as_posix() + "/**/*.jsonl.gz"),
        "${raw_parquet}": RAW_PQ.as_posix(),
        "${events_parquet}": EVENTS_PQ.as_posix(),
    }

    def sql_of(name):
        s = Q[name]["sql"]
        for k, v in subs.items():
            s = s.replace(k, v)
        return s

    # ---- 1. staging: rebuild when raw has newer files OR the staging SQL changed since the last build
    newest_raw = max(f.stat().st_mtime for f in raw_files)
    stage_hash = hashlib.sha256((Q["stage_raw"]["sql"] + Q["stage_dedup"]["sql"]).encode("utf-8")).hexdigest()
    hash_file = STAGING / "stage_sql.sha256"
    old_hash = hash_file.read_text(encoding="utf-8").strip() if hash_file.exists() else None
    stale = (not EVENTS_PQ.exists()) or EVENTS_PQ.stat().st_mtime < newest_raw or old_hash != stage_hash
    if stale and EVENTS_PQ.exists() and old_hash != stage_hash:
        print("Staging SQL changed since the last build, rebuilding staging.")
    if args.restage or stale:
        t = time.time()
        print(f"Staging from {len(raw_files):,} raw files (this is the slow step)...")
        EVENTS_PQ.unlink(missing_ok=True)
        con.execute(sql_of("stage_raw"))
        print(f"  step 1 done in {time.time() - t:.0f}s")
        con.execute(sql_of("stage_dedup"))
        dup = con.execute(sql_of("dup_stats")).df()
        STATS_JSON.write_text(dup.to_json(orient="records"), encoding="utf-8")
        RAW_PQ.unlink(missing_ok=True)
        hash_file.write_text(stage_hash, encoding="utf-8")
        print(f"  staging done in {time.time() - t:.0f}s")
    else:
        print("Staging is up to date (use --restage to force).")
        dup = pd.DataFrame(json.loads(STATS_JSON.read_text(encoding="utf-8"))) if STATS_JSON.exists() else pd.DataFrame()

    con.execute(f"CREATE VIEW events AS SELECT * FROM read_parquet('{EVENTS_PQ.as_posix()}')")

    rep = Report()
    res = {}

    def run(name, hidden=False):
        t = time.time()
        df = con.execute(Q[name]["sql"]).df()
        res[name] = df
        rep.add(Q[name], df, hidden)
        print(f"  {name}: {len(df)} rows ({time.time() - t:.1f}s)")
        return df

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(OUT / name)
        plt.close(fig)

    print("Running queries...")
    rep.add(Q["dup_stats"], dup, sql=sql_of("dup_stats"))  # computed during staging
    res["dup_stats"] = dup
    for name in ["shape", "by_hour_of_day", "empty_hours", "nulls_per_column", "event_types", "top_wikis",
                 "bot_human_overall", "bot_human_top_wikis", "namespaces", "anon_breakdown", "byte_hist",
                 "byte_zero", "top_deletions", "top_additions", "revert_overall", "revert_by_wiki",
                 "revert_link_sources", "self_revert_stats", "ttr_summary", "revert_anon_vs_registered", "page_window_stats", "page_windows_top",
                 "daily_volume"]:
        run(name)
    ttr = run("ttr_values", hidden=True)

    # ---- charts
    print("Charts...")
    d = res["daily_volume"]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(d["day"].astype(str), d["events"], color=BLUE, label="all wikis")
    ax.bar(d["day"].astype(str), d["enwiki_events"], color=ORANGE, label="enwiki")
    ax.set_title("Daily event volume (UTC days; first and last day are partial)")
    ax.set_xlabel("Day (UTC)")
    ax.set_ylabel("Events")
    ax.legend()
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    save(fig, "01_daily_volume.png")

    h = res["by_hour_of_day"]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(h["hour_utc"], h["events_per_sec"], color=BLUE)
    ax.set_title("Average events per second by hour of day (UTC, full hours only)")
    ax.set_xlabel("Hour of day (UTC)")
    ax.set_ylabel("Events per second")
    ax.set_xticks(range(0, 24))
    save(fig, "02_events_per_sec_by_hour.png")

    t = res["event_types"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.barh(t["type"].astype(str)[::-1], t["events"][::-1], color=BLUE)
    ax.set_xscale("log")
    ax.set_title("Events by type (log scale)")
    ax.set_xlabel("Events (log)")
    ax.set_ylabel("Event type")
    save(fig, "03_event_types.png")

    w = res["top_wikis"]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(w["wiki"].astype(str)[::-1], w["events"][::-1], color=BLUE)
    ax.set_title("Top 15 wikis by events")
    ax.set_xlabel("Events")
    ax.set_ylabel("Wiki")
    save(fig, "04_top_wikis.png")

    b = res["bot_human_top_wikis"].sort_values("events")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(b["wiki"], b["human_events"], color=BLUE, label="human")
    ax.barh(b["wiki"], b["bot_events"], left=b["human_events"], color=ORANGE, label="bot")
    ax.set_title("Bot vs human events, top 15 wikis")
    ax.set_xlabel("Events")
    ax.set_ylabel("Wiki")
    ax.legend()
    save(fig, "05_bot_vs_human.png")

    n = res["namespaces"]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(n["namespace"].astype(str), n["events"], color=BLUE)
    ax.set_yscale("log")
    ax.set_title("Events by namespace (top 15, log scale)")
    ax.set_xlabel("Namespace id")
    ax.set_ylabel("Events (log)")
    save(fig, "06_namespaces.png")

    a = res["anon_breakdown"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(a["user_kind"], a["human_edits"], color=[BLUE, ORANGE, GREY, RED][: len(a)])
    ax.set_title("Human edits: anonymous vs registered")
    ax.set_xlabel("User kind")
    ax.set_ylabel("Human edits")
    plt.setp(ax.get_xticklabels(), rotation=15, ha="right")
    save(fig, "07_anon_vs_registered.png")

    bh = res["byte_hist"]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for direction, color in (("added", BLUE), ("removed", ORANGE)):
        s = bh[bh["direction"] == direction]
        ax.plot(s["log10_abs_bucket"], s["edits"], marker="o", ms=3, color=color, label=direction)
    ax.set_yscale("log")
    ax.set_title("Edit size distribution (log-log; each x step is 1/5 of a decade)")
    ax.set_xlabel("log10(|byte_delta|) bucket (2 = 100 bytes, 4 = 10,000 bytes)")
    ax.set_ylabel("Edits (log)")
    ax.legend()
    save(fig, "08_byte_delta_hist.png")

    r = res["revert_by_wiki"].sort_values("revert_edit_pct")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(r["wiki"], r["revert_edit_pct"], color=BLUE)
    ax.set_title("Share of human edits that are reverts, top 15 wikis")
    ax.set_xlabel("Revert edits (% of human edits)")
    ax.set_ylabel("Wiki")
    save(fig, "09_revert_rate_by_wiki.png")

    if len(ttr):
        v = ttr["ttr_s"].clip(lower=1).to_numpy()
        fig, ax = plt.subplots(figsize=(9, 4.5))
        ax.hist(v, bins=np.logspace(0, np.log10(max(v.max(), 10)), 60), color=BLUE)
        ax.set_xscale("log")
        ts = res["ttr_summary"]
        s = ts[ts["scope"] == "excluding self-reverts"].iloc[0]
        for key, color in (("median_s", RED), ("p90_s", ORANGE)):
            if pd.notna(s[key]):
                ax.axvline(max(s[key], 1), color=color, ls="--", label=f"{key[:-2]} = {s[key]:,.0f} s")
        ax.set_title("Time to revert, all wikis (self-reverts excluded; values < 1 s shown at 1 s)")
        ax.set_xlabel("Seconds between the edit and its revert (log)")
        ax.set_ylabel("Reverts")
        ax.legend()
        save(fig, "10_time_to_revert.png")

    ra = res["revert_anon_vs_registered"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = np.arange(len(ra))
    ax.bar(x - 0.2, ra["revert_edit_pct"], 0.4, color=BLUE, label="edit is a revert")
    ax.bar(x + 0.2, ra["reverted_pct"], 0.4, color=ORANGE, label="edit was undone by someone else (lower bound)")
    ax.set_xticks(x)
    ax.set_xticklabels(ra["user_kind"])
    ax.set_title("Revert rates: anonymous vs registered human edits")
    ax.set_xlabel("User kind")
    ax.set_ylabel("% of human edits")
    ax.legend()
    save(fig, "11_revert_anon_vs_registered.png")

    p = res["page_windows_top"].head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 6))
    labels = [f"{str(t)[:38]} ({str(ws)[5:13]}h)" for t, ws in zip(p["title"], p["window_start"])]
    ax.barh(labels, p["reverts"], color=RED)
    ax.set_title("enwiki: top page-windows by reverts (1-hour windows, self-reverts excluded)")
    ax.set_xlabel("Reverts in the window")
    ax.set_ylabel("Page (window start, MM-DD HH UTC)")
    save(fig, "12_top_page_windows.png")

    # ---- surprises (rule-based, computed from the results above)
    surprises = []
    sh = res["shape"].iloc[0]
    nl = res["nulls_per_column"].set_index("column_name")
    if nl.loc["page_id", "null_pct"] > 99:
        surprises.append(f"`page_id` is NULL for {nl.loc['page_id', 'null_pct']}% of rows: the recentchange feed does not carry "
                         "it, so pages are identified by (wiki, title). Source: query `nulls_per_column`.")
    if len(res["empty_hours"]):
        surprises.append(f"{len(res['empty_hours'])} event-hour(s) have zero events (query `empty_hours`): collection gap or "
                         "server-side loss. Check `py check_collector.py`.")
    dd = res["dup_stats"]
    if len(dd) and dd.iloc[0]["duplicates"] > 0:
        surprises.append(f"{int(dd.iloc[0]['duplicates']):,} duplicate event_ids were removed (query `dup_stats`).")
    tw = res["top_wikis"]
    if len(tw) and tw.iloc[0]["wiki"] != "enwiki":
        surprises.append(f"The busiest wiki is `{tw.iloc[0]['wiki']}` ({tw.iloc[0]['pct_of_all']}% of events), not enwiki "
                         "(query `top_wikis`). Wikidata and Commons traffic is mostly bots and tooling.")
    ls = res["revert_link_sources"].set_index("reverted_rev_source")
    if "comment" in ls.index:
        surprises.append(f"Only {int(ls.loc['comment', 'revert_events']):,} reverts ({ls.loc['comment', 'pct']}%) name the undone "
                         "revision in their comment (current enwiki format `Undid revision [[Special:Diff/N|N]]`); the rest are "
                         "linked through the revert's `rev_old` (query `revert_link_sources`).")
    tt = res["ttr_summary"].set_index("scope")
    if "all reverts" in tt.index and pd.notna(tt.loc["all reverts", "match_rate_pct"]):
        surprises.append(f"{tt.loc['all reverts', 'match_rate_pct']}% of linked reverts matched an edit inside the collected "
                         "window (query `ttr_summary`); the rest undid edits older than the window.")
    sr = res["self_revert_stats"].iloc[0]
    if sr["self_reverts"]:
        surprises.append(f"{int(sr['self_reverts']):,} reverts ({sr['self_revert_pct']}%) are self-reverts, a user undoing their "
                         "own edit (query `self_revert_stats`); they are excluded from the page-window signals.")
    an = res["anon_breakdown"]
    ip = an[an["user_kind"].str.contains("IP")]
    tmp = an[an["user_kind"].str.contains("temporary")]
    if len(tmp):
        ip_n = int(ip.iloc[0]["human_edits"]) if len(ip) else 0
        surprises.append(f"Temporary accounts ('~...') are {tmp.iloc[0]['pct']}% of human edits and IP-address edits are "
                         f"{ip_n:,} (query `anon_breakdown`): anonymous editing now happens through temporary accounts, "
                         "so IP-only anonymity checks would miss it.")
    surprises.append("Review the charts and the tables by hand for anything else odd before putting it on slides.")

    # ---- summary
    print("Writing eda_summary.md...")
    head = [
        "# WikiWatch EDA summary",
        "",
        f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by `eda/run_eda.py` from `{EVENTS_PQ}`. "
        f"Data window (meta.dt): {sh['first_event_ts']} to {sh['last_event_ts']} UTC; {int(sh['rows']):,} deduped events.",
        "",
        "Every number below is the result of the query printed under it. Queries are also in `eda/queries.sql`. "
        "`events` in the SQL is a view over the deduped staging parquet.",
        "",
        "Caveats: revert detection is a comment regex (English-centric, defined once in query `stage_raw`); "
        "human edit = `type = 'edit'` and not bot; the first and last day/hour of the window are partial.",
        "",
        "## Surprises",
        "",
    ] + [f"- {s}" for s in surprises] + ["", "## Results", ""]
    (OUT / "eda_summary.md").write_text("\n".join(head) + "\n" + "\n".join(rep.parts), encoding="utf-8")
    print(f"Done. Outputs in {OUT}")


if __name__ == "__main__":
    main()
