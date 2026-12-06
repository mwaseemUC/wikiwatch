# WikiWatch: final recording outline (about 10 minutes, story order)

Every number below comes from a pipeline output; the source is in brackets. Query CSVs are in
`eda/output/query_results/` (run of 2026-12-06, data through 2026-12-06 12:15 UTC).
Slots marked `[TBD: file]` get filled only from that file's output, never estimated.

## 1. The problem (1:00)

- Wikipedia is edited around the clock by anyone. Vandalism and edit wars stay live until a volunteer notices.
- That content flows on into search engines, assistants and AI training pipelines.
- Patrollers need triage: which pages are under attack right now, and which edits to look at first.
- Deliverable: a live, ranked board of pages under attack, scored against real reverts.

## 2. The data (1:00)

- Wikimedia EventStreams, two public SSE feeds, no key, CC BY-SA 4.0:
  - `recentchange`: every edit on every wiki.
  - `mediawiki.page_change.v1`: the same edits with MediaWiki's own revert tags (undo, rollback, manual).
- recentchange: 85,863,830 events, 2026-11-08 to 2026-12-06 [09_scale].
- page_change: 24,081,217 events, 2026-11-22 to 2026-12-06 [09_scale].
- Checked on the first full build: bronze row counts equal the collector's own totals exactly (no lost or doubled rows).

## 3. The cloud system (2:00), show the architecture slide

Platforms: Databricks (Spark, Delta, Auto Loader, Structured Streaming), MongoDB Atlas (+ Atlas Search),
Vercel, GitHub, Claude Code + MongoDB MCP server.

1. Collect: `collector.py` runs as task 1 of a scheduled Databricks job (every 12 h), resuming from a saved position in a Unity Catalog volume.
2. Bronze: Auto Loader + Structured Streaming (`availableNow`) into Delta.
3. Silver: insert-only MERGE dedupe; page_change revert tags joined on `(wiki, rev_id)`.
4. Gold: revert links, ground truth, 1-hour page windows with a 7-day baseline and attack score, 5-minute streaming windows with a watermark.
5. Export + load: top flagged Wikipedia page-windows to Atlas (TTL 8 days, Search index).
6. Serve: Vercel board reads Atlas with a read-only user.

Demo: Databricks job run history (runs every 12 h since Nov 29), then the live board.

## 4. Data model (1:00)

- Bronze (raw JSON kept), silver (typed, deduped, tagged), gold (page-hour, wiki-hour, 5-minute), Atlas (hot slice only).
- One revert rule: tag first, else revision named in comment, else `rev_old`.
- Ground truth (`edit_truth`) never goes to Atlas, so the board and the AI cannot see the answer.

## 5. Why tags, not comment regexes (1:30)

- Revert links by source [09_scale]: tag manual 201,782; tag undo 106,783; tag rollback 65,648;
  regex on `rev_old` 71,935; regex on comment 22,536.
- 58.7% of manual-revert links are self-reverts (118,404 of 201,782): people fixing their own edits.
  They are excluded from the score. Rollback, the patroller tool, is 1.9% self (1,222 of 65,648).
- Regex vs tags on the same edits [04_regex_vs_tags #1]: 269,742 tag reverts; the regex catches 83,758 (31.1%).
  When the regex fires it is right 92.0% of the time (83,758 of 91,000): precise but blind.
- By method [04 #3]: regex catches 59.3% of undos, 59.5% of rollbacks, 3.3% of manual reverts.
- By language [04 #2]: enwiki 65.2%; frwiki 1.4%, ruwiki 0.4%, arwiki 0.3%, plwiki 0.6%, fawiki 0.3%;
  cywiki has 18,845 tag reverts and the regex finds 2. An English regex misses almost every non-English revert.

## 6. Findings (2:00)

- Scale [09_scale]: 39,244,810 page-hours scored; 156,149 flagged; 3,456 edit wars.
- Busiest wiki-hour [09_scale]: enwiktionary, 2026-12-02 22:00 UTC, 56,598 edits, 56,399 by bots.
  A bot run, not an attack: why bots stay out of the score.
- Pages under attack, latest 24 h [01]: enwiki "Bigg Boss (Hindi TV series) season 20" 80 edits, 61 temporary-account,
  49x its usual activity; "User talk:JBW/Open" 15 reverts by 9 users; kuwiki "Albert Einstein" 20 reverts by 2 users;
  enwiki "James Woods" 13 reverts by 6 users.
- Edit wars [02]: enwiki has 2,220 edit-war hours on 1,883 pages (1.86% of enwiki page-hours with any revert).
  Repeat targets include Wikipedia's own reporting pages ("Edit filter/False positives/Reports" on 7 days, 266 reverts;
  "Administrator intervention against vandalism" 364 reverts on 6 days) and "Spinning top" (6 days, 118 reverts).
- Time to revert [03]: 284,925 edits reverted by someone else; median 4,101 s (about 68 min);
  16.9% reverted within 1 minute, 51.2% stay live more than an hour.
  Temporary-account edits: median 1,174 s (about 20 min); registered: 13,283 s (about 3.7 h).
  Rollback median 796 s; manual reverts 46,651 s (about 13 h).
- Editor risk, human edits [05]: temporary accounts 21.6% reverted (83,418 of 385,361); registered < 10 edits 16.4%;
  10-99 edits 6.8%; 100-999 edits 2.5%; 1000+ edits 0.76%. About 28.5x between the two ends.
- Does the board help? [06], 683 hours, board top 20 per hour vs 20 random edited Wikipedia pages from the same hour:
  - shown pages holding a bad edit still live at the end of the hour (reverted later by someone else):
    11.8% vs 0.9%, about 13x;
  - bad edits still live when shown: 3,562 vs 153;
  - median lead before the revert: 6,318 s (about 105 min) vs 33,698 s.
  - Recall is low (2.5%): 20 pages an hour covers a small share of all bad edits. Honest limit.
- Streaming 5-minute view [08]: enwiki "Miss Teen International 2025", 33 edits and 33 reverts in one 5-minute window
  (2026-12-05 19:55) by one user: a self-revert loop: the 5-minute table counts it, the hourly score does not count self-reverts.

## 7. Ask it twice (0:45)

- Edits per wiki per hour, three engines: Spark SQL, MQL on Atlas (`edits_day`, 445,117 enwiki events on 2026-11-25),
  DuckDB on the raw files.
- Spark side: 254,579 enwiki edits on 2026-11-25 [07_ask_it_twice_spark].
- Result [eda/output/ask_it_twice_2026-11-25.md]: DuckDB 254,579, MQL 254,579, Spark 254,579; 24 hours compared, 0 hours disagree.

## 8. AI step (0:45)

- Claude Code with a read-only MongoDB MCP server labels sampled edits blind (skill in `.claude/skills/label-edits`).
- 100 edits sampled from flagged pages (30 wikis), labeled blind from each edit's own diff; 81 have truth in the export
  (19 not in it) [ai/output/score_labels_2026-12-06.md]. 24 of the 81 (29.6%) were really reverted by someone else.
- Claude labeled 12 as vandalism: all 12 were really reverted (precision 1.000, 0 false alarms); recall 0.500
  (0.706 if "unclear" is set aside); accuracy 0.852; ROC AUC of p_vandalism 0.920.
- Baselines on the same 81 edits: "temporary account" precision 0.357, F1 0.500; "temporary or < 10 edits"
  precision 0.390, F1 0.554; Claude F1 0.667.
- Caveat: a revert is a proxy. Some reverted edits are good-faith fixes reverted for policy; n = 81 is small.

## 9. Conclusions and limits (0:30)

- The board points at live bad edits about 13x better than chance and about 105 minutes before the revert.
- Tags are essential: an English regex misses about 69% of reverts overall and almost all outside English.
- Limits: recall is low with 20 pages an hour; page_change (tags) only from 2026-11-22, earlier edits use the regex;
  Free Edition quota sets the 12 h schedule (same code could run every few minutes on a paid tier).
