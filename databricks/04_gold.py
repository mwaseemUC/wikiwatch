# Databricks notebook source
# MAGIC %md
# MAGIC # WikiWatch 04: revert links + gold
# MAGIC - `silver_revert_links`: each revert linked to the edit(s) it undid; tag reverts link the whole reverted revision range.
# MAGIC - `edit_truth`: per edit, `was_reverted` (by someone else) and time to revert. Ground truth for the AI step.
# MAGIC - `gold_page_window`: 1-hour page windows (batch, exact distinct counts) + 7-day baseline, attack score, flag, reasons.
# MAGIC - `gold_page_window_5m`: 5-minute windows from a Structured Streaming aggregation with a watermark (append mode).
# MAGIC - `gold_wiki_hour`: edits per wiki per hour ("ask it twice" metric).
# MAGIC
# MAGIC Widget `recompute_days`: how many recent days of page windows to rebuild (`all` on the first run).

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.getcwd())
import wikiwatch_lib as W  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

CATALOG, SCHEMA = "workspace", "wikiwatch"
DB = f"{CATALOG}.{SCHEMA}"
VOL = f"/Volumes/{CATALOG}/{SCHEMA}"
dbutils.widgets.text("recompute_days", "3")
RECOMPUTE = dbutils.widgets.get("recompute_days").strip().lower()

edits = spark.table(f"{DB}.silver_edits")

# COMMAND ----------

# MAGIC %md ## Revert links and ground truth (full rebuild: a new revert can change an old edit's truth)

# COMMAND ----------

links = W.revert_links(edits)
links.write.format("delta").mode("overwrite").option("overwriteSchema", "true") \
    .partitionBy("revert_date").saveAsTable(f"{DB}.silver_revert_links")
links = spark.table(f"{DB}.silver_revert_links")

W.edit_truth(edits, links).write.format("delta").mode("overwrite").option("overwriteSchema", "true") \
    .saveAsTable(f"{DB}.edit_truth")

display(spark.sql(f"""
  SELECT reverted_rev_source, revert_method, count(*) AS links,
         sum(CAST(reverted_event_id IS NOT NULL AS INT)) AS target_collected,
         sum(CAST(is_self_revert AS INT)) AS self_reverts
  FROM {DB}.silver_revert_links GROUP BY ALL ORDER BY links DESC"""))

# COMMAND ----------

# MAGIC %md ## gold_page_window (1 h, batch) with baseline and attack score

# COMMAND ----------

tbl = f"{DB}.gold_page_window"
if RECOMPUTE == "all" or not spark.catalog.tableExists(tbl):
    pw = W.add_baseline_and_score(W.page_windows(edits, links))
    pw.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(tbl)
else:
    days = int(RECOMPUTE)
    max_ts = edits.agg(F.max("event_ts")).first()[0]
    keep_from = F.date_trunc("day", F.lit(max_ts) - F.expr(f"INTERVAL {days} DAYS"))
    # include 7 more days before the rebuilt range so the trailing baseline is complete
    src = edits.where(F.col("event_ts") >= keep_from - F.expr(f"INTERVAL {W.BASELINE_HOURS} HOURS"))
    pw = W.add_baseline_and_score(W.page_windows(src, links)).where(F.col("window_start") >= keep_from)
    cutoff = spark.range(1).select(keep_from.alias("c")).first()["c"]
    pw.write.format("delta").mode("overwrite") \
        .option("replaceWhere", f"window_start >= '{cutoff:%Y-%m-%d %H:%M:%S}'").saveAsTable(tbl)

display(spark.sql(f"""
  SELECT count(*) AS page_windows, sum(CAST(is_flagged AS INT)) AS flagged,
         sum(CAST(is_edit_war AS INT)) AS edit_wars, min(window_start) AS first_window, max(window_start) AS last_window
  FROM {tbl}"""))

# COMMAND ----------

# MAGIC %md ## gold_page_window_5m (Structured Streaming, watermark, append)

# COMMAND ----------

q = (W.stream_page_windows_5m(
        spark.readStream.option("skipChangeCommits", "true").table(f"{DB}.silver_edits"))
     .writeStream.format("delta").outputMode("append")
     .option("checkpointLocation", f"{VOL}/checkpoints/gold_page_window_5m")
     .trigger(availableNow=True)
     .toTable(f"{DB}.gold_page_window_5m"))
q.awaitTermination()

# COMMAND ----------

# MAGIC %md ## gold_wiki_hour

# COMMAND ----------

W.wiki_hour(edits).write.format("delta").mode("overwrite").option("overwriteSchema", "true") \
    .saveAsTable(f"{DB}.gold_wiki_hour")
display(spark.table(f"{DB}.gold_wiki_hour").orderBy(F.desc("edits")).limit(10))
