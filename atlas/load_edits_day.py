#!/usr/bin/env python3
"""Load ONE UTC day of raw edit events for a few wikis into Atlas `wikiwatch.edits_day` (for "ask it twice").

  python atlas/load_edits_day.py --date 2026-11-25 [--wikis enwiki] [--stream-dir C:\\wikiwatch-data]

Reads the raw collector files directly (not Spark output), so the MQL count is independent of the Spark pipeline.
Rows: every recentchange event of the chosen wikis whose meta.dt falls on that day, canary dropped, deduped on meta.id.
Stores only what the metric needs: _id = meta.id, wiki, type, ts (Date), bot. About 150 bytes per doc.
Replaces any previous day in the collection (it holds one day at a time to stay inside 512 MB).
"""
import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
from pymongo import MongoClient, InsertOne

sys.path.insert(0, str(Path(__file__).resolve().parent))
from load_atlas import load_env  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", required=True, help="UTC day, YYYY-MM-DD")
    ap.add_argument("--wikis", default="enwiki", help="comma-separated wiki ids")
    ap.add_argument("--stream-dir", default=os.environ.get("WIKIWATCH_DIR", r"C:\wikiwatch-data"))
    args = ap.parse_args()
    load_env()
    uri = os.environ.get("ATLAS_URI") or sys.exit("ATLAS_URI is not set (env var or .env)")
    day = datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    wikis = [w.strip() for w in args.wikis.split(",") if w.strip()]
    glob = str(Path(args.stream_dir) / "raw" / "**" / "*.jsonl.gz").replace("\\", "/")

    print(f"scanning {glob} for {wikis} on {args.date} ...")
    con = duckdb.connect()
    rows = con.execute(f"""
        SELECT meta.id AS id, wiki, type, meta.dt AS dt, COALESCE(bot, false) AS bot
        FROM read_json('{glob}', format='newline_delimited', ignore_errors=true,
             columns={{'meta': 'STRUCT(id VARCHAR, dt VARCHAR, domain VARCHAR)', 'wiki': 'VARCHAR',
                       'type': 'VARCHAR', 'bot': 'BOOLEAN'}})
        WHERE wiki IN (SELECT unnest(?)) AND meta.dt >= ? AND meta.dt < ?
          AND COALESCE(meta.domain, '') <> 'canary'
        QUALIFY row_number() OVER (PARTITION BY meta.id ORDER BY meta.dt) = 1
    """, [wikis, args.date, (day + timedelta(days=1)).strftime("%Y-%m-%d")]).fetchall()
    print(f"{len(rows):,} events")

    coll = MongoClient(uri, appname="wikiwatch-loader")["wikiwatch"]["edits_day"]
    coll.drop()
    batch = []
    for i, w, t, dt, b in rows:
        batch.append(InsertOne({"_id": i, "wiki": w, "type": t, "bot": b,
                                "ts": datetime.fromisoformat(dt.replace("Z", "+00:00"))}))
        if len(batch) >= 5000:
            coll.bulk_write(batch, ordered=False)
            batch = []
    if batch:
        coll.bulk_write(batch, ordered=False)
    coll.create_index([("wiki", 1), ("ts", 1)])
    print(f"edits_day now holds {coll.estimated_document_count():,} docs for {args.date} {wikis}")


if __name__ == "__main__":
    main()
