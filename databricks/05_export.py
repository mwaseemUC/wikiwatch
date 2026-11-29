# Databricks notebook source
# MAGIC %md
# MAGIC # WikiWatch 05: export the hot slice for MongoDB Atlas
# MAGIC Atlas M0 has 512 MB, so only flagged page-windows from the last `days` days go there:
# MAGIC top `per_hour` per hour by attack score, Wikipedia language editions only (`is_wikipedia`), up to 25 of the window's edits embedded.
# MAGIC
# MAGIC Writes JSON lines to the `exports` volume; the GitHub Actions job downloads them and upserts into Atlas.
# MAGIC `edit_truth/` (was_reverted for the embedded edits) is exported separately and **never loaded into Atlas**,
# MAGIC so Claude, reading Atlas through the MCP server, cannot see the answer it is graded against.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.getcwd())
import wikiwatch_lib as W  # noqa: E402
from pyspark.sql import Window  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

CATALOG, SCHEMA = "workspace", "wikiwatch"
DB = f"{CATALOG}.{SCHEMA}"
VOL = f"/Volumes/{CATALOG}/{SCHEMA}"
dbutils.widgets.text("days", "7")
dbutils.widgets.text("per_hour", "100")
DAYS, PER_HOUR = int(dbutils.widgets.get("days")), int(dbutils.widgets.get("per_hour"))
MAX_EDITS = 25

pw = spark.table(f"{DB}.gold_page_window")
max_w = pw.agg(F.max("window_start")).first()[0]
flag = (pw.where(F.col("is_flagged") & F.col("is_wikipedia")
                 & (F.col("window_start") >= F.lit(max_w) - F.expr(f"INTERVAL {DAYS} DAYS")))
        .withColumn("rank_in_hour", F.row_number().over(
            Window.partitionBy("window_start").orderBy(F.desc("attack_score"), F.desc("edits"))))
        .where(F.col("rank_in_hour") <= PER_HOUR))

# COMMAND ----------

e = (spark.table(f"{DB}.silver_edits").where(F.col("type").isin("edit", "new"))
     .withColumn("window_start", F.date_trunc("hour", "event_ts"))
     .join(flag.select("wiki", "title", "window_start"), ["wiki", "title", "window_start"], "left_semi"))
edit_struct = F.struct(
    # ts first: sort_array orders structs by their first field
    F.date_format("event_ts", "yyyy-MM-dd'T'HH:mm:ss'Z'").alias("ts"), F.col("event_id"), F.col("user"),
    F.col("is_anon"), F.col("is_bot"), F.col("editor_edit_count"), F.col("comment"), F.col("byte_delta"),
    F.col("length_new"), F.col("rev_old"), F.col("rev_new"), F.col("is_revert"), F.col("revert_method"),
    F.col("minor"))
emb = (e.withColumn("_r", F.row_number().over(Window.partitionBy("wiki", "title", "window_start")
                                              .orderBy(F.desc("event_ts"))))
       .where(F.col("_r") <= MAX_EDITS)
       .groupBy("wiki", "title", "window_start")
       .agg(F.sort_array(F.collect_list(edit_struct), asc=False).alias("edit_list")))

docs = (flag.join(emb, ["wiki", "title", "window_start"], "left")
        .select(
            F.concat_ws(":", "wiki", "title", F.date_format("window_start", "yyyy-MM-dd'T'HH:mm:ss'Z'")).alias("_id"),
            "wiki", "title", "page_id", "namespace", "server_name",
            F.date_format("window_start", "yyyy-MM-dd'T'HH:mm:ss'Z'").alias("window_start"),
            F.date_format("window_end", "yyyy-MM-dd'T'HH:mm:ss'Z'").alias("window_end"),
            F.struct("edits", "reverts", "self_reverts", "distinct_users", "reverting_users", "anon_edits",
                     "bot_edits", "net_bytes_removed", "baseline_edits_per_hour", "burst_ratio").alias("signals"),
            "attack_score", "rank_in_hour", "is_edit_war", "reasons", F.col("edit_list").alias("edits"),
            F.concat(F.lit("https://"), F.col("server_name"), F.lit("/wiki/"),
                     F.regexp_replace("title", " ", "_")).alias("page_url")))

out = f"{VOL}/exports/flagged_pages"
docs.coalesce(1).write.mode("overwrite").json(out)
print("flagged page-window docs:", spark.read.json(out).count(), "| latest window:", max_w)

# COMMAND ----------

truth = (spark.table(f"{DB}.edit_truth")
         .join(e.select("event_id"), "event_id", "left_semi")
         .select("event_id", "wiki", "rev_new", "was_reverted", "time_to_revert_s", "reverted_by_method"))
truth.coalesce(1).write.mode("overwrite").json(f"{VOL}/exports/edit_truth")
print("truth rows:", spark.read.json(f"{VOL}/exports/edit_truth").count())

# COMMAND ----------

# MAGIC %md ### gold_wiki_hour export (Spark side of "ask it twice", compared by queries/ask_it_twice.py)

# COMMAND ----------

(spark.table(f"{DB}.gold_wiki_hour")
 .select("wiki", F.date_format("hour", "yyyy-MM-dd'T'HH:mm:ss'Z'").alias("hour"), "edits")
 .coalesce(1).write.mode("overwrite").json(f"{VOL}/exports/wiki_hour"))
