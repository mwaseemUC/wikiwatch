#!/usr/bin/env python3
"""Check both Atlas users from .env without printing any connection string.

  python atlas/check_atlas.py

ATLAS_URI (loader): must ping, write and delete a test doc in wikiwatch._check.
WIKIWATCH_MCP_URI (read-only): must ping, and must be REFUSED when it tries to write.
"""
import os
import sys
from pathlib import Path

from pymongo import MongoClient
from pymongo.errors import OperationFailure, PyMongoError

ENV = Path(__file__).resolve().parent.parent / ".env"


def read_env():
    vals = {}
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                vals[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("ATLAS_URI", "WIKIWATCH_MCP_URI"):
        vals[k] = os.environ.get(k) or vals.get(k)
    return vals


def host(uri):
    return uri.split("@")[-1].split("/")[0] if uri and "@" in uri else "?"


def main():
    env = read_env()
    ok = True

    uri = env.get("ATLAS_URI")
    if not uri or "<" in uri:
        print("ATLAS_URI: missing or still has a <placeholder> in .env")
        ok = False
    else:
        try:
            c = MongoClient(uri, serverSelectionTimeoutMS=10000)
            c.admin.command("ping")
            coll = c["wikiwatch"]["_check"]
            coll.insert_one({"_id": "check"})
            coll.delete_one({"_id": "check"})
            c["wikiwatch"].drop_collection("_check")
            print(f"ATLAS_URI (loader) on {host(uri)}: ping OK, write OK")
        except PyMongoError as e:
            print(f"ATLAS_URI (loader) on {host(uri)}: FAILED ({type(e).__name__}: {str(e)[:200]})")
            ok = False

    uri = env.get("WIKIWATCH_MCP_URI")
    if not uri or "<" in uri:
        print("WIKIWATCH_MCP_URI: missing or still has a <placeholder> in .env")
        ok = False
    else:
        try:
            c = MongoClient(uri, serverSelectionTimeoutMS=10000)
            c.admin.command("ping")
            try:
                c["wikiwatch"]["_check"].insert_one({"_id": "should_fail"})
                c["wikiwatch"]["_check"].delete_one({"_id": "should_fail"})
                print(f"WIKIWATCH_MCP_URI on {host(uri)}: ping OK, but it CAN WRITE. Give this user read-only access.")
                ok = False
            except OperationFailure:
                print(f"WIKIWATCH_MCP_URI (read-only) on {host(uri)}: ping OK, write refused (correct)")
        except PyMongoError as e:
            print(f"WIKIWATCH_MCP_URI on {host(uri)}: FAILED ({type(e).__name__}: {str(e)[:200]})")
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
