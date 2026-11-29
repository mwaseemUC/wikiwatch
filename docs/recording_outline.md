# WikiWatch: final recording outline (about 10 minutes, story order)

Rules for this script: every number below comes from a pipeline output (source named in brackets).
Slots marked `[TBD: file]` are filled only from that query's output, never estimated.

## 1. The problem (1:00)

- Wikipedia is edited around the clock by anyone. Vandalism and edit wars stay live until a volunteer notices.
- That content flows on into search engines, assistants and AI training pipelines.
- Patrollers need triage: which pages are under attack right now, and which edits to look at first.
- Deliverable: a live, ranked board of pages under attack, scored against real reverts.

## 2. The data (1:00)

- Wikimedia EventStreams, two public SSE feeds, no key, CC BY-SA 4.0:
  - `recentchange`: every edit on every wiki.
  - `mediawiki.page_change.v1`: the same edits with MediaWiki's own revert tags (undo, rollback, manual).
- Collected 21 days of recentchange: 64,386,426 events, 2026-11-08 to 2026-11-29 [bronze_events].
- page_change for its full 7-day window: 12,383,160 events [bronze_page_change].
- Both counts equal the collector's own totals exactly: no lost or doubled rows across 4 resumed runs.

## 3. The cloud system (2:00), show the architecture slide

Course platforms used: Databricks (Spark), MongoDB Atlas (+ Atlas Search), Vercel, GitHub, Claude Code + MCP.

1. Collect: `collector.py` runs as task 1 of a scheduled Databricks job (every 12 h), resuming from a saved position in a Unity Catalog volume.
2. Bronze: Auto Loader + Structured Streaming (`availableNow`) into Delta.
3. Silver: insert-only MERGE dedupe; page_change revert tags joined on `(wiki, rev_id)`.
4. Gold: revert links, ground truth, 1-hour page windows with a 7-day baseline and attack score, 5-minute streaming windows with a watermark.
5. Export + load: top flagged Wikipedia page-windows to Atlas (TTL 8 days, Search index).
6. Serve: Vercel board reads Atlas with a read-only user.

Demo: Databricks job run graph (all tasks green), then the live board.

## 4. Data model (1:00)

- Bronze (raw JSON kept), silver (typed, deduped, tagged), gold (page-hour, wiki-hour, 5-minute), Atlas (hot slice only).
- One revert rule: tag first, else revision named in comment, else `rev_old`.
- Ground truth (`edit_truth`) never goes to Atlas, so the board and the AI cannot see the answer.

## 5. Why tags, not comment regexes (1:30)

- Revert links by source [silver_revert_links]:
  - tag manual 101,624, tag undo 50,840, tag rollback 31,413
  - regex on `rev_old` 71,925, regex on comment 22,536
- Manual reverts carry no standard comment, so a regex cannot see them. About 59% of manual-revert links are self-reverts (60,325 of 101,624): people fixing their own edits. These are excluded from the score.
- Rollback, the patroller tool, is almost never a self-revert: 649 of 31,413.
- Regex vs tags on the same edits: [TBD: queries/04_regex_vs_tags.sql].

## 6. Findings (2:00)

- Scale: 29,579,596 page-hours scored; 103,326 flagged; 2,186 edit wars [gold_page_window].
- Busiest wiki-hour: enwiki, 2026-11-17 00:00 UTC, 50,872 edits, 46,045 by bots [gold_wiki_hour]. A bot run, not an attack: why bots stay out of the score.
- Top of the live board (load of 2026-11-29): enwiki "Hua Mei (giant panda)", 24 reverts by 8 users plus 13 temporary-account edits in one hour.
- Pages under attack over the period: [TBD: queries/01_pages_under_attack.sql].
- Edit wars: [TBD: queries/02_edit_wars.sql].
- Time to revert: [TBD: queries/03_time_to_revert.sql].
- Editor risk (new vs experienced, temporary accounts): [TBD: queries/05_editor_risk.sql].
- Does the board help? precision@20 and lead time vs a random 20 pages: [TBD: queries/06_board_value.sql].

## 7. Ask it twice (0:45)

- Edits per wiki per hour, computed three ways: Spark SQL, MQL on Atlas (`edits_day`, 445,117 enwiki events on 2026-11-25), DuckDB on raw files.
- Result: [TBD: eda/output/ask_it_twice_2026-11-25.md].

## 8. AI step (0:45)

- Claude Code with a read-only MongoDB MCP server labels sampled edits blind (skill in `.claude/skills/label-edits`).
- Scored against real reverts: [TBD: ai/output/score_*.md].

## 9. Conclusions and limits (0:30)

- What works, what the board misses, what a paid tier would change (schedule every few minutes, longer baselines).
- Limits: page_change only from 2026-11-22, so tag-based reverts cover the last 7 days; earlier edits use the regex.
