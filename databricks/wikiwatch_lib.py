"""WikiWatch shared PySpark logic (imported by the Databricks notebooks, unit-tested locally in tests/).

Everything that defines a signal lives here, once:
  * schemas of the two feeds (recentchange, mediawiki.page_change.v1)
  * the comment-regex revert rule (same rule as eda/queries.sql; English-centric fallback)
  * the tag-based revert rule (page_change revision.revert: undo / rollback / manual, language-neutral)
  * anonymous-editor rule, revert linking, self-revert rule
  * page-window aggregation, attack score and its reasons

Revert source priority for one edit:
  1. 'tag'      page_change has the same (wiki, rev_id): revision.revert is the truth (present = revert, absent = not)
  2. 'comment'  no page_change row (before Nov 22, or missing): comment regex; target = revision named in the comment
  3. 'rev_old'  comment regex said revert but named no revision: target = the revision it replaced (rev_old)
"""
from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F
from pyspark.sql import types as T

# ------------------------------------------------------------------ rules (single definitions)
REVERT_REGEX = r"(?i)(undid|reverted edits by|reverted \d+ edits|(^|\W)rv(\W|$)|revert|rollback|undo)"
MULTI_UNDO_REGEX = r"(?i)undid \d+ revisions? from .*?until \[\[Special:Diff/(\d+)"
UNDO_REGEX = r"(?i)undid revision (?:\[\[Special:Diff/)?(\d+)"
IPV4_REGEX = r"^\d{1,3}(\.\d{1,3}){3}$"
IPV6_REGEX = r"^[0-9A-Fa-f:]+$"

# flag rule for a page-window (any one is enough); score ranks the flagged ones
FLAG_MIN_REVERTS = 2
FLAG_MIN_ANON = 3
FLAG_MIN_BYTES_REMOVED = 5000
EDIT_WAR_MIN_REVERTS = 3
EDIT_WAR_MIN_USERS = 2
BASELINE_HOURS = 168  # trailing 7 days for the page's normal activity
BASELINE_FLOOR = 1.0 / 24  # a page with no recent history counts as 1 edit per day (keeps new pages from exploding)
# The board is for Wikipedia language editions (enwiki, dewiki, ...). Database names ending in "wiki" also cover
# non-Wikipedia projects; these are excluded (sandboxes, Wikidata items, Wikifunctions objects, Commons files, ...).
WIKIPEDIA_REGEX = r"^[a-z_]+wiki$"
NON_WIKIPEDIA = ["commonswiki", "wikidatawiki", "wikifunctionswiki", "metawiki", "mediawikiwiki", "specieswiki",
                 "testwiki", "test2wiki", "testwikidatawiki", "testcommonswiki", "incubatorwiki", "sourceswiki",
                 "foundationwiki", "outreachwiki", "loginwiki", "wikimaniawiki", "votewiki", "apiportalwiki"]


def is_wikipedia(wiki_col="wiki"):
    w = F.col(wiki_col) if isinstance(wiki_col, str) else wiki_col
    return F.coalesce(w.rlike(WIKIPEDIA_REGEX) & ~w.isin(NON_WIKIPEDIA), F.lit(False))

# ------------------------------------------------------------------ schemas
RC_SCHEMA = T.StructType([
    T.StructField("meta", T.StructType([
        T.StructField("id", T.StringType()), T.StructField("dt", T.StringType()),
        T.StructField("domain", T.StringType()), T.StructField("topic", T.StringType()),
    ])),
    T.StructField("_ingested_at", T.DoubleType()),
    T.StructField("type", T.StringType()),
    T.StructField("namespace", T.LongType()),
    T.StructField("title", T.StringType()),
    T.StructField("comment", T.StringType()),
    T.StructField("user", T.StringType()),
    T.StructField("bot", T.BooleanType()),
    T.StructField("minor", T.BooleanType()),
    T.StructField("patrolled", T.BooleanType()),
    T.StructField("length", T.StructType([T.StructField("old", T.LongType()), T.StructField("new", T.LongType())])),
    T.StructField("revision", T.StructType([T.StructField("old", T.LongType()), T.StructField("new", T.LongType())])),
    T.StructField("server_name", T.StringType()),
    T.StructField("wiki", T.StringType()),
    T.StructField("log_type", T.StringType()),
    T.StructField("log_action", T.StringType()),
])

_EDITOR = T.StructType([
    T.StructField("user_text", T.StringType()), T.StructField("user_id", T.LongType()),
    T.StructField("is_temp", T.BooleanType()), T.StructField("is_bot", T.BooleanType()),
    T.StructField("edit_count", T.LongType()), T.StructField("registration_dt", T.StringType()),
    T.StructField("groups", T.ArrayType(T.StringType())),
])

PC_SCHEMA = T.StructType([
    T.StructField("meta", T.StructType([
        T.StructField("id", T.StringType()), T.StructField("dt", T.StringType()),
        T.StructField("domain", T.StringType()), T.StructField("topic", T.StringType()),
    ])),
    T.StructField("_ingested_at", T.DoubleType()),
    T.StructField("dt", T.StringType()),
    T.StructField("wiki_id", T.StringType()),
    T.StructField("page_change_kind", T.StringType()),
    T.StructField("page", T.StructType([
        T.StructField("page_id", T.LongType()), T.StructField("page_title", T.StringType()),
        T.StructField("namespace_id", T.LongType()),
    ])),
    T.StructField("performer", _EDITOR),
    T.StructField("revision", T.StructType([
        T.StructField("rev_id", T.LongType()), T.StructField("rev_parent_id", T.LongType()),
        T.StructField("rev_dt", T.StringType()), T.StructField("rev_size", T.LongType()),
        T.StructField("comment", T.StringType()), T.StructField("is_minor_edit", T.BooleanType()),
        T.StructField("revert", T.StructType([
            T.StructField("method", T.StringType()), T.StructField("is_exact", T.BooleanType()),
            T.StructField("rev_original_id", T.LongType()),
            T.StructField("rev_reverted_oldest_id", T.LongType()),
            T.StructField("rev_reverted_newest_id", T.LongType()),
        ])),
    ])),
    T.StructField("prior_state", T.StructType([
        T.StructField("revision", T.StructType([
            T.StructField("rev_id", T.LongType()), T.StructField("rev_size", T.LongType()),
            T.StructField("editor", _EDITOR),
        ])),
    ])),
])


def to_ts(col):
    """ISO-8601 'YYYY-MM-DDTHH:MM:SS[.fff]Z' -> TIMESTAMP (UTC)."""
    return F.to_timestamp(F.regexp_replace(col, "Z$", ""), "yyyy-MM-dd'T'HH:mm:ss[.SSSSSS][.SSS]")


# ------------------------------------------------------------------ bronze -> silver
def bronze_columns(df_text: DataFrame) -> DataFrame:
    """Auto Loader text rows (column `value` = one raw JSON line) -> bronze row. Raw JSON is kept untouched."""
    return (df_text
            .select(
                F.get_json_object("value", "$.meta.id").alias("event_id"),
                F.get_json_object("value", "$.meta.dt").alias("event_dt"),
                F.get_json_object("value", "$.meta.domain").alias("_domain"),
                F.col("value").alias("raw"),
                F.col("_metadata.file_path").alias("_source_file") if "_metadata" in df_text.columns
                else F.lit(None).cast("string").alias("_source_file"),
                F.current_timestamp().alias("_loaded_at"))
            .where(F.col("event_id").isNotNull() & (F.coalesce(F.col("_domain"), F.lit("")) != "canary"))
            .drop("_domain")
            .withColumn("event_date", F.to_date(F.substring("event_dt", 1, 10))))


def parse_recentchange(bronze: DataFrame) -> DataFrame:
    """bronze_events -> typed recentchange columns + comment-regex revert fields (no tag info yet)."""
    e = F.from_json("raw", RC_SCHEMA).alias("e")
    df = bronze.select("event_id", "_source_file", e)
    user = F.col("e.user")
    is_ip = user.isNotNull() & (user.rlike(IPV4_REGEX) | (user.contains(":") & user.rlike(IPV6_REGEX)))
    is_temp = F.coalesce(user.startswith("~"), F.lit(False))
    comment = F.col("e.comment")
    comment_rev = F.coalesce(
        F.nullif(F.regexp_extract(comment, MULTI_UNDO_REGEX, 1), F.lit("")).cast("long"),
        F.nullif(F.regexp_extract(comment, UNDO_REGEX, 1), F.lit("")).cast("long"))
    return df.select(
        "event_id",
        to_ts(F.col("e.meta.dt")).alias("event_ts"),
        F.to_date(F.substring(F.col("e.meta.dt"), 1, 10)).alias("event_date"),
        F.timestamp_seconds(F.col("e._ingested_at")).alias("ingested_at"),
        F.col("e.wiki").alias("wiki"),
        is_wikipedia(F.col("e.wiki")).alias("is_wikipedia"),
        F.col("e.server_name").alias("server_name"),
        F.col("e.type").alias("type"),
        F.col("e.namespace").alias("namespace"),
        F.col("e.title").alias("title"),
        user.alias("user"),
        F.coalesce(F.col("e.bot"), F.lit(False)).alias("is_bot"),
        F.col("e.minor").alias("minor"),
        F.col("e.patrolled").alias("patrolled"),
        comment.alias("comment"),
        F.col("e.length.old").alias("length_old"),
        F.col("e.length.new").alias("length_new"),
        (F.col("e.length.new") - F.col("e.length.old")).alias("byte_delta"),
        F.col("e.revision.old").alias("rev_old"),
        F.col("e.revision.new").alias("rev_new"),
        F.col("e.log_type").alias("log_type"),
        F.col("e.log_action").alias("log_action"),
        F.coalesce(is_ip, F.lit(False)).alias("is_anon_ip"),
        is_temp.alias("is_anon_temp"),
        (F.coalesce(is_ip, F.lit(False)) | is_temp).alias("is_anon"),
        F.coalesce((F.col("e.type") == "edit") & comment.rlike(REVERT_REGEX), F.lit(False)).alias("is_revert_comment"),
        comment_rev.alias("comment_rev_id"),
        "_source_file",
    )


def parse_page_change(bronze: DataFrame) -> DataFrame:
    """bronze_page_change -> silver_page_change (one row per page_change event)."""
    e = F.from_json("raw", PC_SCHEMA).alias("e")
    df = bronze.select("event_id", e)
    rv = F.col("e.revision.revert")
    return df.select(
        "event_id",
        to_ts(F.col("e.meta.dt")).alias("event_ts"),
        F.to_date(F.substring(F.col("e.meta.dt"), 1, 10)).alias("event_date"),
        F.col("e.wiki_id").alias("wiki"),
        F.col("e.page_change_kind").alias("kind"),
        F.col("e.page.page_id").alias("page_id"),
        F.col("e.page.page_title").alias("page_title"),
        F.col("e.page.namespace_id").alias("namespace"),
        F.col("e.revision.rev_id").alias("rev_id"),
        F.col("e.revision.rev_parent_id").alias("rev_parent_id"),
        F.col("e.revision.rev_size").alias("rev_size"),
        F.col("e.performer.user_text").alias("user"),
        F.col("e.performer.is_temp").alias("is_temp"),
        F.col("e.performer.is_bot").alias("is_bot"),
        F.col("e.performer.edit_count").alias("editor_edit_count"),
        to_ts(F.col("e.performer.registration_dt")).alias("editor_registered_ts"),
        F.col("e.performer.groups").alias("editor_groups"),
        rv.method.alias("revert_method"),
        rv.is_exact.alias("revert_is_exact"),
        rv.rev_original_id.alias("revert_to_rev_id"),
        rv.rev_reverted_oldest_id.alias("reverted_oldest_id"),
        rv.rev_reverted_newest_id.alias("reverted_newest_id"),
        F.col("e.prior_state.revision.rev_id").alias("prior_rev_id"),
        F.col("e.prior_state.revision.editor.user_text").alias("prior_user"),
    )


PC_JOIN_COLS = ["wiki", "rev_id", "page_id", "editor_edit_count", "editor_registered_ts", "revert_method",
                "revert_is_exact", "reverted_oldest_id", "reverted_newest_id", "prior_rev_id", "prior_user"]


def attach_tags(edits: DataFrame, pc: DataFrame) -> DataFrame:
    """Add language-neutral revert info to recentchange edits and pick the final revert fields.

    edits: parse_recentchange output. pc: silver_page_change (only kind edit/create rows matter).
    Output adds page_id, editor_edit_count, editor_registered_ts, has_page_change, revert_method,
    is_revert, reverted_rev_id, reverted_oldest_id, reverted_rev_source, prior_user.
    """
    p = (pc.where(F.col("rev_id").isNotNull())
         .select(*PC_JOIN_COLS)
         .dropDuplicates(["wiki", "rev_id"])
         .withColumnRenamed("rev_id", "_pc_rev_id")
         .withColumnRenamed("wiki", "_pc_wiki"))
    j = edits.join(p, (edits.wiki == p._pc_wiki) & (edits.rev_new == p._pc_rev_id)
                   & edits.type.isin("edit", "new"), "left")
    has_pc = p._pc_rev_id.isNotNull()
    is_revert = F.when(has_pc, F.col("revert_method").isNotNull()).otherwise(F.col("is_revert_comment"))
    rev_id = (F.when(has_pc & F.col("revert_method").isNotNull(), F.col("reverted_newest_id"))
              .when(~has_pc & F.col("is_revert_comment"), F.coalesce(F.col("comment_rev_id"), F.col("rev_old"))))
    source = (F.when(has_pc & F.col("revert_method").isNotNull(), F.lit("tag"))
              .when(~has_pc & F.col("is_revert_comment") & F.col("comment_rev_id").isNotNull(), F.lit("comment"))
              .when(~has_pc & F.col("is_revert_comment") & F.col("rev_old").isNotNull(), F.lit("rev_old")))
    return (j.withColumn("has_page_change", has_pc)
            .withColumn("is_revert", is_revert)
            .withColumn("reverted_rev_id", rev_id)
            .withColumn("reverted_oldest_id",
                        F.when(has_pc & F.col("revert_method").isNotNull(), F.col("reverted_oldest_id"))
                        .otherwise(rev_id))
            .withColumn("reverted_rev_source", source)
            .drop("_pc_wiki", "_pc_rev_id", "reverted_newest_id", "prior_rev_id"))


SILVER_EDIT_COLS = [
    "event_id", "event_ts", "event_date", "ingested_at", "wiki", "is_wikipedia", "server_name", "type", "namespace", "title",
    "page_id", "user", "is_bot", "minor", "patrolled", "comment", "length_old", "length_new", "byte_delta",
    "rev_old", "rev_new", "log_type", "log_action", "is_anon_ip", "is_anon_temp", "is_anon",
    "editor_edit_count", "editor_registered_ts", "has_page_change", "is_revert_comment", "comment_rev_id",
    "is_revert", "revert_method", "reverted_rev_id", "reverted_oldest_id", "reverted_rev_source", "prior_user",
    "_source_file",
]


def silver_edits(bronze: DataFrame, pc: DataFrame) -> DataFrame:
    return attach_tags(parse_recentchange(bronze), pc).select(*SILVER_EDIT_COLS)


# ------------------------------------------------------------------ revert links
def revert_links(edits: DataFrame) -> DataFrame:
    """One row per (revert edit, reverted edit).

    Tag reverts undo a revision RANGE on one page: every edit on the same (wiki, page_id) with
    reverted_oldest_id <= rev_new <= reverted_rev_id is linked. Comment / rev_old reverts link one revision.
    Reverted edits older than the collected window still get a row (target columns NULL).
    is_self_revert: reverting user = reverted edit's user (or, when the target is not collected,
    = prior_user from page_change, the author of the revision the revert replaced).
    """
    r = (edits.where(F.col("is_revert") & F.col("reverted_rev_id").isNotNull())
         .select(F.col("event_id").alias("revert_event_id"), F.col("wiki"), F.col("title"),
                 F.col("event_ts").alias("revert_ts"),
                 F.col("user").alias("revert_user"), F.col("is_bot").alias("revert_is_bot"),
                 F.col("rev_new").alias("revert_rev_id"), "revert_method", "reverted_rev_source",
                 F.coalesce("reverted_oldest_id", "reverted_rev_id").alias("lo"),
                 F.col("reverted_rev_id").alias("hi"), "prior_user"))
    t = (edits.where(F.col("type").isin("edit", "new") & F.col("rev_new").isNotNull())
         .select(F.col("wiki").alias("t_wiki"), F.col("title").alias("t_title"),
                 F.col("rev_new").alias("t_rev"), F.col("event_id").alias("reverted_event_id"),
                 F.col("event_ts").alias("reverted_ts"), F.col("user").alias("reverted_user"),
                 F.col("is_anon").alias("reverted_is_anon"), F.col("is_bot").alias("reverted_is_bot"),
                 F.col("byte_delta").alias("reverted_byte_delta"))
         .dropDuplicates(["t_wiki", "t_rev"]))
    # Equi-join on (wiki, title) so Spark can hash-join 64M rows; the revision range does the rest.
    # (recentchange has no page_id, and a page moved between the edit and its revert would not link: rare.)
    cond = ((r.wiki == t.t_wiki) & (r.title == t.t_title)
            & (t.t_rev >= r.lo) & (t.t_rev <= r.hi) & (t.t_rev < r.revert_rev_id))
    linked = r.join(t, cond, "left")
    # a range revert whose targets are all outside the window still records its newest target
    linked = linked.withColumn("reverted_rev_id", F.coalesce(F.col("t_rev"), F.col("hi")))
    linked = linked.withColumn("_rank", F.row_number().over(
        Window.partitionBy("revert_event_id", "reverted_rev_id").orderBy(F.col("t_rev").desc_nulls_last())))
    linked = linked.where("_rank = 1")
    self_rev = F.when(F.col("reverted_user").isNotNull(), F.col("revert_user") == F.col("reverted_user")) \
        .when((F.col("reverted_rev_id") == F.col("hi")) & F.col("prior_user").isNotNull(),
              F.col("revert_user") == F.col("prior_user")) \
        .otherwise(F.lit(False))
    return linked.select(
        "revert_event_id", "wiki", "title", "revert_ts", "revert_user", "revert_is_bot", "revert_rev_id",
        F.coalesce("revert_method", F.lit("comment_regex")).alias("revert_method"), "reverted_rev_source",
        "reverted_rev_id", "reverted_event_id", "reverted_ts", "reverted_user", "reverted_is_anon",
        "reverted_is_bot", "reverted_byte_delta",
        (F.unix_timestamp("revert_ts") - F.unix_timestamp("reverted_ts")).alias("time_to_revert_s"),
        F.coalesce(self_rev, F.lit(False)).alias("is_self_revert"),
        F.to_date("revert_ts").alias("revert_date"))


def edit_truth(edits: DataFrame, links: DataFrame) -> DataFrame:
    """Ground truth per edit: was_reverted (by someone else) and how fast."""
    hit = (links.where(~F.col("is_self_revert") & F.col("reverted_event_id").isNotNull())
           .groupBy("reverted_event_id")
           .agg(F.min("time_to_revert_s").alias("time_to_revert_s"),
                F.first("revert_method").alias("reverted_by_method")))
    return (edits.where(F.col("type").isin("edit", "new"))
            .select("event_id", "wiki", "rev_new", "event_ts")
            .join(hit, F.col("event_id") == hit.reverted_event_id, "left")
            .select("event_id", "wiki", "rev_new", "event_ts",
                    F.col("reverted_event_id").isNotNull().alias("was_reverted"),
                    "time_to_revert_s", "reverted_by_method"))


# ------------------------------------------------------------------ gold
def page_windows(edits: DataFrame, links: DataFrame, window: str = "1 hour") -> DataFrame:
    """Batch page-window signals. reverts = revert edits in the window that are not self-reverts."""
    self_ids = (links.where("is_self_revert").select(F.col("revert_event_id").alias("_sid")).distinct())
    e = (edits.where(F.col("type").isin("edit", "new"))
         .join(self_ids, F.col("event_id") == F.col("_sid"), "left")
         .withColumn("_self", F.col("_sid").isNotNull())
         .withColumn("_rv", F.col("is_revert") & ~F.col("_self")))
    g = (e.groupBy("wiki", "title", F.window("event_ts", window).alias("w"))
         .agg(F.count("*").alias("edits"),
              F.sum(F.col("_rv").cast("int")).alias("reverts"),
              F.sum(F.col("_self").cast("int")).alias("self_reverts"),
              F.countDistinct("user").alias("distinct_users"),
              F.countDistinct(F.when(F.col("_rv"), F.col("user"))).alias("reverting_users"),
              F.sum(F.col("is_anon").cast("int")).alias("anon_edits"),
              F.sum(F.col("is_bot").cast("int")).alias("bot_edits"),
              (-F.sum(F.coalesce("byte_delta", F.lit(0)))).cast("long").alias("net_bytes_removed"),
              F.max("namespace").alias("namespace"),
              F.max("page_id").alias("page_id"),
              F.max("server_name").alias("server_name"))
         .select("wiki", is_wikipedia("wiki").alias("is_wikipedia"), "title", "page_id", "namespace", "server_name",
                 F.col("w.start").alias("window_start"), F.col("w.end").alias("window_end"),
                 "edits", "reverts", "self_reverts", "distinct_users", "reverting_users", "anon_edits",
                 "bot_edits", "net_bytes_removed"))
    return g


def add_baseline_and_score(pw: DataFrame) -> DataFrame:
    """Burst vs the page's own trailing 7-day hourly average, attack score, flag and reasons.

    attack_score = 3*reverts + anon_edits + max(reverting_users - 1, 0)*2
                   + 2*log10(1 + max(net_bytes_removed, 0)) + min(burst_ratio, 10)
    burst_ratio = edits / max(avg edits per hour on this page over the previous 168 hours, 1/24)
    """
    hour_no = (F.unix_timestamp("window_start") / 3600).cast("long")
    w = (Window.partitionBy("wiki", "title").orderBy(hour_no).rangeBetween(-BASELINE_HOURS, -1))
    pw = pw.withColumn("baseline_edits_per_hour", F.coalesce(F.sum("edits").over(w), F.lit(0)) / BASELINE_HOURS)
    pw = pw.withColumn("burst_ratio",
                       F.round(F.col("edits") / F.greatest(F.col("baseline_edits_per_hour"), F.lit(BASELINE_FLOOR)), 2))
    score = (3 * F.col("reverts") + F.col("anon_edits") + 2 * F.greatest(F.col("reverting_users") - 1, F.lit(0))
             + 2 * F.log10(1 + F.greatest(F.col("net_bytes_removed"), F.lit(0)))
             + F.least(F.col("burst_ratio"), F.lit(10.0)))
    is_war = (F.col("reverts") >= EDIT_WAR_MIN_REVERTS) & (F.col("reverting_users") >= EDIT_WAR_MIN_USERS)
    flagged = ((F.col("reverts") >= FLAG_MIN_REVERTS) | (F.col("anon_edits") >= FLAG_MIN_ANON)
               | (F.col("net_bytes_removed") >= FLAG_MIN_BYTES_REMOVED))
    reasons = F.array_compact(F.array(
        F.when(is_war, F.format_string("edit war: %d reverts by %d users", "reverts", "reverting_users")),
        F.when(~is_war & (F.col("reverts") >= 1), F.format_string("%d revert(s)", "reverts")),
        F.when(F.col("anon_edits") >= 1, F.format_string("%d temporary-account edit(s)", "anon_edits")),
        F.when(F.col("net_bytes_removed") >= 1000, F.format_string("%d bytes removed", "net_bytes_removed")),
        F.when((F.col("burst_ratio") >= 5) & (F.col("edits") >= 3) & (F.col("baseline_edits_per_hour") >= BASELINE_FLOOR),
               F.format_string("%.0fx its usual hourly activity", "burst_ratio")),
    ))
    return (pw.withColumn("attack_score", F.round(score, 2))
            .withColumn("is_edit_war", is_war)
            .withColumn("is_flagged", flagged)
            .withColumn("reasons", reasons))


def wiki_hour(edits: DataFrame) -> DataFrame:
    """The 'ask it twice' metric: edits (type = 'edit') per wiki per UTC hour."""
    return (edits.where(F.col("type") == "edit")
            .groupBy("wiki", F.date_trunc("hour", "event_ts").alias("hour"))
            .agg(F.count("*").alias("edits"),
                 F.sum(F.col("is_bot").cast("int")).alias("bot_edits"),
                 F.sum(F.col("is_anon").cast("int")).alias("anon_edits"),
                 F.sum(F.col("is_revert").cast("int")).alias("revert_edits")))


def stream_page_windows_5m(edits_stream: DataFrame, watermark: str = "15 minutes") -> DataFrame:
    """Structured Streaming version (5-minute tumbling windows, watermark, append mode).

    Streaming aggregations cannot count exact distinct values, so distinct users is approximate here; the batch
    1-hour table has the exact count. Self-reverts are not known at stream time, so reverts here include them.
    """
    e = edits_stream.where(F.col("type").isin("edit", "new")).withWatermark("event_ts", watermark)
    return (e.groupBy("wiki", "title", F.window("event_ts", "5 minutes").alias("w"))
            .agg(F.count("*").alias("edits"),
                 F.sum(F.col("is_revert").cast("int")).alias("reverts_incl_self"),
                 F.approx_count_distinct("user").alias("approx_distinct_users"),
                 F.sum(F.col("is_anon").cast("int")).alias("anon_edits"),
                 (-F.sum(F.coalesce("byte_delta", F.lit(0)))).cast("long").alias("net_bytes_removed"))
            .select("wiki", is_wikipedia("wiki").alias("is_wikipedia"), "title",
                    F.col("w.start").alias("window_start"), F.col("w.end").alias("window_end"),
                    "edits", "reverts_incl_self", "approx_distinct_users", "anon_edits", "net_bytes_removed"))
