# WikiWatch queries

Spark SQL files run in Databricks (SQL editor or a `%sql` cell) against `workspace.wikiwatch`.
MQL files run in `mongosh` against Atlas (`mongosh "<ATLAS_URI>" queries/mql/<file>.js`) or through the MongoDB MCP server.
Every number quoted in the slides or in `eda/output/` comes from one of these files, and the file is named next to the number.

| # | File | Question it answers | Engine |
|---|---|---|---|
| 1 | `01_pages_under_attack.sql` | Which pages are under attack right now, and why? (the board) | Spark SQL |
| 2 | `02_edit_wars.sql` | Where do edit wars happen, and which pages keep coming back? | Spark SQL |
| 3 | `03_time_to_revert.sql` | How long does bad content stay live, by revert method, wiki and editor type? | Spark SQL |
| 4 | `04_regex_vs_tags.sql` | How much does English comment matching miss compared with MediaWiki's language-neutral revert data? | Spark SQL |
| 5 | `05_editor_risk.sql` | Which editors get reverted: temporary accounts vs registered, by experience? | Spark SQL |
| 6 | `06_board_value.sql` | Close the loop: would the board have pointed patrollers at edits that were later reverted, and how much earlier? | Spark SQL |
| 7 | `07_ask_it_twice_spark.sql`, `07_ask_it_twice_duckdb.sql`, `mql/03_ask_it_twice.js` | Edits per wiki per hour: three engines, same answer (`ask_it_twice.py` compares them) | Spark SQL, DuckDB, MQL |
| 8 | `08_streaming_5m.sql` | Sharpest 5-minute bursts from the Structured Streaming table | Spark SQL |
| 9 | `mql/01_board.js` | The live board query the dashboard runs | MQL |
| 10 | `mql/02_search.js` | Atlas Search: full text over edit comments and titles | MQL (`$search`) |
