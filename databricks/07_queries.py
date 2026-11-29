# Databricks notebook source
# MAGIC %md
# MAGIC # WikiWatch 07: run every Spark SQL query in `queries/`
# MAGIC Runs each `queries/*.sql` file (DuckDB file skipped), shows every result, and saves it as CSV to
# MAGIC `/Volumes/workspace/wikiwatch/exports/query_results/<file>_<n>.csv` so the numbers in the write-up and
# MAGIC recording come straight from these outputs. Not part of the scheduled job; run it by hand.

# COMMAND ----------

import glob
import os
import re

QDIR = os.path.join(os.getcwd(), "queries")
OUT = "/Volumes/workspace/wikiwatch/exports/query_results"
os.makedirs(OUT, exist_ok=True)
files = sorted(f for f in glob.glob(os.path.join(QDIR, "*.sql")) if "duckdb" not in f)
print(len(files), "query files in", QDIR)

# COMMAND ----------


def statements(text):
    for s in re.split(r";\s*(?:\n|$)", text):
        body = "\n".join(l for l in s.splitlines() if not l.strip().startswith("--")).strip()
        if body:
            yield s


summary = []
for f in files:
    name = os.path.basename(f)[:-4]
    for i, stmt in enumerate(statements(open(f, encoding="utf-8").read()), 1):
        print(f"== {name} #{i}")
        try:
            df = spark.sql(stmt)
            pdf = df.limit(500).toPandas()
            pdf.to_csv(f"{OUT}/{name}_{i}.csv", index=False)
            display(df.limit(500))
            summary.append((name, i, len(pdf), "ok"))
        except Exception as e:  # keep going so one bad query does not hide the others
            msg = str(e).splitlines()[0][:300]
            print("FAILED:", msg)
            summary.append((name, i, 0, "FAILED: " + msg))

# COMMAND ----------

display(spark.createDataFrame(summary, "file string, stmt int, rows int, status string"))
