-- name: pages_under_attack
-- title: Top 25 flagged page-windows in the latest 24 hours, Wikipedia language editions only
-- note: attack_score, is_flagged and reasons are defined once in databricks/wikiwatch_lib.py (add_baseline_and_score).
--       reverts excludes self-reverts. burst_ratio = edits vs the page's trailing 7-day hourly average.
WITH latest AS (SELECT max(window_start) AS t FROM workspace.wikiwatch.gold_page_window)
SELECT wiki, title, window_start, edits, reverts, reverting_users, anon_edits, net_bytes_removed,
       burst_ratio, attack_score, is_edit_war, array_join(reasons, '; ') AS reasons
FROM workspace.wikiwatch.gold_page_window, latest
WHERE window_start > latest.t - INTERVAL 24 HOURS
  AND is_flagged AND is_wikipedia
ORDER BY attack_score DESC, edits DESC
LIMIT 25;
