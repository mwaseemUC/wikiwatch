-- name: ask_it_twice_spark
-- title: Edits per wiki per UTC hour (Spark SQL over silver_edits)
-- note: Same metric as 07_ask_it_twice_duckdb.sql and mql/03_ask_it_twice.js: type = 'edit', deduped on event_id
--       (silver_edits is deduped by its MERGE), canary excluded in bronze. Change the day and wiki below.
SELECT wiki, date_format(date_trunc('hour', event_ts), 'yyyy-MM-dd HH:00') AS hour, count(*) AS edits
FROM workspace.wikiwatch.silver_edits
WHERE type = 'edit' AND event_date = DATE'2026-11-25' AND wiki = 'enwiki'
GROUP BY 1, 2
ORDER BY 1, 2;
