# WikiWatch: project context for Claude Code

Final project for UChicago ADSP 32030 Scalable Data Systems and AI Pipelines (Autumn 2026).
Owner: Mohammed Afnan Waseem (CNET mwaseem). Proposal scored 10/10 (see WikiWatch_Proposal_Mohammed_Afnan_Waseem.pdf).

## Problem

Wikipedia is edited around the clock by anyone. Vandalism and edit wars stay live until a volunteer notices and reverts them, and that content flows into search engines, assistants and AI pipelines. Patrollers need triage: where to look first.

Deliverable: a live, ranked board of **pages under attack right now** (revert bursts, anonymous-edit spikes, large unexplained deletions) plus a short list of **edits likely to be vandalism**, to shorten time-to-revert.

## Data source

- Wikimedia EventStreams `recentchange`: SSE feed at `https://stream.wikimedia.org/v2/stream/recentchange`. Free, no key. Licensed CC BY-SA 4.0.
- Measured on Oct 27, 2026: 3,152 events in 60 s = 52.5 events/sec, about 4.5M events/day.
- Historical replay: `?since=<ISO timestamp>`. Public streams keep about **7 days** of history. Resuming with a `Last-Event-ID` header works inside that window.
- Ground truth for vandalism: revert/undo/rollback edits in the same stream (detected from edit comments).

## Pipeline (code written Nov 28, deployment in progress; see README "Cloud setup")

| Step | Tool | Job |
|---|---|---|
| Ingest | `collector.py --stream recentchange` and `--stream page_change` | Two SSE feeds -> rotated gzip JSONL. Runs as task 1 (`databricks/01_collect.py`) of the scheduled Databricks job, every 12 h (00:15 and 12:15 UTC), resuming from state in the volume (Free Edition reached stream.wikimedia.org: tested Nov 28). `.github/workflows/pipeline.yml` is a manual fallback only |
| Land | Databricks Free Edition volume `workspace.wikiwatch.landing` | `recentchange/`, `page_change/`, collector state in `_state/<stream>/` |
| Transform | Auto Loader + Structured Streaming (`availableNow`, serverless) | `02_bronze.py` -> `03_silver.py` -> `04_gold.py` -> `05_export.py` in the same job (`databricks/job.json`, schedule every 12 h UTC). Logic lives once in `databricks/wikiwatch_lib.py`. Code is uploaded with `databricks/deploy.ps1` |
| Store (history) | Delta | Full history, baselines, queries |
| Store (hot) | MongoDB Atlas M0 | `flagged_pages`, last 7 days, TTL 8 days; loaded by task `06_load_atlas.py` (runs `atlas/load_atlas.py`, URI from Databricks secret `wikiwatch/atlas_uri`) |
| Search | Atlas Search | `flagged_search` index (`atlas/search_index.json`) on `title`, `edits.comment` |
| AI step | Claude Code + MongoDB MCP server (read-only user, `.mcp.json`) | Skill `.claude/skills/label-edits/SKILL.md` labels sampled edits blind; `ai/score_labels.py` scores vs `edit_truth` |
| Ask it twice | Spark SQL, MQL, DuckDB | `queries/ask_it_twice.py`: edits per wiki per hour must agree |
| Serve | Vercel Hobby (`dashboard/`) | Static board + `/api/board` reading Atlas with a read-only user |

## Data model (keep it in sync with the code)

Revert source priority (one rule, in `wikiwatch_lib.attach_tags`): `tag` = page_change `revision.revert` for the same
`(wiki, rev_id)` (language-neutral: undo / rollback / manual, plus the reverted revision range); else `comment` = revision
named in the comment; else `rev_old`. page_change only exists from 2026-11-22 (its 7-day window), so earlier edits use the regex.

| Table / collection | Store | Grain | Key | Purpose |
|---|---|---|---|---|
| `bronze_events` | Delta, partitioned by `event_date` | one raw recentchange line | `event_id` (meta.id) | Untouched JSON (`raw`), `event_dt`, `_source_file`, `_loaded_at`. Canary dropped. Duplicates allowed (deduped in silver) |
| `bronze_page_change` | Delta, partitioned by `event_date` | one raw page_change line | `event_id` | Same layout, feed `mediawiki.page_change.v1` |
| `silver_page_change` | Delta, partitioned by `event_date` | one page_change event, deduped | `event_id`; join key `(wiki, rev_id)` | `page_id`, `kind`, editor history (`editor_edit_count`, `editor_registered_ts`, groups), `revert_method`, `revert_is_exact`, `reverted_oldest_id`, `reverted_newest_id`, `prior_user` (author of the revision replaced) |
| `silver_edits` | Delta, partitioned by `event_date` | one recentchange event, typed, deduped (insert-only MERGE) | `event_id` | Clean columns + `is_anon` (IP or temporary account `~...`; 0 IP edits seen), `is_bot`, `is_wikipedia`, `byte_delta`, `page_id` and editor history when page_change matched (`has_page_change`), `is_revert_comment` (regex), final `is_revert`, `revert_method`, `reverted_rev_id`, `reverted_oldest_id`, `reverted_rev_source` (`tag` / `comment` / `rev_old`) |
| `silver_revert_links` | Delta, partitioned by `revert_date` | one (revert, reverted edit) pair | `(revert_event_id, reverted_rev_id)`; join `(wiki, title)` + `reverted_oldest_id <= rev_new <= reverted_rev_id` | Tag reverts link every revision in the undone range. `time_to_revert_s`, `is_self_revert` (same user as the reverted edit, or as `prior_user` when the target is older than the data), reverted editor type. Full rebuild each run |
| `edit_truth` | Delta | one edit | `event_id` | `was_reverted` (by someone else), `time_to_revert_s`, `reverted_by_method`. Ground truth; never loaded into Atlas |
| `gold_page_window` | Delta | wiki + title + 1-hour window (batch, exact counts) | `(wiki, title, window_start)` | edits, reverts (self-reverts excluded), self_reverts, distinct_users, reverting_users, anon_edits, bot_edits, net_bytes_removed, `baseline_edits_per_hour` (trailing 168 h), `burst_ratio`, `attack_score`, `is_flagged`, `is_edit_war`, `reasons`, `is_wikipedia`. Keyed on title: recentchange has no `page_id` |
| `gold_page_window_5m` | Delta (Structured Streaming, append, 15 min watermark) | wiki + title + 5-minute window | `(wiki, title, window_start)` | edits, reverts_incl_self, approx_distinct_users, anon_edits, net_bytes_removed |
| `gold_wiki_hour` | Delta | wiki + hour | `(wiki, hour)` | Edits per wiki per hour ("ask it twice" metric), plus bot / anon / revert edits |
| `flagged_pages` | MongoDB Atlas | one flagged page-window (Wikipedias only, top 100 per hour, last 7 days) | `_id = wiki:title:window_start` | Page doc: `signals`, `attack_score`, `reasons`, up to 25 edits embedded (no truth fields); TTL on `window_end` (8 days); Atlas Search `flagged_search` |
| `edits_day` | MongoDB Atlas | one raw edit event of one UTC day, chosen wikis | `_id = meta.id` | Loaded from raw files (not Spark) for the MQL side of "ask it twice" |
| `meta` | MongoDB Atlas | one doc | `_id = "last_load"` | Load time and counts for the dashboard |
| `ai_labels` | CSV `ai/labels/` | one sampled edit | `event_id` | Claude label, `p_vandalism`, rationale, `used_diff`, `used_leak`; scored by `ai/score_labels.py` into `ai/output/` |

## Environment

- Windows laptop, PowerShell. Use `py` (or `python`) for Python 3.
- **Project folder is inside OneDrive.** Never write collected data here. Data goes to `C:\wikiwatch-data` (env var `WIKIWATCH_DIR`). This folder holds code, docs, EDA charts and summaries only.
- Free tiers only, personal accounts, no employer (NBCRNA) tools or credentials.
- Databricks Free Edition: serverless only, daily quota, restricted outbound internet. The collector runs locally, and files are uploaded.
- Atlas M0: 512 MB. Only the hot, flagged slice goes there, never the full history.

## Rules

0. **Claude Code writes scripts; Mohammed runs them manually.** Don't start the collector or other long-running jobs yourself. Short checks (syntax check, a 30-second smoke test, `--help`) are fine. Give the exact PowerShell command to run for every script.
1. **Every number in any output must be computed from collected data.** Never invent, round up or estimate figures for slides. If something can't be computed, say so.
2. Every reported number in `eda/output/eda_summary.md` has the query that produced it next to it.
3. Don't change the data model silently. Update the table above when it changes.
4. Keep secrets (Atlas URI, Databricks token) in `.env` (gitignored). Never print them.
5. The MongoDB MCP server connects with a read-only Atlas user.
6. Avoid em dashes in written docs and slide text.

## Key dates

- Week 8 check-in slides: upload by **Mon Nov 16, 11:59 PM CT**; present Tue Nov 17. Graded on (1) a data model that is proper and sufficient for the problem and (2) real progress (pipeline so far, early EDA, first results, what's left and the plan).
- Final submission: **Fri Dec 11, 11:59 PM CT**.

## Professor feedback on the proposal (Steve Barry, Nov 1)

- Start the collector now; baselines depend on days of history. Can backfill months from the Wikimedia dumps for "normal" activity.
- Confirm early that Databricks Free Edition can read the files the collector lands, given its outbound-internet limits.

## Status

See README.md, section "Progress log". Update it at the end of every session.
