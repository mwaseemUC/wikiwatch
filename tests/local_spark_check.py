"""Run the WikiWatch Spark logic locally (no Databricks) on a few raw files, to catch bugs before Databricks.

Usage (PySpark 3.5 + Java 17/21 needed):
  python tests/local_spark_check.py --rc <recentchange .jsonl.gz> [...] --pc <page_change .jsonl.gz> [...]

Reads files as text, exactly like Auto Loader's text format, then runs bronze -> silver -> links -> gold
and prints sanity checks. Numbers printed here are for the sample files only.
"""
import argparse
import re
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "databricks"))

from pyspark.sql import SparkSession  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

import wikiwatch_lib as W  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rc", nargs="+", required=True)
    ap.add_argument("--pc", nargs="+", required=True)
    a = ap.parse_args()

    spark = (SparkSession.builder.master("local[4]").appName("wikiwatch-local")
             .config("spark.sql.session.timeZone", "UTC")
             .config("spark.sql.shuffle.partitions", "8")
             .config("spark.ui.enabled", "false").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")

    rc_b = W.bronze_columns(spark.read.text(a.rc))
    pc_b = W.bronze_columns(spark.read.text(a.pc))
    pc = W.parse_page_change(pc_b).cache()
    ed = W.silver_edits(rc_b.dropDuplicates(["event_id"]), pc).cache()

    print("bronze rc rows       :", rc_b.count(), " pc rows:", pc_b.count())
    print("silver_edits rows    :", ed.count())
    print("null event_ts        :", ed.where("event_ts IS NULL").count())
    # the page_change sample only covers part of the recentchange sample; compare on the overlap
    lo, hi = pc.agg(F.min("event_ts"), F.max("event_ts")).first()
    ov = ed.where(F.col("type").isin("edit", "new") & F.col("event_ts").between(lo, hi))
    n_ov = ov.count()
    n_hit = ov.where("has_page_change").count()
    print(f"overlap {lo} .. {hi}: edits {n_ov}, matched to page_change {n_hit} ({100 * n_hit / max(n_ov, 1):.1f}%)")
    m = ov.where("has_page_change")
    print("tag vs comment regex on matched edits (is_revert_comment x tag revert):")
    m.groupBy("is_revert_comment", F.col("revert_method").isNotNull().alias("tag_revert")).count() \
        .orderBy("is_revert_comment", "tag_revert").show()
    print("tag reverts by method (matched edits):")
    m.where("revert_method IS NOT NULL").groupBy("revert_method").count().orderBy(F.desc("count")).show()
    print("tag reverts the regex missed, top wikis:")
    m.where("revert_method IS NOT NULL AND NOT is_revert_comment").groupBy("wiki").count() \
        .orderBy(F.desc("count")).show(8)
    print("regex reverts that are NOT tag reverts, sample comments:")
    m.where("is_revert_comment AND revert_method IS NULL").select("wiki", F.substring("comment", 1, 90).alias("c")) \
        .show(8, truncate=False)

    links = W.revert_links(ed).cache()
    print("revert links:", links.count())
    links.groupBy("reverted_rev_source", "is_self_revert",
                  F.col("reverted_event_id").isNotNull().alias("target_in_sample")).count() \
        .orderBy("reverted_rev_source", "is_self_revert").show()
    links.where("time_to_revert_s IS NOT NULL AND NOT is_self_revert") \
        .select(F.percentile_approx("time_to_revert_s", [0.5, 0.9]).alias("ttr_p50_p90_s")).show()
    bad = links.where("time_to_revert_s < 0").count()
    print("negative time-to-revert links:", bad)

    truth = W.edit_truth(ed, links)
    print("edits was_reverted:", truth.where("was_reverted").count(), "of", truth.count())

    pw = W.add_baseline_and_score(W.page_windows(ed, links))
    print("page windows:", pw.count(), " flagged:", pw.where("is_flagged").count(),
          " edit wars:", pw.where("is_edit_war").count())
    pw.where("is_flagged").orderBy(F.desc("attack_score")) \
        .select("wiki", F.substring("title", 1, 30).alias("title"), "window_start", "edits", "reverts",
                "reverting_users", "anon_edits", "net_bytes_removed", "attack_score", "reasons") \
        .show(10, truncate=60)
    W.wiki_hour(ed).orderBy(F.desc("edits")).show(5)

    # run every Spark SQL file in queries/ against the same tables (as temp views)
    ed.createOrReplaceTempView("silver_edits")
    links.createOrReplaceTempView("silver_revert_links")
    truth.createOrReplaceTempView("edit_truth")
    pw.createOrReplaceTempView("gold_page_window")
    W.stream_page_windows_5m(ed).createOrReplaceTempView("gold_page_window_5m")
    W.wiki_hour(ed).createOrReplaceTempView("gold_wiki_hour")
    qdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "queries")
    for f in sorted(os.listdir(qdir)):
        if not f.endswith(".sql") or "duckdb" in f:
            continue
        text = open(os.path.join(qdir, f), encoding="utf-8").read().replace("workspace.wikiwatch.", "")
        stmts = [s for s in re.split(r";\s*(?:\n|$)", text) if s.strip() and not all(
            ln.strip().startswith("--") or not ln.strip() for ln in s.splitlines())]
        for i, s in enumerate(stmts, 1):
            print(f"== {f} [{i}/{len(stmts)}]")
            spark.sql(s).show(6, truncate=40)
    spark.stop()


if __name__ == "__main__":
    main()
