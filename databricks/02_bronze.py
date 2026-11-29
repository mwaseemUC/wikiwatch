# Databricks notebook source
# MAGIC %md
# MAGIC # WikiWatch 02: bronze (Auto Loader + Structured Streaming)
# MAGIC Two incremental streams pick up only files they have not seen before (tracked in the checkpoint):
# MAGIC - `landing/recentchange/**` -> `bronze_events`
# MAGIC - `landing/page_change/**` -> `bronze_page_change`
# MAGIC
# MAGIC Rows keep the raw JSON line untouched plus `event_id` (meta.id), `event_dt`, `event_date`, `_source_file`, `_loaded_at`.
# MAGIC Canary events are dropped. Trigger is `availableNow` (the trigger serverless supports): each job run processes
# MAGIC everything new and stops, so a schedule gives near-real-time micro-batches without an always-on cluster.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.getcwd())
import wikiwatch_lib as W  # noqa: E402

CATALOG, SCHEMA = "workspace", "wikiwatch"
VOL = f"/Volumes/{CATALOG}/{SCHEMA}"

# COMMAND ----------


def bronze_stream(stream, table):
    src = f"{VOL}/landing/{stream}"
    ckpt = f"{VOL}/checkpoints/bronze_{stream}"
    import os
    if not os.path.isdir(src):
        print(f"{table}: skipped, {src} does not exist yet (nothing uploaded for {stream})")
        return
    df = (spark.readStream.format("cloudFiles")
          .option("cloudFiles.format", "text")
          .option("cloudFiles.schemaLocation", ckpt + "/_schema")
          .option("cloudFiles.includeExistingFiles", "true")
          .option("pathGlobFilter", "*.jsonl.gz")
          .option("cloudFiles.maxFilesPerTrigger", 40)
          .load(src)
          .select("value", "_metadata"))
    out = W.bronze_columns(df)
    q = (out.writeStream.format("delta")
         .option("checkpointLocation", ckpt)
         .partitionBy("event_date")
         .trigger(availableNow=True)
         .toTable(f"{CATALOG}.{SCHEMA}.{table}"))
    q.awaitTermination()
    p = q.lastProgress or {}
    print(f"{table}: last batch rows={p.get('numInputRows')}, batch={p.get('batchId')}")


bronze_stream("recentchange", "bronze_events")
bronze_stream("page_change", "bronze_page_change")

# COMMAND ----------

parts = [f"""SELECT '{t}' AS t, count(*) AS rows, min(event_dt) AS min_dt, max(event_dt) AS max_dt,
                  count(DISTINCT _source_file) AS files FROM {CATALOG}.{SCHEMA}.{t}"""
         for t in ("bronze_events", "bronze_page_change") if spark.catalog.tableExists(f"{CATALOG}.{SCHEMA}.{t}")]
display(spark.sql(" UNION ALL ".join(parts)))
