#!/usr/bin/env python3
"""Upsert flagged page-windows (Databricks export) into MongoDB Atlas `wikiwatch.flagged_pages`.

  python atlas/load_atlas.py --dir <folder with the exported part-*.json files>

Connection string comes from env ATLAS_URI (read-write loader user; never the read-only MCP user).
Also creates the regular indexes, a TTL index that drops windows after 8 days (keeps M0 under 512 MB),
the Atlas Search index from atlas/search_index.json, and a `meta` doc with the load time.
"""
import argparse
import glob
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pymongo import ASCENDING, DESCENDING, MongoClient, ReplaceOne
from pymongo.errors import OperationFailure

DB = "wikiwatch"
TTL_SECONDS = 8 * 24 * 3600
HERE = Path(__file__).resolve().parent


def parse_dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def load_env():
    """Read ATLAS_URI from .env in the project folder if it is not already set (laptop runs)."""
    env = HERE.parent / ".env"
    if "ATLAS_URI" not in os.environ and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("ATLAS_URI="):
                os.environ["ATLAS_URI"] = line.split("=", 1)[1].strip().strip('"').strip("'")


def docs_from(folder):
    files = sorted(glob.glob(os.path.join(folder, "**", "*.json"), recursive=True))
    if not files:
        sys.exit(f"no .json files under {folder}")
    for f in files:
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    d = json.loads(line)
                    d["window_start"] = parse_dt(d["window_start"])
                    d["window_end"] = parse_dt(d.get("window_end"))
                    for e in d.get("edits") or []:
                        e["ts"] = parse_dt(e.get("ts"))
                    yield d


def ensure_search_index(coll):
    spec = json.loads((HERE / "search_index.json").read_text(encoding="utf-8"))
    try:
        existing = {i["name"] for i in coll.list_search_indexes()}
        if spec["name"] in existing:
            coll.update_search_index(spec["name"], spec["definition"])
            print(f"search index {spec['name']}: updated")
        else:
            coll.create_search_index({"name": spec["name"], "definition": spec["definition"]})
            print(f"search index {spec['name']}: created (builds in the background)")
    except OperationFailure as e:
        print(f"search index not created automatically ({e.code}): create it in the Atlas UI from atlas/search_index.json")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--batch", type=int, default=500)
    args = ap.parse_args()
    load_env()
    uri = os.environ.get("ATLAS_URI")
    if not uri:
        sys.exit("ATLAS_URI is not set (env var or .env)")

    client = MongoClient(uri, appname="wikiwatch-loader")
    coll = client[DB]["flagged_pages"]
    ops, n, newest = [], 0, None
    for d in docs_from(args.dir):
        ops.append(ReplaceOne({"_id": d["_id"]}, d, upsert=True))
        newest = max(newest, d["window_start"]) if newest else d["window_start"]
        if len(ops) >= args.batch:
            coll.bulk_write(ops, ordered=False)
            n += len(ops)
            ops = []
    if ops:
        coll.bulk_write(ops, ordered=False)
        n += len(ops)

    coll.create_index([("window_start", DESCENDING), ("attack_score", DESCENDING)], name="recent_by_score")
    coll.create_index([("wiki", ASCENDING), ("window_start", DESCENDING)], name="wiki_recent")
    coll.create_index([("attack_score", DESCENDING)], name="score")
    try:
        coll.create_index("window_end", expireAfterSeconds=TTL_SECONDS, name="ttl_8d")
    except OperationFailure as e:
        print("TTL index:", e)
    ensure_search_index(coll)

    total = coll.estimated_document_count()
    stats = client[DB].command("collStats", "flagged_pages")
    client[DB]["meta"].replace_one({"_id": "last_load"}, {
        "_id": "last_load", "loaded_at": datetime.now(timezone.utc), "upserted": n,
        "newest_window": newest, "docs_in_collection": total}, upsert=True)
    print(f"upserted {n} docs; collection now {total} docs, "
          f"{stats.get('size', 0) / 1e6:.1f} MB data, {stats.get('storageSize', 0) / 1e6:.1f} MB on disk; "
          f"newest window {newest}")
    if newest and newest < datetime.now(timezone.utc) - timedelta(days=8):
        print("NOTE: newest window is older than the TTL, so Atlas will expire these docs soon. "
              "Load a fresh export from the scheduled pipeline.")


if __name__ == "__main__":
    main()
