# Databricks notebook source
# MAGIC %md
# MAGIC # WikiWatch 03: silver (typed, deduped, revert-tagged)
# MAGIC Streams from the bronze Delta tables (`availableNow`). Each micro-batch is parsed, deduped on `event_id`
# MAGIC and inserted with an insert-only `MERGE`, so re-uploaded or overlapping collector files never create duplicates,
# MAGIC whatever order files arrive in.
# MAGIC
# MAGIC 1. `silver_page_change` first (one row per page_change event: page_id, editor history, `revision.revert`).
# MAGIC 2. `silver_edits`: recentchange rows joined (stream-static) to `silver_page_change` on `(wiki, rev_id)`, so each edit
# MAGIC    gets the language-neutral revert method when the page_change feed has it, else the comment regex.
# MAGIC 3. Late page_change data (for example a backfill uploaded after its recentchange files): a repair step re-tags
# MAGIC    silver_edits rows that had no page_change match but now do.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.getcwd())
import wikiwatch_lib as W  # noqa: E402
from delta.tables import DeltaTable  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

CATALOG, SCHEMA = "workspace", "wikiwatch"
DB = f"{CATALOG}.{SCHEMA}"
VOL = f"/Volumes/{CATALOG}/{SCHEMA}"


def ensure_table(name, df, partition="event_date"):
    if not spark.catalog.tableExists(f"{DB}.{name}"):
        df.limit(0).write.format("delta").partitionBy(partition).saveAsTable(f"{DB}.{name}")


def insert_new(name, batch, key="event_id"):
    batch = batch.dropDuplicates([key])
    (DeltaTable.forName(spark, f"{DB}.{name}").alias("t")
     .merge(batch.alias("s"), f"t.event_date = s.event_date AND t.{key} = s.{key}")
     .whenNotMatchedInsertAll().execute())


# COMMAND ----------

# MAGIC %md ## 1. silver_page_change

# COMMAND ----------

pc_empty = W.parse_page_change(spark.table(f"{DB}.bronze_page_change").limit(0))
ensure_table("silver_page_change", pc_empty)

q = (spark.readStream.table(f"{DB}.bronze_page_change")
     .writeStream
     .foreachBatch(lambda b, i: insert_new("silver_page_change", W.parse_page_change(b)))
     .option("checkpointLocation", f"{VOL}/checkpoints/silver_page_change")
     .trigger(availableNow=True).start())
q.awaitTermination()

# COMMAND ----------

# MAGIC %md ## 2. silver_edits

# COMMAND ----------

pc_tbl = f"{DB}.silver_page_change"
ed_empty = W.silver_edits(spark.table(f"{DB}.bronze_events").limit(0), spark.table(pc_tbl).limit(0))
ensure_table("silver_edits", ed_empty)


def edits_batch(b, i):
    pc = spark.table(pc_tbl)  # re-read each batch so it sees the latest page_change rows
    insert_new("silver_edits", W.silver_edits(b, pc))


q = (spark.readStream.table(f"{DB}.bronze_events")
     .writeStream.foreachBatch(edits_batch)
     .option("checkpointLocation", f"{VOL}/checkpoints/silver_edits")
     .trigger(availableNow=True).start())
q.awaitTermination()

# COMMAND ----------

# MAGIC %md ## 3. Repair: re-tag edits whose page_change row arrived later

# COMMAND ----------

pc_min = spark.table(pc_tbl).agg(F.min("event_date")).first()[0]
if pc_min is not None:
    ed = spark.table(f"{DB}.silver_edits")
    pc = spark.table(pc_tbl)
    stale = (ed.where((~F.col("has_page_change")) & F.col("type").isin("edit", "new") & (F.col("event_date") >= pc_min))
             .join(pc.select("wiki", F.col("rev_id").alias("rev_new")).distinct(), ["wiki", "rev_new"], "left_semi"))
    tag_cols = ["page_id", "editor_edit_count", "editor_registered_ts", "has_page_change", "is_revert", "revert_method",
                "reverted_rev_id", "reverted_oldest_id", "reverted_rev_source", "prior_user"]
    fixed = W.attach_tags(stale.drop(*tag_cols), pc).select(*W.SILVER_EDIT_COLS)
    n = fixed.count()
    if n:
        (DeltaTable.forName(spark, f"{DB}.silver_edits").alias("t")
         .merge(fixed.alias("s"), "t.event_date = s.event_date AND t.event_id = s.event_id")
         .whenMatchedUpdateAll().execute())
    print("re-tagged edits:", n)

# COMMAND ----------

display(spark.sql(f"""
  SELECT count(*) AS edits_rows, count(DISTINCT event_id) AS distinct_ids,
         sum(CAST(has_page_change AS INT)) AS with_page_change,
         sum(CAST(is_revert AS INT)) AS reverts,
         min(event_ts) AS min_ts, max(event_ts) AS max_ts
  FROM {DB}.silver_edits"""))
