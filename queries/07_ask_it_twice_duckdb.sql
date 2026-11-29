-- name: ask_it_twice_duckdb
-- title: Edits per wiki per UTC hour, straight from the raw collector files (DuckDB)
-- note: Same metric as 07_ask_it_twice_spark.sql and mql/03_ask_it_twice.js: type = 'edit', deduped on meta.id,
--       canary excluded, hour of meta.dt. ${raw_glob}, ${day}, ${next_day} are filled in by queries/ask_it_twice.py.
WITH ev AS (
  SELECT meta.id AS event_id, wiki, type, meta.dt AS dt
  FROM read_json('${raw_glob}', format = 'newline_delimited', ignore_errors = true,
       columns = {'meta': 'STRUCT(id VARCHAR, dt VARCHAR, domain VARCHAR)', 'wiki': 'VARCHAR', 'type': 'VARCHAR'})
  WHERE meta.dt >= '${day}' AND meta.dt < '${next_day}' AND COALESCE(meta.domain, '') <> 'canary'
  QUALIFY row_number() OVER (PARTITION BY meta.id ORDER BY meta.dt) = 1
)
SELECT wiki, substr(dt, 1, 10) || ' ' || substr(dt, 12, 2) || ':00' AS hour, count(*) AS edits
FROM ev WHERE type = 'edit'
GROUP BY 1, 2 ORDER BY 1, 2;
