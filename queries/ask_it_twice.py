#!/usr/bin/env python3
"""Ask it twice (three times): edits per wiki per UTC hour from three independent engines must agree.

  1. DuckDB  over the raw collector files on the laptop          (queries/07_ask_it_twice_duckdb.sql)
  2. MQL     over Atlas edits_day, loaded straight from raw files  (queries/mql/03_ask_it_twice.js)
  3. Spark   gold_wiki_hour in Databricks, exported as JSON        (queries/07_ask_it_twice_spark.sql)

  python queries/ask_it_twice.py --date 2026-11-25 --wikis enwiki --spark-dir <downloaded exports/wiki_hour>

Metric: count of events with type = 'edit', per (wiki, hour of meta.dt), deduped on meta.id, canary excluded.
Writes eda/output/ask_it_twice_<date>.md with every hour side by side and the differences.
"""
import argparse
import glob
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "atlas"))
from load_atlas import load_env  # noqa: E402


def duck(stream_dir, date, wikis):
    sql = (ROOT / "queries" / "07_ask_it_twice_duckdb.sql").read_text(encoding="utf-8")
    g = str(Path(stream_dir) / "raw" / "**" / "*.jsonl.gz").replace("\\", "/")
    nxt = (datetime.strptime(date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    sql = sql.replace("${raw_glob}", g).replace("${day}", date).replace("${next_day}", nxt)
    rows = duckdb.connect().execute(sql).fetchall()
    return {(w, h): n for w, h, n in rows if w in wikis}


def mql(date, wikis):
    coll = MongoClient(os.environ["ATLAS_URI"], appname="wikiwatch-ask-twice")["wikiwatch"]["edits_day"]
    start = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    pipeline = [
        {"$match": {"type": "edit", "wiki": {"$in": wikis}, "ts": {"$gte": start, "$lt": start + timedelta(days=1)}}},
        {"$group": {"_id": {"wiki": "$wiki", "hour": {"$dateTrunc": {"date": "$ts", "unit": "hour"}}},
                    "edits": {"$sum": 1}}},
    ]
    return {(d["_id"]["wiki"], d["_id"]["hour"].strftime("%Y-%m-%d %H:00")): d["edits"]
            for d in coll.aggregate(pipeline)}


def spark(spark_dir, date, wikis):
    out = {}
    for f in glob.glob(os.path.join(spark_dir, "**", "*.json"), recursive=True):
        for line in open(f, encoding="utf-8"):
            if line.strip():
                d = json.loads(line)
                h = d["hour"][:13].replace("T", " ") + ":00"
                if d["wiki"] in wikis and h.startswith(date):
                    out[(d["wiki"], h)] = d["edits"]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", required=True)
    ap.add_argument("--wikis", default="enwiki")
    ap.add_argument("--stream-dir", default=os.environ.get("WIKIWATCH_DIR", r"C:\wikiwatch-data"))
    ap.add_argument("--spark-dir", help="folder with the exported gold_wiki_hour JSON (exports/wiki_hour)")
    a = ap.parse_args()
    load_env()
    wikis = [w.strip() for w in a.wikis.split(",")]

    res = {"duckdb": duck(a.stream_dir, a.date, wikis)}
    res["mql"] = mql(a.date, wikis) if os.environ.get("ATLAS_URI") else {}
    res["spark"] = spark(a.spark_dir, a.date, wikis) if a.spark_dir else {}
    keys = sorted(set().union(*[set(v) for v in res.values()]))
    engines = [e for e in ("duckdb", "mql", "spark") if res[e]]

    lines = [f"# Ask it twice: edits per wiki per hour, {a.date} UTC", "",
             "Metric: events with type = 'edit', deduped on meta.id, canary excluded. Produced by "
             "`queries/ask_it_twice.py` (DuckDB: `queries/07_ask_it_twice_duckdb.sql`, MQL: `queries/mql/03_ask_it_twice.js`, "
             "Spark: `queries/07_ask_it_twice_spark.sql`).", "",
             "| wiki | hour | " + " | ".join(engines) + " | all agree |", "|---|---|" + "---|" * (len(engines) + 1)]
    mismatches = 0
    for k in keys:
        vals = [res[e].get(k) for e in engines]
        ok = len(set(vals)) == 1
        mismatches += not ok
        lines.append(f"| {k[0]} | {k[1]} | " + " | ".join("" if v is None else f"{v:,}" for v in vals)
                     + f" | {'yes' if ok else 'NO'} |")
    tot = {e: sum(res[e].values()) for e in engines}
    lines += ["", "| engine | total edits |", "|---|---|"] + [f"| {e} | {t:,} |" for e, t in tot.items()]
    lines += ["", f"Hours compared: {len(keys)}. Hours where the engines disagree: {mismatches}."]
    out = ROOT / "eda" / "output" / f"ask_it_twice_{a.date}.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-(len(engines) + 4):]))
    print("wrote", out)
    missing = [e for e in ("mql", "spark") if e not in engines]
    if missing:
        print("not compared (no input):", ", ".join(missing))


if __name__ == "__main__":
    main()
