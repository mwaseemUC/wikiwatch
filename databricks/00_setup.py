# Databricks notebook source
# MAGIC %md
# MAGIC # WikiWatch 00: setup (run once)
# MAGIC Creates the schema and the three volumes. Free Edition: the default catalog is `workspace`.
# MAGIC
# MAGIC | Volume | Holds |
# MAGIC |---|---|
# MAGIC | `landing` | raw gzip JSONL from the collector: `recentchange/ingest_date=.../`, `page_change/ingest_date=.../`, collector state in `_state/` |
# MAGIC | `checkpoints` | Structured Streaming checkpoints and Auto Loader schema locations |
# MAGIC | `exports` | JSON handed to MongoDB Atlas (`flagged_pages/`, `edit_truth/`) |

# COMMAND ----------

CATALOG, SCHEMA = "workspace", "wikiwatch"
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}")
for v in ("landing", "checkpoints", "exports"):
    spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{SCHEMA}.{v}")
display(spark.sql(f"SHOW VOLUMES IN {CATALOG}.{SCHEMA}"))

# COMMAND ----------

# MAGIC %md
# MAGIC ### Check the landed files (the professor's point: can Databricks read what the collector lands?)

# COMMAND ----------

for stream in ("recentchange", "page_change"):
    path = f"/Volumes/{CATALOG}/{SCHEMA}/landing/{stream}"
    try:
        days = dbutils.fs.ls(path)
        n = sum(len(dbutils.fs.ls(h.path)) for d in days for h in dbutils.fs.ls(d.path))
        print(f"{stream}: {len(days)} ingest_date folders, {n} files")
        sample = spark.read.text(path + "/*/*/*.jsonl.gz").limit(1).collect()
        print("  first line starts:", sample[0].value[:120] if sample else "(none)")
    except Exception as e:  # noqa: BLE001
        print(f"{stream}: not readable yet ({type(e).__name__}: {str(e)[:150]})")
