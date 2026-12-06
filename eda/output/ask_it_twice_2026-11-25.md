# Ask it twice: edits per wiki per hour, 2026-11-25 UTC

Metric: events with type = 'edit', deduped on meta.id, canary excluded. Produced by `queries/ask_it_twice.py` (DuckDB: `queries/07_ask_it_twice_duckdb.sql`, MQL: `queries/mql/03_ask_it_twice.js`, Spark: `queries/07_ask_it_twice_spark.sql`).

| wiki | hour | duckdb | mql | spark | all agree |
|---|---|---|---|---|---|
| enwiki | 2026-11-25 00:00 | 12,814 | 12,814 | 12,814 | yes |
| enwiki | 2026-11-25 01:00 | 12,191 | 12,191 | 12,191 | yes |
| enwiki | 2026-11-25 02:00 | 10,751 | 10,751 | 10,751 | yes |
| enwiki | 2026-11-25 03:00 | 11,422 | 11,422 | 11,422 | yes |
| enwiki | 2026-11-25 04:00 | 13,220 | 13,220 | 13,220 | yes |
| enwiki | 2026-11-25 05:00 | 12,206 | 12,206 | 12,206 | yes |
| enwiki | 2026-11-25 06:00 | 12,491 | 12,491 | 12,491 | yes |
| enwiki | 2026-11-25 07:00 | 12,306 | 12,306 | 12,306 | yes |
| enwiki | 2026-11-25 08:00 | 10,262 | 10,262 | 10,262 | yes |
| enwiki | 2026-11-25 09:00 | 7,721 | 7,721 | 7,721 | yes |
| enwiki | 2026-11-25 10:00 | 7,770 | 7,770 | 7,770 | yes |
| enwiki | 2026-11-25 11:00 | 5,832 | 5,832 | 5,832 | yes |
| enwiki | 2026-11-25 12:00 | 7,790 | 7,790 | 7,790 | yes |
| enwiki | 2026-11-25 13:00 | 6,852 | 6,852 | 6,852 | yes |
| enwiki | 2026-11-25 14:00 | 9,048 | 9,048 | 9,048 | yes |
| enwiki | 2026-11-25 15:00 | 9,075 | 9,075 | 9,075 | yes |
| enwiki | 2026-11-25 16:00 | 9,682 | 9,682 | 9,682 | yes |
| enwiki | 2026-11-25 17:00 | 10,671 | 10,671 | 10,671 | yes |
| enwiki | 2026-11-25 18:00 | 11,298 | 11,298 | 11,298 | yes |
| enwiki | 2026-11-25 19:00 | 13,918 | 13,918 | 13,918 | yes |
| enwiki | 2026-11-25 20:00 | 12,415 | 12,415 | 12,415 | yes |
| enwiki | 2026-11-25 21:00 | 13,168 | 13,168 | 13,168 | yes |
| enwiki | 2026-11-25 22:00 | 11,791 | 11,791 | 11,791 | yes |
| enwiki | 2026-11-25 23:00 | 9,885 | 9,885 | 9,885 | yes |

| engine | total edits |
|---|---|
| duckdb | 254,579 |
| mql | 254,579 |
| spark | 254,579 |

Hours compared: 24. Hours where the engines disagree: 0.
