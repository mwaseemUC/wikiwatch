-- name: board_value
-- title: Close the loop: does the board point patrollers at bad edits that are STILL LIVE, and how much earlier?
-- note: Each hour, the board shows the top 20 page-windows by attack_score (Wikipedia language editions only) at window_end.
--       live_bad_edit = an edit in that window that someone else reverted AFTER window_end (edit_truth.was_reverted,
--       revert time = edit time + time_to_revert_s). Those are the edits a patroller looking at the board could have
--       caught sooner. Reverts that happened inside the window are signals, not wins, so they do not count.
--       precision_at_20 = share of shown windows holding >= 1 live bad edit. lead_s = revert time minus window_end
--       (how long the content would otherwise have stayed live). Baseline = 20 random page-windows from the same hour.
--       recall = share of ALL live bad edits (any page) that sat in a board window that hour.
WITH ranked AS (
  SELECT wiki, title, window_start, window_end,
         row_number() OVER (PARTITION BY window_start ORDER BY attack_score DESC, edits DESC) AS rk,
         row_number() OVER (PARTITION BY window_start ORDER BY rand(42)) AS rnd
  FROM workspace.wikiwatch.gold_page_window
  WHERE is_wikipedia
),
bad AS (
  -- edits reverted by someone else after the end of their hour window
  SELECT e.event_id, e.wiki, e.title, date_trunc('hour', e.event_ts) AS window_start,
         timestampadd(SECOND, CAST(t.time_to_revert_s AS INT), e.event_ts) AS reverted_at
  FROM workspace.wikiwatch.silver_edits e
  JOIN workspace.wikiwatch.edit_truth t USING (event_id)
  WHERE e.type IN ('edit', 'new') AND e.is_wikipedia AND t.was_reverted
    AND timestampadd(SECOND, CAST(t.time_to_revert_s AS INT), e.event_ts) > date_trunc('hour', e.event_ts) + INTERVAL 1 HOUR
),
shown AS (
  SELECT r.*, b.event_id AS bad_event_id,
         unix_timestamp(b.reverted_at) - unix_timestamp(r.window_end) AS lead_s
  FROM ranked r
  LEFT JOIN bad b ON b.wiki = r.wiki AND b.title = r.title AND b.window_start = r.window_start
  WHERE r.rk <= 20 OR r.rnd <= 20
),
per_window AS (
  SELECT window_start, wiki, title, rk, rnd, count(bad_event_id) AS bad_edits, min(lead_s) AS first_lead_s
  FROM shown GROUP BY window_start, wiki, title, rk, rnd
)
SELECT 'board top 20' AS list,
       count(DISTINCT window_start) AS hours,
       count(*) AS windows_shown,
       round(avg(CAST(bad_edits > 0 AS INT)), 3) AS precision_at_20,
       sum(bad_edits) AS live_bad_edits_shown,
       round(100 * sum(bad_edits) / (SELECT count(*) FROM bad), 2) AS recall_pct,
       percentile_approx(first_lead_s, 0.5) AS median_lead_s
FROM per_window WHERE rk <= 20
UNION ALL
SELECT 'random 20', count(DISTINCT window_start), count(*), round(avg(CAST(bad_edits > 0 AS INT)), 3), sum(bad_edits),
       round(100 * sum(bad_edits) / (SELECT count(*) FROM bad), 2), percentile_approx(first_lead_s, 0.5)
FROM per_window WHERE rnd <= 20;
