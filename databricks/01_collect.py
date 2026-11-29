# Databricks notebook source
# MAGIC %md
# MAGIC # WikiWatch 01: collect (runs `collector.py` inside the scheduled Databricks job)
# MAGIC Free Edition can reach `stream.wikimedia.org` (tested Nov 28: HTTP 200 with events), so collection runs here.
# MAGIC
# MAGIC Both feeds are collected in parallel, each resuming from the position saved in
# MAGIC `landing/_state/<stream>/`. The collector writes to the job's local disk (volumes do not support appends, which
# MAGIC the collector's log and run files need); this notebook then copies:
# MAGIC - finished `.jsonl.gz` files -> `landing/<stream>/ingest_date=.../ingest_hour=.../` (where Auto Loader looks)
# MAGIC - the saved position and run log -> `landing/_state/<stream>/`, only **after** the files are copied
# MAGIC - any unfinished `.part` file -> `landing/_state/<stream>/_inprogress/`, restored next run so nothing is lost
# MAGIC
# MAGIC The first run must find a saved position: copy it once from the laptop (README, Cloud setup, step A3).

# COMMAND ----------

import os
import shutil
import subprocess
import sys
import time

CATALOG, SCHEMA = "workspace", "wikiwatch"
LANDING = f"/Volumes/{CATALOG}/{SCHEMA}/landing"
LOCAL = "/tmp/wikiwatch"
COLLECTOR = os.path.join(os.getcwd(), "collector.py")
STATE_FILES = ["_last_event_id.txt", "_last_event_dt.txt", "_runs.jsonl"]
dbutils.widgets.text("max_minutes", "60")
MAX_MINUTES = dbutils.widgets.get("max_minutes")
STREAMS = ["recentchange", "page_change"]


def local_dir(stream):
    # same layout as on the laptop: recentchange at the top of WIKIWATCH_DIR, other streams in a subfolder
    return LOCAL if stream == "recentchange" else f"{LOCAL}/{stream}"


assert os.path.exists(COLLECTOR), f"{COLLECTOR} not found: run databricks/deploy.ps1 to upload collector.py"
shutil.rmtree(LOCAL, ignore_errors=True)

# COMMAND ----------

# MAGIC %md ## Restore saved positions (and any unfinished file) from the volume

# COMMAND ----------

for s in STREAMS:
    d, vol_state = local_dir(s), f"{LANDING}/_state/{s}"
    os.makedirs(d, exist_ok=True)
    for f in STATE_FILES:
        if os.path.exists(f"{vol_state}/{f}"):
            shutil.copyfile(f"{vol_state}/{f}", f"{d}/{f}")
    if os.path.isdir(f"{vol_state}/_inprogress"):
        os.makedirs(f"{d}/_inprogress", exist_ok=True)
        for p in os.listdir(f"{vol_state}/_inprogress"):
            shutil.copyfile(f"{vol_state}/_inprogress/{p}", f"{d}/_inprogress/{p}")
    if not os.path.exists(f"{d}/_last_event_id.txt"):
        raise RuntimeError(f"No saved position for {s} in {vol_state}. Seed it from the laptop (README step A3).")
    print(s, "position:", open(f"{d}/_last_event_id.txt").read()[:160])

# COMMAND ----------

# MAGIC %md ## Collect both streams in parallel

# COMMAND ----------

env = dict(os.environ, WIKIWATCH_DIR=LOCAL)
procs = {s: subprocess.Popen([sys.executable, COLLECTOR, "--stream", s, "--resume", "--max-minutes", MAX_MINUTES],
                             env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
         for s in STREAMS}
t0 = time.time()
outputs = {s: p.communicate()[0] for s, p in procs.items()}
codes = {s: p.returncode for s, p in procs.items()}
for s in STREAMS:
    lines = outputs[s].strip().splitlines()
    print(f"== {s}: exit {codes[s]}, {len(lines)} log lines")
    for ln in [x for x in lines if "GAP" in x or "continuity" in x or "RUN END" in x or "ERROR" in x or "fatal" in x]:
        print("  ", ln)
print(f"collect took {time.time() - t0:.0f} s")

# COMMAND ----------

# MAGIC %md ## Land finished files, then save positions

# COMMAND ----------

summary = {}
for s in STREAMS:
    d, vol_state = local_dir(s), f"{LANDING}/_state/{s}"
    raw = f"{d}/raw"
    n = size = 0
    for root, _, files in os.walk(raw):
        for f in files:
            if not f.endswith(".jsonl.gz"):
                continue
            rel = os.path.relpath(os.path.join(root, f), raw)
            dest = f"{LANDING}/{s}/{rel}"
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copyfile(os.path.join(root, f), dest)
            n += 1
            size += os.path.getsize(dest)
    summary[s] = (n, size)
    # positions last: if anything above failed, the next run re-collects from the old position (silver dedupes)
    os.makedirs(vol_state, exist_ok=True)
    for f in STATE_FILES:
        if os.path.exists(f"{d}/{f}"):
            shutil.copyfile(f"{d}/{f}", f"{vol_state}/{f}")
    shutil.rmtree(f"{vol_state}/_inprogress", ignore_errors=True)
    parts = [p for p in os.listdir(f"{d}/_inprogress")] if os.path.isdir(f"{d}/_inprogress") else []
    if parts:
        os.makedirs(f"{vol_state}/_inprogress", exist_ok=True)
        for p in parts:
            shutil.copyfile(f"{d}/_inprogress/{p}", f"{vol_state}/_inprogress/{p}")
    if os.path.exists(f"{d}/collector.log"):
        with open(f"{d}/collector.log", encoding="utf-8") as fh:
            log_tail = fh.read()[-20000:]
        with open(f"{vol_state}/collector_last_run.log", "w", encoding="utf-8") as fh:
            fh.write(log_tail)
    print(f"{s}: landed {n} files, {size / 1e6:.1f} MB; position saved; {len(parts)} unfinished file(s) kept")

bad = {s: c for s, c in codes.items() if c != 0}
if bad:
    raise RuntimeError(f"collector exited with errors: {bad} (files that finished were landed; see output above)")
