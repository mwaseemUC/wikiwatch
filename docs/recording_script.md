# WikiWatch: recording script (about 11 minutes)

Read at a normal pace (about 135 words a minute). Times are targets. Lines in *[brackets]* are actions, not words.
Every number matches the deck and comes from `eda/output/eda_summary.md`, `eda/output/query_results/`,
`eda/output/ask_it_twice_2026-11-25.md`, `ai/output/score_labels_2026-12-06.md` or the README progress log.

Before recording: close `.env` and anything that shows a connection string. Open: the deck, the Databricks job page
(Jobs & Pipelines > wikiwatch-pipeline > Runs), wikiwatch-dashboard.vercel.app, and VS Code with Claude Code in this
project (the `mongodb` MCP server connected, read-only).

## Slide 1: Title (0:25)

Hi, I'm Mohammed Afnan Waseem, and this is WikiWatch: a live board of Wikipedia pages under attack, checked against
what really happened, which is real reverts. Over four weeks it processed almost 86 million edit events. Its top pages
hold a still-live bad edit 13.1 times as often as random pages, and every edit Claude called vandalism had really been reverted.

## Slide 2: The problem (0:40)

Wikipedia is edited around the clock by anyone, and vandalism stays live until a volunteer notices it. That matters to
patrollers, and to every search engine and AI pipeline that reads Wikipedia. In my data, an edit that someone else
later reverted stayed live a median of 68 minutes, and over half stayed live more than an hour.
So the question is triage: where should a patroller look first?
On the right are real pages from the live board: a reality show page with 61 temporary-account edits in an hour,
and the Kurdish Wikipedia article on Albert Einstein with 20 reverts in an hour.

## Slide 3: The answer in one slide (0:30)

The results up front. Backtested over 683 hours, 11.8 percent of the board's top 20 pages held a bad edit that was
still live, against 0.9 percent for random pages, and the board shows it a median of 1 hour 45 minutes before the revert.
An English comment regex finds only 31.1 percent of reverts, so I used MediaWiki's revert tags.
And Claude's vandalism calls had a precision of 1.0.

## Slide 4: The data (0:35)

The data is two free public feeds from Wikimedia EventStreams: no key, CC BY-SA. recentchange has every edit on every
wiki, about 36 events a second around the clock: 85.9 million events from November 8 to December 6. page_change has
the same edits with MediaWiki's revert tag: undo, rollback or manual, and which revisions it undid. I join them on
wiki and revision id. It is a stream that never stops, which is why it goes through Spark Structured Streaming.

## Slide 5: What made it hard (0:45)

Three things made this hard. First, the stream only keeps about seven days, so I started early and the collector
always resumes from a saved position. The stream merges two data-center topics, and a quiet one once made the collector
stop early, so it now tracks each topic and checks continuity on every resume. Second, resuming can deliver an event
twice, so silver dedupes with a MERGE: it found exactly one. Third, the free tiers: I tested first that Databricks
Free Edition could reach the stream, and Atlas has 512 megabytes, so Atlas only gets the hot slice.

## Slide 6: EDA, shape and distributions (0:40)

Exploratory analysis ran in DuckDB on the first three weeks: 64.4 million events across 853 wikis, 26.8 million pages
and 621,406 users. The feed never stopped: zero empty hours, between 31 and 42 events a second depending on the hour.
43.3 percent of events are bots, and only half are edits; most of the rest is category bookkeeping.
Edit sizes have a heavy tail, up to about 2 megabytes removed in one edit, and those giants are bots archiving pages,
not vandals.

## Slide 7: What EDA changed (0:45)

Each surprise changed the design. page_id is missing on 100 percent of recentchange rows, so pages are keyed on wiki
and title. There were zero IP edits: anonymous editing now happens through temporary accounts, so that is what
"anonymous" means here. Only about a quarter of reverts name the revision they undo, and the regex only reads English,
which pushed me to revert tags. 13 percent of reverts are self-reverts, so the score ignores them. Commons and Wikidata
dominate the volume and bots are 43 percent, so the board covers Wikipedias and leaves bots out.

## Slide 8: Architecture (0:40)

Everything runs as one scheduled Databricks job on Free Edition, serverless. Task one runs the collector in the cloud.
Bronze uses Auto Loader with Structured Streaming. Silver dedupes and joins the tags. Gold builds hourly page scores
with a seven-day baseline, a five-minute streaming table with a watermark, and the ground truth. The top flagged pages
go to MongoDB Atlas with Atlas Search, and a Vercel board reads them read-only. Each store fits its access pattern:
Delta for full-history scans in Spark, Atlas for one document per flagged page with a TTL and search, DuckDB for
checks on the raw files.

## Slide 9: Data model (0:30)

Four layers, each with one job and one check. Bronze is raw and matches the collector's counts exactly. Silver is typed
and deduped, and links every revert to the edits it undid. Gold holds page-hours with the attack score: reverts weigh
most, plus temporary-account edits, extra reverting users, bytes removed and how unusual the hour is.
Atlas holds only the hot slice, and the ground truth never goes there, so neither the board nor Claude can see the answer.

## Slide 10: Queries and performance (0:45)

The analysis is a set of Spark SQL queries in the repo, plus MQL on Atlas. They join the two feeds on revision id, link
reverts to revision ranges, rank pages per hour with window functions, compute trailing seven-day baselines, and replay
the board against a random baseline. For performance: tables are partitioned by date, so the MERGEs and the incremental
gold rebuild touch only recent partitions; the revert link is an equi-join on wiki and title, not a range join; and
Auto Loader checkpoints mean each run reads only new files. The first full run took 17 minutes 27 seconds.

## Slide 11: It runs, and it is right (0:45)

*[Switch to the Databricks job tab: the run history, then one run's six green tasks. Come back.]*

Here is the run history. It runs every 12 hours with my laptop off; 12 hours keeps it inside the free quota, and the
same code could run every few minutes on a paid tier.
To check correctness, I asked one question three ways: edits per hour on English Wikipedia on November 25, in Spark SQL,
MQL on Atlas and DuckDB on the raw files. All three say 254,579, and all 24 hours match.

## Slide 12: Why revert tags (0:40)

This is why revert tags mattered. Of 269,742 tagged reverts, the English regex finds only 31.1 percent. It's 92 percent
precise when it fires, but blind: 65.2 percent on English, 1.4 percent on French, 0.4 percent on Russian, and 2 out
of 18,845 on Welsh. Manual reverts are the worst at 3.3 percent, and 58.7 percent of them are self-reverts.

## Slide 13: Who gets reverted (0:35)

Temporary-account edits are reverted 21.6 percent of the time; for editors with over a thousand edits it's 0.76 percent,
28.5 times less. They're also caught faster: a median of 19 minutes against 3 hours 41 minutes for registered editors.
But 51.2 percent of all reverted edits stay live more than an hour. That long tail is what the board is for.

## Slide 14: Does the board help? (1:00)

*[Switch to the live board. Show the top rows and open one page's edits. Then type a word such as "vandalism" in the
search box to run Atlas Search over titles and edit comments. Come back.]*

This is the live board, refreshed by the job, and the search box runs Atlas Search over titles and edit comments.
Does it help? I replayed every hour: the board's top 20 pages against 20 random pages from the same hour. How many hold
an edit that someone else reverted after the hour ended, one a patroller could have caught sooner? The board: 11.8
percent. Random: 0.9 percent. 3,562 such edits against 153, shown a median of 1 hour 45 minutes before the revert.
The honest limit is recall: 20 pages an hour covers 2.5 percent of these edits. It's where to start, not everything.

## Slide 15: AI step (1:00)

*[Switch to Claude Code. Ask: "Using the mongodb MCP server, what are the five highest-scoring flagged pages in the
latest hour, and why?" Let it run the read-only query and answer. Come back.]*

Here Claude Code is querying Atlas live through the MongoDB MCP server, as a read-only user. For the evaluation, it
sampled 100 edits on 27 wikis, read each edit's own diff and labeled it blind: no page history, no later revisions.
A script scored the labels against real reverts. 81 edits had ground truth. Claude called 12 vandalism, and all 12 had
been reverted: precision 1.0, recall 0.5, AUC 0.92, while simple rules like "temporary account" stay under 0.4 precision.
The caveats: a revert is only a proxy, and 81 edits is a small sample.

## Slide 16: Conclusions (0:35)

To wrap up: WikiWatch is a cloud pipeline on Databricks, MongoDB Atlas and Vercel that points patrollers at live
vandalism a median of 1 hour 45 minutes before it gets reverted. Revert tags were essential, and Claude works as a
precise second check. The limits: low recall at 20 pages an hour, tags only from November 22, and revert as a proxy.
Next: run more often on a paid tier, show Claude's label on the board, and add longer baselines. Thank you.
