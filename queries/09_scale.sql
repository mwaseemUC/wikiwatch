-- name: scale
-- title: Size of every layer, revert links by source, and the busiest wiki-hour (numbers for the write-up)
SELECT 'bronze_events' AS t, count(*) AS n, cast(min(event_dt) AS string) AS a, cast(max(event_dt) AS string) AS b
FROM workspace.wikiwatch.bronze_events
UNION ALL SELECT 'bronze_page_change', count(*), cast(min(event_dt) AS string), cast(max(event_dt) AS string)
FROM workspace.wikiwatch.bronze_page_change
UNION ALL SELECT 'silver_edits (rows | distinct ids | reverts)', count(*), cast(count(DISTINCT event_id) AS string),
       cast(sum(cast(is_revert AS int)) AS string) FROM workspace.wikiwatch.silver_edits
UNION ALL SELECT 'gold_page_window (rows | flagged | edit wars)', count(*), cast(sum(cast(is_flagged AS int)) AS string),
       cast(sum(cast(is_edit_war AS int)) AS string) FROM workspace.wikiwatch.gold_page_window
UNION ALL SELECT 'silver_revert_links (rows | self-reverts)', count(*), cast(sum(cast(is_self_revert AS int)) AS string), ''
FROM workspace.wikiwatch.silver_revert_links;

SELECT reverted_rev_source, revert_method, count(*) AS links, sum(cast(is_self_revert AS int)) AS self_reverts
FROM workspace.wikiwatch.silver_revert_links
GROUP BY 1, 2 ORDER BY links DESC;

SELECT wiki, hour, edits, bot_edits FROM workspace.wikiwatch.gold_wiki_hour ORDER BY edits DESC LIMIT 5;
