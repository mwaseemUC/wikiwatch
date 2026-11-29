-- name: time_to_revert
-- title: How long reverted content stays live (seconds), by revert method, reverter, reverted editor and wiki
-- note: silver_revert_links, self-reverts excluded, only links whose reverted edit is in the collected data
--       (reverted_event_id not null) and time_to_revert_s >= 0. reverted_rev_source: tag (page_change revision.revert),
--       comment (revision named in the edit comment), rev_old (fallback: the revision the revert replaced).
WITH l AS (
  SELECT * FROM workspace.wikiwatch.silver_revert_links
  WHERE NOT is_self_revert AND reverted_event_id IS NOT NULL AND time_to_revert_s >= 0
),
s AS (
  SELECT 'all' AS slice, 'all' AS value, time_to_revert_s FROM l
  UNION ALL SELECT 'revert_method', revert_method, time_to_revert_s FROM l
  UNION ALL SELECT 'reverter', CASE WHEN revert_is_bot THEN 'bot' ELSE 'human' END, time_to_revert_s FROM l
  UNION ALL SELECT 'reverted_editor', CASE WHEN reverted_is_anon THEN 'temporary/IP' ELSE 'registered' END,
                   time_to_revert_s FROM l
  UNION ALL SELECT 'wiki', wiki, time_to_revert_s FROM l
)
SELECT slice, value, count(*) AS links,
       percentile_approx(time_to_revert_s, 0.5) AS p50_s,
       percentile_approx(time_to_revert_s, 0.75) AS p75_s,
       percentile_approx(time_to_revert_s, 0.9) AS p90_s,
       round(100 * count_if(time_to_revert_s <= 60) / count(*), 1) AS pct_within_1_min,
       round(100 * count_if(time_to_revert_s > 3600) / count(*), 1) AS pct_live_over_1_hour
FROM s
GROUP BY slice, value
HAVING slice <> 'wiki' OR count(*) >= 500
ORDER BY slice, links DESC;
