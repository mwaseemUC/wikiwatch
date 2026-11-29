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
- Regex vs tags on the same edits (edits that have a page_change row) [04_regex_vs_tags #1]:
  - 140,136 edits are tag reverts; the comment regex catches 42,311 of them (30.2%).
  - When the regex fires, it is right 92.3% of the time (42,311 of 45,855), so the regex is precise but blind.
- By method [04 #3]: regex catches 60.3% of undos, 57.8% of rollbacks, but only 4.1% of manual reverts (73,949).
- By language [04 #2]: enwiki 63.6% recall; frwiki 1.1%, ruwiki 0.6%, arwiki 0.6%, hewiki 0.3%;
  cywiki has 15,708 tag reverts and the regex finds 2. An English regex misses almost every non-English revert.

## 6. Findings (2:00)

- Scale: 29,579,596 page-hours scored; 103,326 flagged; 2,186 edit wars [gold_page_window].
- Busiest wiki-hour: enwiki, 2026-11-17 00:00 UTC, 50,872 edits, 46,045 by bots [gold_wiki_hour]. A bot run, not an attack: why bots stay out of the score.
- Top of the live board (load of 2026-11-29): enwiki "Hua Mei (giant panda)", 24 reverts by 8 users plus 13 temporary-account edits in one hour.
- Pages under attack, latest 24 h [01_pages_under_attack]: Hua Mei (giant panda) 32 edits, 24 reverts by 8 users;
  Lauren Kathage 14 reverts by 4 users at 190x its usual activity; Charlie Kirk 8 reverts by 5 users;
  enwiki "Input method" 32 temporary-account edits in one hour.
- Edit wars [02 #1, #2]: enwiki has 1,491 edit-war hours on 1,286 pages; edit wars are 1.71% of enwiki page-hours
  that have any revert. Repeat targets: "Spinning top" had an edit war in 11 hours over 6 days (117 reverts);
  "Garbage" had 13 different users reverting within one hour. Several repeat targets are Wikipedia's own
  vandalism-reporting pages (Administrator intervention against vandalism: 187 reverts on 5 days).
- Time to revert [03]: across 176,808 reverted edits (by someone else), median 3,033 s (about 50 min);
  18.7% are reverted within 1 minute, but 48.4% stay live more than an hour.
  Temporary-account edits are reverted fastest (median 881 s) vs registered editors (10,579 s).
  Rollback median 1,099 s; manual reverts median 55,680 s (about 15.5 h).
- Editor risk [05], human edits: temporary accounts 21.1% reverted (39,241 of 185,908);
  registered with < 10 edits 16.3%; 10-99 edits 6.5%; 100-999 edits 2.2%; 1000+ edits 0.65%.
  A temporary-account edit is about 33x as likely to be reverted as one from a 1000+ edit editor.
- Does the board help? [06_board_value], 509 hours, top 20 per hour vs 20 random edited Wikipedia pages from the same hour:
  - shown pages holding a bad edit that was still live at the end of the hour (reverted later by someone else):
    9.7% (board) vs 0.6% (random), about 16x;
  - bad edits still live when shown: 2,018 vs 66;
  - median lead before the revert: 5,645 s (about 94 min) vs 29,988 s.
  - Recall is low (2.36%): 20 pages an hour covers a small share of all reverted edits. Honest limit.
- Streaming 5-minute view [08]: eswiki "Star Channel (Latinoamérica)" 44 edits, 22 reverts in 5 minutes
  (2026-11-09 17:15), caught by the streaming table at 5-minute grain.

## 7. Ask it twice (0:45)

- Edits per wiki per hour, computed three ways: Spark SQL, MQL on Atlas (`edits_day`, 445,117 enwiki events on 2026-11-25), DuckDB on raw files.
- Spark side: 254,579 enwiki edits on 2026-11-25 across 24 hours [07_ask_it_twice_spark].
- MQL and DuckDB sides and the comparison: [TBD: eda/output/ask_it_twice_2026-11-25.md].

## 8. AI step (0:45)

- Claude Code with a read-only MongoDB MCP server labels sampled edits blind (skill in `.claude/skills/label-edits`).
- Scored against real reverts: [TBD: ai/output/score_*.md].

## 9. Conclusions and limits (0:30)

- What works, what the board misses, what a paid tier would change (schedule every few minutes, longer baselines).
- Limits: page_change only from 2026-11-22, so tag-based reverts cover the last 7 days; earlier edits use the regex.
