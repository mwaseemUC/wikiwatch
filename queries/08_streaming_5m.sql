-- name: streaming_bursts_5m
-- title: Sharpest 5-minute bursts from the Structured Streaming table (gold_page_window_5m)
-- note: Streaming windows: 15-minute watermark, append mode, approximate distinct users; reverts include self-reverts
--       (telling a self-revert apart needs the reverted edit, which only the batch layer joins). Wikipedia language editions only (is_wikipedia in wikiwatch_lib.py).
SELECT wiki, title, window_start, edits, reverts_incl_self, approx_distinct_users, anon_edits, net_bytes_removed
FROM workspace.wikiwatch.gold_page_window_5m
WHERE is_wikipedia AND (reverts_incl_self >= 2 OR anon_edits >= 3)
ORDER BY reverts_incl_self DESC, anon_edits DESC, edits DESC
LIMIT 25;
