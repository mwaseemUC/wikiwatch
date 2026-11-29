-- WikiWatch EDA queries (DuckDB). Single source of truth: eda/run_eda.py reads this file and runs each block by name.
-- Block format: "-- name:", "-- title:", optional "-- note:", then one SQL statement ending in ";".
-- ${raw_glob}, ${raw_parquet}, ${events_parquet} are filled in by run_eda.py. Every other query reads the view `events`
-- (= staging\events.parquet, deduped on event_id).
-- Definitions used below:
--   human edit  = type = 'edit' AND NOT bot
--   revert edit = is_revert (comment regex defined ONCE in stage_raw; English-centric, type = 'edit' only)
--   reverted edit = reverted_rev_id (comment's revision, else the revert's rev_old; see stage_dedup)
--   self-revert = is_self_revert; excluded from page-window attack signals and the time-to-revert chart
--   page        = (wiki, title). The recentchange feed carries no page_id for edits, so page_id is NULL (see nulls_per_column).

-- name: stage_raw
-- title: Staging step 1: typed table with flags (not yet deduped)
-- note: The revert regex and anon rules are defined here and nowhere else. Revert detection is English-centric.
COPY (
  SELECT
    meta.id AS event_id,
    TRY_CAST(replace(rtrim(meta.dt, 'Z'), 'T', ' ') AS TIMESTAMP) AS event_ts,
    epoch_ms(CAST(round(_ingested_at * 1000) AS BIGINT)) AS ingested_at,
    wiki,
    server_name,
    type,
    namespace,
    title,
    page_id,
    "user" AS "user",
    COALESCE(bot, false) AS bot,
    minor,
    patrolled,
    comment,
    "length"."old" AS length_old,
    "length"."new" AS length_new,
    "length"."new" - "length"."old" AS byte_delta,
    "revision"."old" AS rev_old,
    "revision"."new" AS rev_new,
    log_type,
    log_action,
    COALESCE("user" IS NOT NULL AND (
        regexp_matches("user", '^\d{1,3}(\.\d{1,3}){3}$')
        OR ("user" LIKE '%:%' AND regexp_matches("user", '^[0-9A-Fa-f:]+$'))
    ), false) AS is_anon_ip,
    COALESCE("user" LIKE '~%', false) AS is_anon_temp,
    COALESCE("user" IS NOT NULL AND (
        regexp_matches("user", '^\d{1,3}(\.\d{1,3}){3}$')
        OR ("user" LIKE '%:%' AND regexp_matches("user", '^[0-9A-Fa-f:]+$'))
        OR "user" LIKE '~%'
    ), false) AS is_anon,
    -- "undid" (not just "undid revision") so multi-undo comments ("Undid 2 revisions from ...") count too.
    COALESCE(type = 'edit' AND regexp_matches(comment,
        '(?i)(undid|reverted edits by|reverted \d+ edits|(^|\W)rv(\W|$)|revert|rollback|undo)'), false) AS is_revert,
    -- Revision named in the comment (intermediate; stage_dedup turns it into reverted_rev_id).
    -- Current enwiki format: "Undid revision [[Special:Diff/N|N]] by ..." (older: "Undid revision N by ...").
    -- Multi-undo: "Undid 2 revisions from [[Special:Diff/A|A]] until [[Special:Diff/B|B]]" -> B, the latest one undone.
    COALESCE(
      TRY_CAST(NULLIF(regexp_extract(comment, '(?i)undid \d+ revisions? from .*?until \[\[Special:Diff/(\d+)', 1), '') AS BIGINT),
      TRY_CAST(NULLIF(regexp_extract(comment, '(?i)undid revision (?:\[\[Special:Diff/)?(\d+)', 1), '') AS BIGINT)
    ) AS comment_rev_id
  FROM read_json('${raw_glob}',
    format = 'newline_delimited',
    hive_partitioning = false,
    ignore_errors = true,
    columns = {
      'meta': 'STRUCT(id VARCHAR, dt VARCHAR, domain VARCHAR)',
      '_ingested_at': 'DOUBLE',
      'wiki': 'VARCHAR',
      'server_name': 'VARCHAR',
      'type': 'VARCHAR',
      'namespace': 'BIGINT',
      'title': 'VARCHAR',
      'page_id': 'BIGINT',
      'user': 'VARCHAR',
      'bot': 'BOOLEAN',
      'minor': 'BOOLEAN',
      'patrolled': 'BOOLEAN',
      'comment': 'VARCHAR',
      'length': 'STRUCT(old BIGINT, new BIGINT)',
      'revision': 'STRUCT(old BIGINT, new BIGINT)',
      'log_type': 'VARCHAR',
      'log_action': 'VARCHAR'
    })
  WHERE COALESCE(meta.domain, '') <> 'canary'
) TO '${raw_parquet}' (FORMAT parquet, COMPRESSION zstd);

-- name: stage_dedup
-- title: Staging step 2: dedupe on event_id, link each revert to the edit it undid, flag self-reverts
-- note: reverted_rev_id = the revision named in the comment if any, else the revert's rev_old (the revision it replaced,
--       i.e. the most recent edit undone; works for rollback and tools in any language). reverted_rev_source says which.
--       is_self_revert = the reverting user also made the reverted edit (only knowable when that edit is in the window).
COPY (
  WITH d AS (
    SELECT * FROM read_parquet('${raw_parquet}')
    QUALIFY row_number() OVER (PARTITION BY event_id ORDER BY ingested_at) = 1
  ),
  r AS (
    SELECT * EXCLUDE (comment_rev_id),
      CASE WHEN is_revert THEN COALESCE(comment_rev_id, rev_old) END AS reverted_rev_id,
      CASE WHEN NOT is_revert THEN NULL
           WHEN comment_rev_id IS NOT NULL THEN 'comment'
           WHEN rev_old IS NOT NULL THEN 'rev_old' END AS reverted_rev_source
    FROM d
  ),
  t AS (
    SELECT wiki, rev_new, min("user") AS target_user FROM r
    WHERE type IN ('edit', 'new') AND rev_new IS NOT NULL GROUP BY 1, 2
  )
  SELECT r.*, COALESCE(r.is_revert AND r."user" = t.target_user, false) AS is_self_revert
  FROM r LEFT JOIN t ON r.wiki = t.wiki AND r.reverted_rev_id = t.rev_new
) TO '${events_parquet}' (FORMAT parquet, COMPRESSION zstd);

-- name: revert_link_sources
-- title: How each revert was linked to the edit it undid
SELECT COALESCE(reverted_rev_source, 'no link') AS reverted_rev_source, count(*) AS revert_events,
  round(100.0 * count(*) / sum(count(*)) OVER (), 3) AS pct
FROM events WHERE is_revert GROUP BY 1 ORDER BY 2 DESC;

-- name: self_revert_stats
-- title: Self-reverts (user undoing their own edit)
-- note: Excluded from the page-window revert counts and the edit-war rule below. Counted only when the reverted edit is inside the window.
SELECT count(*) FILTER (WHERE is_revert) AS revert_events,
  count(*) FILTER (WHERE is_self_revert) AS self_reverts,
  round(100.0 * count(*) FILTER (WHERE is_self_revert) / count(*) FILTER (WHERE is_revert), 3) AS self_revert_pct,
  count(*) FILTER (WHERE is_self_revert AND wiki = 'enwiki') AS enwiki_self_reverts
FROM events;

-- name: dup_stats
-- title: Duplicates removed by the dedupe
WITH a AS (SELECT count(*) AS rows_read FROM read_parquet('${raw_parquet}')),
b AS (SELECT count(*) AS rows_after_dedup FROM read_parquet('${events_parquet}'))
SELECT rows_read, rows_after_dedup, rows_read - rows_after_dedup AS duplicates FROM a, b;

-- name: shape
-- title: Shape: rows, date range, rate, distinct counts
-- note: events_per_sec = rows / (last event_ts - first event_ts). Distinct pages = distinct (wiki, title).
SELECT
  count(*) AS rows,
  min(event_ts) AS first_event_ts,
  max(event_ts) AS last_event_ts,
  epoch(max(event_ts)) - epoch(min(event_ts)) AS span_seconds,
  count(*) / (epoch(max(event_ts)) - epoch(min(event_ts))) AS events_per_sec,
  count(DISTINCT wiki) AS distinct_wikis,
  count(DISTINCT (wiki, title)) AS distinct_pages,
  count(DISTINCT "user") AS distinct_users
FROM events;

-- name: by_hour_of_day
-- title: Events per second by hour of day (UTC)
-- note: Average over all full hours observed; the first and last (partial) hour buckets are excluded.
WITH h AS (SELECT date_trunc('hour', event_ts) AS hr, count(*) AS n FROM events GROUP BY 1),
b AS (SELECT * FROM h WHERE hr > (SELECT min(hr) FROM h) AND hr < (SELECT max(hr) FROM h))
SELECT hour(hr) AS hour_utc, count(*) AS hours_observed, CAST(sum(n) AS BIGINT) AS events, sum(n) / (3600.0 * count(*)) AS events_per_sec
FROM b GROUP BY 1 ORDER BY 1;

-- name: empty_hours
-- title: Event-hours with zero events between first and last event
WITH h AS (SELECT date_trunc('hour', event_ts) AS hr, count(*) AS n FROM events GROUP BY 1),
rng AS (SELECT min(hr) AS lo, max(hr) AS hi FROM h),
allh AS (SELECT unnest(generate_series(lo, hi, INTERVAL 1 HOUR)) AS hr FROM rng)
SELECT allh.hr AS empty_hour FROM allh LEFT JOIN h USING (hr) WHERE h.n IS NULL ORDER BY 1;

-- name: nulls_per_column
-- title: Nulls per column
WITH n AS (
  SELECT
    count(*) - count(event_id) AS event_id,
    count(*) - count(event_ts) AS event_ts,
    count(*) - count(ingested_at) AS ingested_at,
    count(*) - count(wiki) AS wiki,
    count(*) - count(server_name) AS server_name,
    count(*) - count(type) AS type,
    count(*) - count(namespace) AS namespace,
    count(*) - count(title) AS title,
    count(*) - count(page_id) AS page_id,
    count(*) - count("user") AS "user",
    count(*) - count(bot) AS bot,
    count(*) - count(minor) AS minor,
    count(*) - count(patrolled) AS patrolled,
    count(*) - count(comment) AS comment,
    count(*) - count(length_old) AS length_old,
    count(*) - count(length_new) AS length_new,
    count(*) - count(byte_delta) AS byte_delta,
    count(*) - count(rev_old) AS rev_old,
    count(*) - count(rev_new) AS rev_new,
    count(*) - count(log_type) AS log_type,
    count(*) - count(log_action) AS log_action,
    count(*) - count(reverted_rev_id) AS reverted_rev_id
  FROM events
)
SELECT column_name, null_count, round(100.0 * null_count / (SELECT count(*) FROM events), 3) AS null_pct
FROM n UNPIVOT (null_count FOR column_name IN (event_id, event_ts, ingested_at, wiki, server_name, type, namespace, title, page_id, "user", bot, minor, patrolled, comment, length_old, length_new, byte_delta, rev_old, rev_new, log_type, log_action, reverted_rev_id))
ORDER BY null_count DESC, column_name;

-- name: event_types
-- title: Event types
SELECT type, count(*) AS events, round(100.0 * count(*) / sum(count(*)) OVER (), 3) AS pct
FROM events GROUP BY 1 ORDER BY 2 DESC;

-- name: top_wikis
-- title: Top 15 wikis by events
SELECT wiki, count(*) AS events, round(100.0 * count(*) / (SELECT count(*) FROM events), 3) AS pct_of_all
FROM events GROUP BY 1 ORDER BY 2 DESC LIMIT 15;

-- name: bot_human_overall
-- title: Bot vs human, all events
SELECT CASE WHEN bot THEN 'bot' ELSE 'human' END AS actor, count(*) AS events,
  round(100.0 * count(*) / sum(count(*)) OVER (), 3) AS pct
FROM events GROUP BY 1 ORDER BY 2 DESC;

-- name: bot_human_top_wikis
-- title: Bot vs human, top 15 wikis (all events)
WITH top AS (SELECT wiki FROM events GROUP BY 1 ORDER BY count(*) DESC LIMIT 15)
SELECT wiki, count(*) AS events, count(*) FILTER (WHERE bot) AS bot_events,
  count(*) FILTER (WHERE NOT bot) AS human_events,
  round(100.0 * count(*) FILTER (WHERE bot) / count(*), 2) AS bot_pct
FROM events WHERE wiki IN (SELECT wiki FROM top) GROUP BY 1 ORDER BY 2 DESC;

-- name: namespaces
-- title: Namespaces (top 15 by events; all event types)
SELECT namespace, count(*) AS events, round(100.0 * count(*) / (SELECT count(*) FROM events), 3) AS pct
FROM events GROUP BY 1 ORDER BY 2 DESC LIMIT 15;

-- name: anon_breakdown
-- title: Anonymous vs registered among human edits
-- note: IP = IPv4 or IPv6 username; temporary = username starts with "~". is_anon = IP or temporary.
SELECT CASE WHEN is_anon_ip THEN 'anonymous (IP address)' WHEN is_anon_temp THEN 'anonymous (temporary account)'
            ELSE 'registered' END AS user_kind,
  count(*) AS human_edits, round(100.0 * count(*) / sum(count(*)) OVER (), 3) AS pct
FROM events WHERE type = 'edit' AND NOT bot GROUP BY 1 ORDER BY 2 DESC;

-- name: byte_hist
-- title: byte_delta histogram data (log10 buckets of |byte_delta|, 5 buckets per decade)
-- note: Edits with byte_delta = 0 are excluded from this histogram.
SELECT CASE WHEN byte_delta > 0 THEN 'added' ELSE 'removed' END AS direction,
  floor(log10(abs(byte_delta)) * 5) / 5 AS log10_abs_bucket, count(*) AS edits
FROM events WHERE type = 'edit' AND byte_delta IS NOT NULL AND byte_delta <> 0
GROUP BY 1, 2 ORDER BY 1, 2;

-- name: byte_zero
-- title: Edits with byte_delta = 0 and edits with unknown byte_delta
SELECT count(*) FILTER (WHERE byte_delta = 0) AS zero_delta_edits,
  count(*) FILTER (WHERE byte_delta IS NULL) AS null_delta_edits, count(*) AS edits
FROM events WHERE type = 'edit';

-- name: top_deletions
-- title: 10 largest deletions (edits)
SELECT event_ts, wiki, title, "user", byte_delta, left(comment, 100) AS comment
FROM events WHERE type = 'edit' AND byte_delta IS NOT NULL ORDER BY byte_delta ASC LIMIT 10;

-- name: top_additions
-- title: 10 largest additions (edits)
SELECT event_ts, wiki, title, "user", byte_delta, left(comment, 100) AS comment
FROM events WHERE type = 'edit' AND byte_delta IS NOT NULL ORDER BY byte_delta DESC LIMIT 10;

-- name: revert_overall
-- title: Revert rate of human edits, overall and enwiki
-- note: revert_edit_pct = share of human edits that ARE reverts (comment regex). reverted_pct is in revert_anon_vs_registered.
SELECT 'all wikis' AS scope, count(*) AS human_edits, count(*) FILTER (WHERE is_revert) AS revert_edits,
  round(100.0 * count(*) FILTER (WHERE is_revert) / count(*), 3) AS revert_edit_pct
FROM events WHERE type = 'edit' AND NOT bot
UNION ALL
SELECT 'enwiki', count(*), count(*) FILTER (WHERE is_revert),
  round(100.0 * count(*) FILTER (WHERE is_revert) / count(*), 3)
FROM events WHERE type = 'edit' AND NOT bot AND wiki = 'enwiki';

-- name: revert_by_wiki
-- title: Revert rate of human edits, top 15 wikis by events
WITH top AS (SELECT wiki FROM events GROUP BY 1 ORDER BY count(*) DESC LIMIT 15)
SELECT wiki, count(*) AS human_edits, count(*) FILTER (WHERE is_revert) AS revert_edits,
  round(100.0 * count(*) FILTER (WHERE is_revert) / count(*), 3) AS revert_edit_pct
FROM events WHERE type = 'edit' AND NOT bot AND wiki IN (SELECT wiki FROM top)
GROUP BY 1 ORDER BY 2 DESC;

-- name: ttr_summary
-- title: Time to revert: match rate and percentiles (seconds)
-- note: Join (wiki, reverted_rev_id) = (wiki, rev_new); reverted_rev_id is the comment's revision or else rev_old (see stage_dedup).
--       Unmatched = the reverted edit is older than the collected window. Pairs with negative time are excluded from the percentiles.
--       Second row leaves out self-reverts (a user undoing their own edit is not a patrol response).
WITH rv AS (
  SELECT event_id, wiki, reverted_rev_id, event_ts AS revert_ts, is_self_revert FROM events
  WHERE is_revert AND reverted_rev_id IS NOT NULL
),
tg AS (
  SELECT wiki, rev_new, min(event_ts) AS edit_ts FROM events
  WHERE type IN ('edit', 'new') AND rev_new IS NOT NULL GROUP BY 1, 2
),
j AS (
  SELECT rv.event_id, rv.is_self_revert, epoch(rv.revert_ts) - epoch(tg.edit_ts) AS ttr_s
  FROM rv JOIN tg ON rv.wiki = tg.wiki AND rv.reverted_rev_id = tg.rev_new
),
k AS (
  SELECT 'all reverts' AS scope, event_id, ttr_s FROM j
  UNION ALL
  SELECT 'excluding self-reverts', event_id, ttr_s FROM j WHERE NOT is_self_revert
)
SELECT scope,
  CASE WHEN scope = 'all reverts' THEN (SELECT count(*) FROM events WHERE is_revert)
       ELSE (SELECT count(*) FROM events WHERE is_revert AND NOT is_self_revert) END AS revert_events,
  CASE WHEN scope = 'all reverts' THEN (SELECT count(*) FROM rv)
       ELSE (SELECT count(*) FROM rv WHERE NOT is_self_revert) END AS reverts_with_rev_id,
  count(DISTINCT event_id) AS matched_reverts,
  round(100.0 * count(DISTINCT event_id) / CASE WHEN scope = 'all reverts' THEN (SELECT count(*) FROM rv)
       ELSE (SELECT count(*) FROM rv WHERE NOT is_self_revert) END, 2) AS match_rate_pct,
  count(*) FILTER (WHERE ttr_s < 0) AS negative_ttr_pairs,
  quantile_cont(ttr_s, 0.5) FILTER (WHERE ttr_s >= 0) AS median_s,
  quantile_cont(ttr_s, 0.75) FILTER (WHERE ttr_s >= 0) AS p75_s,
  quantile_cont(ttr_s, 0.9) FILTER (WHERE ttr_s >= 0) AS p90_s
FROM k GROUP BY scope ORDER BY scope;

-- name: ttr_values
-- title: Time to revert values (used for the chart; not shown as a table)
-- note: hidden
WITH rv AS (SELECT wiki, reverted_rev_id, event_ts AS revert_ts FROM events
            WHERE is_revert AND NOT is_self_revert AND reverted_rev_id IS NOT NULL),
tg AS (SELECT wiki, rev_new, min(event_ts) AS edit_ts FROM events WHERE type IN ('edit', 'new') AND rev_new IS NOT NULL GROUP BY 1, 2)
SELECT epoch(rv.revert_ts) - epoch(tg.edit_ts) AS ttr_s
FROM rv JOIN tg ON rv.wiki = tg.wiki AND rv.reverted_rev_id = tg.rev_new
WHERE epoch(rv.revert_ts) - epoch(tg.edit_ts) >= 0;

-- name: revert_anon_vs_registered
-- title: Revert rates, anonymous vs registered (human edits)
-- note: revert_edit_pct = share of these edits that are themselves reverts. reverted_pct = share that were undone by a later
--       revert in our window, not counting self-reverts (a lower bound: a revert links only the most recent edit it undid, unless its comment names one).
WITH tgt AS (SELECT DISTINCT wiki, reverted_rev_id AS rev FROM events
             WHERE is_revert AND NOT is_self_revert AND reverted_rev_id IS NOT NULL),
e AS (
  SELECT wiki, rev_new, is_revert,
    CASE WHEN is_anon_ip OR is_anon_temp THEN 'anonymous' ELSE 'registered' END AS user_kind
  FROM events WHERE type = 'edit' AND NOT bot
)
SELECT e.user_kind, count(*) AS human_edits,
  count(*) FILTER (WHERE e.is_revert) AS revert_edits,
  round(100.0 * count(*) FILTER (WHERE e.is_revert) / count(*), 3) AS revert_edit_pct,
  count(*) FILTER (WHERE tgt.rev IS NOT NULL) AS reverted_edits_lower_bound,
  round(100.0 * count(*) FILTER (WHERE tgt.rev IS NOT NULL) / count(*), 3) AS reverted_pct
FROM e LEFT JOIN tgt ON e.wiki = tgt.wiki AND e.rev_new = tgt.rev
GROUP BY 1 ORDER BY 1;

-- name: page_window_stats
-- title: enwiki 1-hour page windows: how many, how many with reverts, likely edit wars
-- note: Edits are all enwiki type = 'edit' events (bots included, since bot reverts are a real signal). reverts excludes self-reverts.
--       Likely edit war = >= 3 reverts and >= 2 distinct users in the window.
WITH w AS (
  SELECT title, date_trunc('hour', event_ts) AS window_start, count(*) AS edits,
    count(*) FILTER (WHERE is_revert AND NOT is_self_revert) AS reverts, count(DISTINCT "user") AS distinct_users
  FROM events WHERE wiki = 'enwiki' AND type = 'edit' GROUP BY 1, 2
)
SELECT count(*) AS page_windows,
  count(*) FILTER (WHERE reverts >= 1) AS windows_with_a_revert,
  count(*) FILTER (WHERE reverts >= 3) AS windows_with_3plus_reverts,
  count(*) FILTER (WHERE reverts >= 3 AND distinct_users >= 2) AS likely_edit_war_windows,
  count(DISTINCT title) FILTER (WHERE reverts >= 3 AND distinct_users >= 2) AS likely_edit_war_pages
FROM w;

-- name: page_windows_top
-- title: Top 20 enwiki page-windows by reverts
-- note: reverts excludes self-reverts (shown separately). net_bytes_removed = -sum(byte_delta) over the window (positive means the page shrank).
SELECT title, date_trunc('hour', event_ts) AS window_start, count(*) AS edits,
  count(*) FILTER (WHERE is_revert AND NOT is_self_revert) AS reverts,
  count(*) FILTER (WHERE is_self_revert) AS self_reverts, count(DISTINCT "user") AS distinct_users,
  count(*) FILTER (WHERE is_anon) AS anon_edits, CAST(-sum(byte_delta) AS BIGINT) AS net_bytes_removed
FROM events WHERE wiki = 'enwiki' AND type = 'edit'
GROUP BY 1, 2 ORDER BY reverts DESC, edits DESC, window_start LIMIT 20;

-- name: daily_volume
-- title: Daily volume (UTC days; first and last day are partial)
SELECT strftime(CAST(event_ts AS DATE), '%Y-%m-%d') AS day, count(*) AS events,
  count(*) FILTER (WHERE wiki = 'enwiki') AS enwiki_events,
  count(*) FILTER (WHERE wiki = 'enwiki' AND type = 'edit') AS enwiki_edits
FROM events GROUP BY 1 ORDER BY 1;
