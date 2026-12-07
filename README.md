# WikiWatch

A live, ranked board of Wikipedia pages under attack right now, so volunteer patrollers know where to look first.

ADSP 32030 Scalable Data Systems and AI Pipelines, Autumn 2026. Mohammed Afnan Waseem.

- **Live board:** https://wikiwatch-dashboard.vercel.app/
- **Slides:** `WikiWatch Final.pdf` (deck built by `docs/deck/build_deck.js`)
- **Recording script:** `docs/recording_script.md`

## The problem

Anyone can edit Wikipedia at any time, so vandalism goes live instantly and stays there until a volunteer notices and
reverts it. Meanwhile search engines, assistants and AI pipelines read the damaged page. In the collected data, an edit
that someone else reverted stayed live for a median of 68 minutes, and 51.2% stayed live for more than an hour.
Volunteers cannot watch millions of pages. WikiWatch ranks pages every hour by how unusual their activity is (revert
bursts, temporary-account edits, large unexplained deletions) and shows the top of that list on a board.

## Results

All numbers are computed from the collected data; each has its query in `eda/output/` or `queries/`.

| Question | Answer |
|---|---|
| Does the board help? | The board's top 20 pages per hour held still-live, later-reverted edits in 11.8% of cases vs 0.9% for 20 random pages from the same hour (13.1x). It pointed to 3,562 such edits, a median of 1 h 45 min before the revert; random pages found 153 |
| Limit | 20 pages an hour covers 2.5% of those edits: a place to start, not a complete solution |
| Why the revert feed matters | Detecting reverts from the edit comment finds 31.1% of them (65.2% on English, 4.0% on German, 1.4% on French), with 92.0% precision. `page_change` revert tags work in every language |
| Who gets reverted | Temporary accounts about 1 in 5 edits, editors with over 1,000 edits under 1 in 100. Temporary-account edits are reverted faster (median 19 min vs 3 h 41 min) |
| Is it right? | "Ask it twice": English Wikipedia edits on 2026-11-25 counted with Spark, MQL and DuckDB all give 254,579, and all 24 hours match |
| AI step | Claude labeled 100 sampled edits blind; 81 could be scored against real reverts. All 12 of its vandalism calls were reverted (precision 1.000, recall 0.500), ROC AUC 0.920. Small sample: promising, not proven |

Scale: 85,863,830 recentchange events and 24,081,217 page_change events (Nov 8 to Dec 6, 2026), 364,213 reverts,
0 rows lost between collector and bronze, 1 duplicate removed. A full pipeline run takes 17 min 27 s on Databricks
Free Edition serverless.

## Data sources

- **Wikimedia EventStreams** `recentchange` (every edit on every wiki, about 36 events/s) and `mediawiki.page_change.v1`
  (the same edits plus `revision.revert`: undo / rollback / manual and the reverted revision range).
  https://stream.wikimedia.org/v2/stream/ , free, no key. Content is licensed CC BY-SA 4.0.
- Challenges: the stream keeps only about 7 days (the collector resumes with `Last-Event-ID` and checks continuity per
  data-center topic); reconnects can repeat events (deduplicated in silver); free tiers only (Databricks Free Edition,
  MongoDB Atlas M0 at 512 MB, Vercel Hobby).

## Architecture

```mermaid
flowchart LR
  ES[Wikimedia EventStreams<br/>recentchange + page_change] --> C[01_collect<br/>collector.py]
  subgraph DB[Databricks job wikiwatch-pipeline, every 12 h, serverless]
    C --> V[(Volume landing<br/>gzip JSONL)]
    V --> BR[02_bronze<br/>Auto Loader]
    BR --> SI[03_silver<br/>dedupe MERGE, revert links]
    SI --> GO[04_gold<br/>page-hour windows, attack score,<br/>5-min streaming window]
    GO --> EX[05_export]
    EX --> LA[06_load_atlas]
  end
  LA --> AT[(MongoDB Atlas M0<br/>flagged_pages + Atlas Search)]
  AT --> VB[Vercel board<br/>read-only user]
  AT --> CC[Claude Code<br/>MongoDB MCP server, read-only]
```

| Store | Why |
|---|---|
| Delta on Databricks (bronze, silver, gold) | Full history, joins over tens of millions of rows, trailing 7-day baselines: a Spark job |
| MongoDB Atlas | The board reads one small, hot slice (flagged pages, last 7 days, TTL 8 days) by key and by text; Atlas Search over titles and edit comments |
| DuckDB on raw files | Independent third count for "ask it twice" |

The data model (every table, grain and key) is in `CLAUDE.md`, section "Data model". The signal logic lives once in
`databricks/wikiwatch_lib.py`.

## Repository layout

```
collector.py, check_collector.py   EventStreams -> rotated gzip JSONL, resume and continuity checks
eda/                               run_eda.py, queries.sql, output/ (charts, eda_summary.md, query results, ask it twice)
databricks/                        wikiwatch_lib.py, notebooks 00 to 07, job.json, deploy.ps1
queries/                           Spark SQL, MQL and DuckDB queries; ask_it_twice.py (see queries/README.md)
atlas/                             Atlas loaders and the Atlas Search index definition
dashboard/                         Vercel board: index.html + api/board.js
ai/                                score_labels.py, labels/ (Claude's labels), output/ (scores)
.claude/skills/label-edits/        the blind labeling skill; .mcp.json configures the read-only MongoDB MCP server
docs/                              AGENTS.md (how Claude Code was controlled), deck builder, recording script
tests/local_spark_check.py         runs the Spark chain locally on sample files
```

No data is stored in the repo: collected data lives outside it (`C:\wikiwatch-data`) and in the Databricks volume.
No secrets are stored either: connection strings live in `.env` (gitignored), a Databricks secret and Vercel
environment variables. `.env.example` lists the variable names.

## How to run it

Short version (details in the sections below):

1. `pip install -r requirements.txt` (Python 3.12).
2. Collect: `python collector.py --since 7d` and `python collector.py --stream page_change --since 7d`.
3. Databricks: `databricks/deploy.ps1`, run `00_setup`, upload the landed files, `databricks jobs create --json "@databricks/job.json"`.
4. Atlas: create an M0 cluster, a read-write and a read-only user, put the URIs in `.env` and the Databricks secret `wikiwatch/atlas_uri`.
5. Vercel: import the repo with root directory `dashboard` and env var `ATLAS_READ_URI` (read-only).
6. Analysis: `queries/README.md`; ask it twice: `queries/ask_it_twice.py`; AI step: the `label-edits` skill, then `ai/score_labels.py`.

---

# Detailed setup and working notes

## How we work

- Claude Code writes the scripts. I run them myself in PowerShell.
- Code and docs live in this folder (OneDrive). **Collected data lives in `C:\wikiwatch-data`**, never in OneDrive, because it's gigabytes.

## Local data layout

```
C:\wikiwatch-data\               (outside OneDrive)
  raw\ingest_date=YYYY-MM-DD\ingest_hour=HH\events-<UTC ts>.jsonl.gz
  _inprogress\                   partial files, never uploaded
  _last_event_id.txt             resume point
  _runs.jsonl                    one line per collector run (start, end, first/last meta.dt, events)
  staging\events.parquet         typed, deduped table from the EDA step
  page_change\                   same layout for the mediawiki.page_change.v1 feed
```

## Step 0: setup (once)

```powershell
cd "C:\Users\wasee\OneDrive\Desktop\college\Quater5\ScalableAI\project"
conda create -n wikiwatch python=3.12 -y
conda activate wikiwatch
pip install -r requirements.txt
mkdir C:\wikiwatch-data
```

## Step 1: collect the last 7 days (tonight)

Claude Code builds `collector.py` to this spec:

- SSE client for `https://stream.wikimedia.org/v2/stream/recentchange` with User-Agent `WikiWatch ADSP32030 student project (CNET mwaseem, UChicago)` and `Accept: text/event-stream`. Parse SSE properly (collect `data:` lines until a blank line, track `id:`, ignore `event:`, `retry:` and comments).
- Modes:
  - `--since 7d`: first run. Start at now minus 7 days plus a 30-minute safety margin, so we never ask for data that has already expired. Also accepts an ISO timestamp.
  - `--resume`: continue from `_last_event_id.txt`. Used next week.
  - Both modes **stop on their own** once `meta.dt` reaches the time the run started (caught up to "now"), then close files and exit. No always-on mode.
- Drops canary events (`meta.domain == "canary"`). Keeps the full event JSON and adds `_ingested_at` (epoch seconds).
- Writes gzip JSONL under `%WIKIWATCH_DIR%\raw\...` (default `C:\wikiwatch-data`). Rotates every 200,000 events or 5 minutes. Writes to `_inprogress\*.part` first and moves files into `raw\` only when complete, so Spark Auto Loader never sees a partial file.
- Saves the last event id every ~1000 events and on exit. Reconnects with exponential backoff (max 60 s) from the saved id.
- Keeps Windows awake while running (`SetThreadExecutionState`), and releases it on exit.
- Exits cleanly on Ctrl+C: closes the current file and saves state.
- Logs one line per file: events, min/max `meta.dt`, running total, time remaining to catch up, rate. Also logs to `C:\wikiwatch-data\collector.log`.
- On `--resume`, compares the first new `meta.dt` with the last one from the previous run and prints a clear **WARNING with the gap size** if history expired in between.
- Appends a summary line to `_runs.jsonl` at the end of each run.

Run it (keep the laptop plugged in and the lid open):

```powershell
conda activate wikiwatch
py collector.py --since 7d
```

Then check:

```powershell
py check_collector.py
```

`check_collector.py` reports: files, total events, earliest/latest `meta.dt` (confirms how much history the server really gave), events per event-hour with any empty hours flagged, malformed lines, disk size, bytes per million events, and the **resume-by date** (last `meta.dt` + 7 days minus a 1-day safety margin).

## Step 2: EDA

```powershell
py eda\run_eda.py
```

Claude Code builds `eda/run_eda.py` (DuckDB + pandas + matplotlib) to do the following:

1. **Staging table** `C:\wikiwatch-data\staging\events.parquet` with columns: `event_id` (meta.id), `event_ts` (meta.dt, UTC), `ingested_at`, `wiki`, `server_name`, `type`, `namespace`, `title`, `page_id`, `user`, `bot`, `minor`, `patrolled`, `comment`, `length_old`, `length_new`, `byte_delta`, `rev_old`, `rev_new`, `log_type`, `log_action`, plus the flags:
   - `is_anon`: user is an IPv4/IPv6 address **or** a temporary account (name starts with `~`). Report each count separately.
   - `is_revert`: comment matches revert/undo/rollback patterns (`Undid revision`, `Reverted edits by`, `Reverted \d+ edits`, `rv `, `revert`, `rollback`, `undo`). One regex, defined once. English-centric; say so.
   - `reverted_rev_id`: the revision named in the comment (`Undid revision [[Special:Diff/N|N]]`, or `until [[Special:Diff/N|N]]` for multi-undo), else the revert's `rev_old`; `reverted_rev_source` says which. `is_self_revert`: the reverting user made the reverted edit; excluded from page-window reverts and the edit-war rule.
   - Deduped on `event_id`, with the duplicate count reported.
2. **Shape and quality**: rows, date range, events/sec overall and by hour of day, nulls per column, duplicates, distinct wikis, pages and users.
3. **Distributions**: event types, top 15 wikis, bot vs human (overall and for the top wikis), namespaces, anon vs registered among human edits, `byte_delta` histogram (log scale) with the largest deletions and additions.
4. **Reverts (ground truth for the AI step)**: revert rate of human edits overall, by top wiki and for enwiki; time-to-revert by joining `(wiki, reverted_rev_id) = (wiki, rev_new)`, with the match rate, median, p75, p90 and a chart; revert rate for anon vs registered edits.
5. **First results, pages under attack (enwiki)**: 1-hour windows per page with edits, reverts, distinct users, anon edits and net bytes removed; the top 20 page-windows by reverts; a count of likely edit wars (>= 3 reverts and >= 2 distinct users in a window); a daily volume chart.
6. **Surprises**: anything unexpected.
7. **Outputs** in `eda/output/`: slide-ready PNG charts (labeled axes, titles), `eda_summary.md` with every number in plain markdown tables, each with the SQL that produced it, plus the surprises. All SQL also goes in `eda/queries.sql`.

Rule: every number comes from the data. Nothing estimated.

## Step 3: resume next week

```powershell
conda activate wikiwatch
py collector.py --resume
py check_collector.py
py eda\run_eda.py
```

Run it **before the resume-by date** that `check_collector.py` prints. After that, the oldest part of the gap has expired from the stream and can't be recovered.

## Step 4: collect the language-neutral revert feed (`page_change`)

`recentchange` has no tags. `mediawiki.page_change.v1` carries `revision.revert` (undo / rollback / manual, plus the
reverted revision range), `page_id` and the editor's history. It also keeps only 7 days, so back-fill it once, now:

```powershell
conda activate wikiwatch
python collector.py --stream page_change --since 7d
python check_collector.py --stream page_change
```

Files and state go to `C:\wikiwatch-data\page_change\` (same layout as recentchange).

## Cloud setup (one time)

After this, everything runs in the cloud on one **scheduled Databricks job** every 12 hours (00:15 and 12:15 UTC; chosen to stay well inside the Free Edition daily compute quota). Its first task runs the
collector inside Databricks (Free Edition reached `stream.wikimedia.org` in a test on Nov 28: HTTP 200 with events),
then Spark builds bronze, silver and gold, and the flagged slice is loaded into Atlas. The dashboard on Vercel reads Atlas.

```
Databricks job "wikiwatch-pipeline" (every 12 h, serverless)
  01_collect     collector.py x2 (recentchange, page_change) -> volume landing/<stream>/   (position in landing/_state/)
  02_bronze      Auto Loader -> bronze_events, bronze_page_change
  03_silver      silver_page_change, silver_edits (tags joined, deduped by MERGE)
  04_gold        silver_revert_links, edit_truth, gold_page_window (1 h), gold_page_window_5m (streaming), gold_wiki_hour
  05_export      exports/flagged_pages, exports/edit_truth, exports/wiki_hour
  06_load_atlas  atlas/load_atlas.py -> MongoDB Atlas flagged_pages (+ Atlas Search index)
Atlas -> Vercel dashboard (read-only user), Claude Code via MongoDB MCP server (read-only user)
```

### A. Databricks Free Edition

Sign up with a personal email at databricks.com/learn/free-edition, then:

```powershell
winget install Databricks.DatabricksCLI
# open a NEW PowerShell window so the CLI is on PATH; this opens the browser to log in:
databricks auth login --host https://<your-workspace>.cloud.databricks.com
cd "C:\Users\wasee\OneDrive\Desktop\college\Quater5\ScalableAI\project"
powershell -ExecutionPolicy Bypass -File databricks\deploy.ps1
```

1. In the workspace, open **Workspace > Shared > wikiwatch > 00_setup** and run it. It creates schema
   `workspace.wikiwatch` and the volumes `landing`, `checkpoints`, `exports`.
2. Upload the history (13 GB of recentchange, so leave it running), and the page_change back-fill once it has finished:
   ```powershell
   databricks fs cp -r C:\wikiwatch-data\raw dbfs:/Volumes/workspace/wikiwatch/landing/recentchange
   databricks fs cp -r C:\wikiwatch-data\page_change\raw dbfs:/Volumes/workspace/wikiwatch/landing/page_change
   ```
3. Hand the collector over to Databricks by copying the saved positions. **After this, never run the collector on the
   laptop again**; the job continues from exactly here.
   ```powershell
   databricks fs mkdir dbfs:/Volumes/workspace/wikiwatch/landing/_state/recentchange
   databricks fs mkdir dbfs:/Volumes/workspace/wikiwatch/landing/_state/page_change
   foreach ($f in "_last_event_id.txt","_last_event_dt.txt","_runs.jsonl") {
     databricks fs cp --overwrite "C:\wikiwatch-data\$f" "dbfs:/Volumes/workspace/wikiwatch/landing/_state/recentchange/$f"
     databricks fs cp --overwrite "C:\wikiwatch-data\page_change\$f" "dbfs:/Volumes/workspace/wikiwatch/landing/_state/page_change/$f"
   }
   ```
4. Re-run **00_setup**: its second cell confirms Databricks reads the landed files (the professor's point).
5. Create the job (its schedule starts **paused**):
   ```powershell
   databricks jobs create --json "@databricks/job.json"
   ```
   Then in **Jobs & Pipelines > wikiwatch-pipeline**, click **Run now** and watch each task. The first run is the
   longest (Auto Loader reads all history, 04_gold builds every window). `06_load_atlas` fails until step B is done;
   that's expected.
6. When a run succeeds end to end, set the job's schedule to **Active** (job page > Schedules & Triggers).

### B. MongoDB Atlas (M0)

1. Create a free M0 cluster. Under **Database Access**, add user `wikiwatch_loader` with *readWrite* on `wikiwatch`
   and user `wikiwatch_ro` with *read* on `wikiwatch`. Under **Network Access**, allow `0.0.0.0/0` (Databricks
   serverless and Vercel have no fixed IPs).
2. Copy `.env.example` to `.env` and fill in both connection strings.
3. Make the read-only one available to the MongoDB MCP server, then restart VS Code:
   ```powershell
   [Environment]::SetEnvironmentVariable("WIKIWATCH_MCP_URI", "<read-only connection string>", "User")
   ```
4. Give the Databricks job the loader's connection string as a secret. The second command prompts for the value, so
   it never appears in your shell history:
   ```powershell
   databricks secrets create-scope wikiwatch
   databricks secrets put-secret wikiwatch atlas_uri
   ```
   Then re-run the job's `06_load_atlas` task. If it times out, Free Edition can't reach Atlas; load from the laptop
   instead (`python atlas\load_atlas.py --dir <downloaded exports\flagged_pages>`).

### C. GitHub

Create a repo on github.com (public makes a portfolio piece, and the professor needs access), then:

```powershell
git remote add origin https://github.com/<you>/wikiwatch.git
git push -u origin main
```

No secrets are needed for the main pipeline. `.github/workflows/pipeline.yml` is a manual **fallback** collector,
only for when Databricks loses outbound access; it needs secrets `DATABRICKS_HOST` and `DATABRICKS_TOKEN`.

### D. Vercel (dashboard)

Import the GitHub repo at vercel.com, set **Root Directory** to `dashboard`, add env var `ATLAS_READ_URI` (read-only
user) and deploy.

## Step 5: analysis and the AI step

- Queries: `queries/README.md` lists every query and the question it answers. Run them in the Databricks SQL editor.
- Ask it twice:
  ```powershell
  python atlas\load_edits_day.py --date 2026-11-25 --wikis enwiki
  databricks fs cp -r dbfs:/Volumes/workspace/wikiwatch/exports/wiki_hour C:\wikiwatch-data\exports\wiki_hour
  python queries\ask_it_twice.py --date 2026-11-25 --wikis enwiki --spark-dir C:\wikiwatch-data\exports\wiki_hour
  ```
- AI step: in Claude Code, ask "label 100 edits" (skill `.claude/skills/label-edits`), then:
  ```powershell
  databricks fs cp -r dbfs:/Volumes/workspace/wikiwatch/exports/edit_truth C:\wikiwatch-data\exports\edit_truth
  python ai\score_labels.py --labels ai\labels\labels_<date>.csv --truth C:\wikiwatch-data\exports\edit_truth
  ```
- How Claude was controlled: `docs/AGENTS.md`.
- Local test of the Spark logic before Databricks (needs PySpark 3.5 and Java 17+):
  `python tests\local_spark_check.py --rc <recentchange file> --pc <page_change file>`

## Timeline

| Date | Milestone |
|---|---|
| Sat Nov 28 | page_change back-fill; pipeline code (Databricks, Actions, Atlas, AI skill, queries, dashboard) |
| Sun Nov 29 to Mon Nov 30 | Cloud setup A to D; first full Databricks run; Actions on schedule |
| Tue Dec 1 to Thu Dec 3 | Run the queries on the full data; ask it twice; tune the attack score |
| Fri Dec 4 to Sat Dec 5 | Claude labeling and scoring; board value (`06_board_value.sql`) |
| Sun Dec 6 to Tue Dec 8 | Findings and conclusions; final slides in story order |
| Wed Dec 9 to Thu Dec 10 | Recording (about 10 min, demo plus repo walk-through); repo public; zip |
| Fri Dec 11, 11:59 PM CT | Final submission (aim for Dec 10 in case it moves up) |

## Progress log

| Date | What was done | Notes |
|---|---|---|
| Oct 27 | Proposal submitted; measured 52.5 events/sec | 10/10 |
| Nov 14 | Repo set up (CLAUDE.md, README.md) | Collector and EDA next |
| Nov 14 | Built requirements.txt, .gitignore, collector.py, check_collector.py, eda/run_eda.py, eda/queries.sql; git init. Collector smoke-tested (file written, resume id saved, Ctrl+C clean); EDA and check_collector not yet run on real data | Feed has no page_id, EDA keys pages on (wiki, title); CLAUDE.md data model not yet updated |
| Nov 14 | First `--since 7d` run stopped after about 1 min (267,456 events). Cause: the stream merges 2 topics (eqiad, codfw); the quiet one reached "now" and triggered the stop while codfw (94.8% of events) was still at Nov 8 04:14. Fixed: collector tracks catch-up per topic; check_collector reports coverage per topic | Continue with `--resume` (no re-download) before the codfw data expires |
| Nov 14 | `--resume` caught up: 21,311,198 events in 1 h 40 min, 8 reconnects (server closes every ~15 min), no gap at the join. check_collector: 109 files, 21,578,654 events, 0 malformed, 0 empty hours, codfw 2026-11-08 02:27 to 2026-11-15 02:04 UTC (6.98 days), 4.27 GB (197.9 MB per million events). Fixed two false alarms in check_collector | Median full hour 128,049 events (about 35.6/s), below the 52.5/s one-minute sample from Oct 27. Resume-by: Fri Nov 20, 8:04 PM CT. EDA next |
| Nov 14 | First EDA run done. Found the revert-id regex missed the current enwiki undo format (`[[Special:Diff/N|N]]`): only 105 of 48,672 reverts got an id. Fixed the regex (11,316 now parse) and, as agreed, fall back to the revert's `rev_old` (diagnostic: 40,677 of 48,672 link to an edit in the window). Self-reverts flagged and excluded from page-window signals. Data model in CLAUDE.md updated (title key, new columns) | 0 IP edits: all anonymous edits are temporary accounts. Re-run `python eda\run_eda.py` (staging rebuilds automatically) |
| Nov 14 | EDA re-run with fixed revert linking. 49,308 reverts: 11,747 linked by comment, 37,561 by `rev_old`; 40,780 (82.7%) matched an edit in the window. 5,326 self-reverts (10.8%). Median time-to-revert 682.5 s excluding self-reverts. Undone (lower bound): anonymous 7.545% vs registered 0.263% of human edits. enwiki: 514 likely edit-war windows on 463 pages | 28 enwiki windows with >= 3 reverts by a single user are cleanup runs (one patroller undoing many edits), not live fights; consider ranking by >= 2 users. Next: check-in slides |
| Nov 21 | Second `--resume`: 21,191,421 events in 1 h 50 min, 15 reconnects (incl. a 1-min DNS outage), continuity OK on codfw (02:04:12.023Z -> 02:04:12.059Z). check_collector: 215 files, 42,770,075 events, 0 malformed, 0 truncated, 0 empty hours, codfw 2026-11-08 02:27 to 2026-11-22 00:15 UTC (13.91 days), 8.49 GB. Largest hour 2026-11-18 14:00 (266,482 events) is one bot batch: FenaBot on enwiktionary, 114,692 categorize + 10,330 new. The eqiad GAP warning was a false alarm (quiet topic; its saved position was inside the 7-day retention window); collector now logs that case as INFO | Resume-by: Fri Nov 27, 6:15 PM CT. Re-run EDA on 14 days |
| Nov 28 | Check-in graded 9.5/10. Third `--resume` (from `_runs.jsonl`): 21,616,351 events, 109 files, 23 reconnects (incl. a DNS outage), continuity OK on codfw (2026-11-22T00:15:28.036Z -> 00:15:28.054Z), eqiad quiet gap of 7 min logged as INFO. `raw\` is now 13 GB on disk. Checked feeds for language-neutral reverts: `recentchange` has no `tags` field; `mediawiki.revision-create` samples had no revert fields; `mediawiki.page_change.v1` carries `revision.revert` {method undo/rollback/manual, is_exact, rev_reverted_oldest_id, rev_reverted_newest_id} and `page_id` | check_collector not yet run on 21 days. Next: collect `page_change.v1` before its 7-day window passes |
| Nov 28 | Built the pipeline code (not yet deployed): `collector.py --stream page_change` and `--max-minutes`; `databricks/wikiwatch_lib.py` + notebooks 00 to 04 + `job.json` (Auto Loader, availableNow Structured Streaming, MERGE dedupe, tag-first revert linking, 1 h batch + 5 min streaming windows, attack score, Atlas export); `.github/workflows/pipeline.yml` (cloud collector every 3 h -> volume -> job -> Atlas); `atlas/` loaders + Search index; `queries/` (8 Spark SQL files, 3 MQL, DuckDB, `ask_it_twice.py`); `.claude/skills/label-edits`, `.mcp.json`, `ai/score_labels.py`; `dashboard/` (Vercel); `docs/AGENTS.md`; data model in CLAUDE.md updated. Smoke test of page_change (30 s, scratch folder): 79,237 events, all with `page_id`, 1,350 with `revision.revert`. `tests/local_spark_check.py` ran the whole Spark chain and every Spark SQL file on one recentchange file + that sample without errors | Sample numbers are smoke-test only, not results. Board restricted to Wikipedia language editions (`is_wikipedia`): Wikifunctions / Wikidata / testwiki dominated the raw ranking. `06_board_value.sql` counts only edits still live at window end |
| Nov 28 | Databricks Free Edition workspace created. Test cell in Databricks: `requests.get` to stream.wikimedia.org returned HTTP 200 with recentchange events, so collection moved INTO the scheduled Databricks job: new task `01_collect.py` (runs `collector.py` for both streams on local disk, lands finished files and the saved position in the volume) and `06_load_atlas.py`; notebooks renumbered 00 to 06; `job.json` now has a 3-hourly schedule (created paused); `databricks/deploy.ps1` uploads the code; GitHub workflow is now a manual fallback | Atlas reachability from Databricks not yet tested (06_load_atlas reports it either way) |
| Nov 28 | Deployed code to the Databricks workspace (`databricks/deploy.ps1`); `00_setup` created schema and volumes; recentchange history upload started. Validation (scratch script, not a slide number): on 2026-11-22 14:00 to 17:00 UTC, 262,512 of 262,514 recentchange edits matched a page_change event on (wiki, rev_id); of 2,549 tag reverts the comment regex caught 743; manual reverts 36 of 1,284 caught; 86 regex hits were not tag reverts (`undo` matches inside "Fundort", "Segundo") | Final numbers to come from `queries/04_regex_vs_tags.sql` on the full data |
| Nov 29 | page_change backfill done (`RUN END reason=caught_up`): 12,383,160 events, 62 files, 2026-11-22T04:57Z to 2026-11-29T03:19Z, 0 malformed. Uploaded to the volume; collector positions for both streams copied to `landing/_state/` (laptop collector retired). First full cloud build, run by hand: `bronze_events` 64,386,426 rows / 324 files and `bronze_page_change` 12,383,160 / 62 (both equal the collector totals); `silver_edits` 64,386,425 distinct events (1 duplicate removed), 11,541,002 with a page_change match, 229,423 reverts; `silver_revert_links` by source: tag manual 101,624 (60,325 self), rev_old 71,925, tag undo 50,840, tag rollback 31,413 (649 self), comment 22,536; `gold_page_window` 29,579,596 page-hours, 103,326 flagged, 2,186 edit wars; busiest wiki-hour enwiki 2026-11-17 00:00 UTC with 50,872 edits (46,045 bot). `05_export`: 61,479 truth rows for flagged-window edits. `06_load_atlas` ran from Databricks: 16,393 flagged page-windows in Atlas; live board on Vercel shows them (top: enwiki "Hua Mei (giant panda)", 24 reverts by 8 users). `edits_day` loaded for enwiki 2026-11-25: 445,117 events. Job `wikiwatch-pipeline` created, schedule every 12 h | Fixed in 05_export: embedded edit array clashed with the `edits` count column. Burst reason now shown only when the real baseline is at least the 1/24 floor (the floor alone produced "168x"). Schedule set to 12 h to stay inside the Free Edition quota |
| Nov 29 | First scheduled-job run (manual trigger) succeeded in 17 min 27 s, all 6 tasks: cloud collector resumed with continuity OK on every topic (recentchange 801,657 events, page_change 193,139); Atlas reloaded (17,247 docs). `databricks/07_queries.py` ran all 11 Spark SQL statements; results saved in `eda/output/query_results/` and used in `docs/recording_outline.md` | Next: ask it twice (`queries/ask_it_twice.py`), Claude labeling, slides, recording, zip |
| Dec 6 | Scheduled job ran every 12 h since Nov 29 (latest Atlas load 2026-12-06 12:27 UTC, 19,696 docs). Re-ran `07_queries` on data through 2026-12-06 12:15 UTC; new `queries/09_scale.sql` (layer sizes, revert links by source, busiest wiki-hour, run via the SQL warehouse): bronze_events 85,863,830, bronze_page_change 24,081,217, silver_edits 85,863,829 distinct, 364,213 reverts, gold_page_window 39,244,810 (156,149 flagged, 3,456 edit wars), revert links 468,684. Results in `eda/output/query_results/`; `docs/recording_outline.md` refreshed | Next: ask it twice, Claude labeling, slides, recording, zip |
| Dec 6 | Ask it twice (`eda/output/ask_it_twice_2026-11-25.md`): Spark, MQL and DuckDB agree on 254,579 enwiki edits and all 24 hours. Claude labeled 100 edits blind; `ai/score_labels.py` scored 81 (precision 1.000, recall 0.500, AUC 0.920). Final deck (17 slides, no speaker notes, built by `docs/deck/build_deck.js`) and recording script; video recorded. README rewritten for submission | Next: push, make the repo public, zip, submit by Dec 11; pause the Databricks schedule after grading |
