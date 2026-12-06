# WikiWatch: recording script (about 10 minutes)

Read at a normal pace (about 130 words a minute). Times are targets, not limits. Lines in *[brackets]* are actions,
not words to say. Every number matches the deck and comes from `eda/output/query_results/`,
`eda/output/ask_it_twice_2026-11-25.md` or `ai/output/score_labels_2026-12-06.md`.

Before recording: close `.env` and any window that shows a connection string. Open three browser tabs:
the deck, the Databricks job page (Jobs & Pipelines > wikiwatch-pipeline > Runs), and wikiwatch-dashboard.vercel.app.

## Slide 1: Title (0:30)

Hi, I'm Mohammed Afnan Waseem, and this is WikiWatch, my final project for Scalable Data Systems.
WikiWatch is a live board of Wikipedia pages under attack, and I checked it against what really happened: real reverts.
Over four weeks it processed almost 86 million edit events. Its top pages hold a still-live bad edit 13.1 times as
often as random pages, and when Claude read the edits and called something vandalism, it was right every time it was checked.

## Slide 2: The problem (0:50)

Wikipedia is edited around the clock by anyone. When someone vandalizes a page, the damage stays live until a volunteer
notices and reverts it. That matters to patrollers, and to every search engine and AI pipeline that reads Wikipedia.
In my data, an edit that someone else later reverted stayed live a median of 68 minutes, and over half stayed live more than an hour.
So the question is triage: where should a patroller look first?
On the right is the answer as a product: real pages from the live board in the last 24 hours. A Hindi reality show page
with 61 temporary-account edits in one hour, a user talk page with 15 reverts by 9 different people,
and the Kurdish Wikipedia article on Albert Einstein with 20 reverts in an hour.

## Slide 3: The answer in one slide (0:40)

Here are the results up front. Backtested over 683 hours, 11.8 percent of the board's top 20 pages held a bad edit
that was still live, against 0.9 percent for random pages. The board shows that page a median of 1 hour 45 minutes
before someone reverts the edit. An English comment regex, the usual way to find reverts, catches only 31.1 percent
of them, so I used MediaWiki's own revert tags. And Claude's vandalism calls had a precision of 1.0.
The rest of the talk shows how I got these numbers.

## Slide 4: The data (0:40)

The data is two free public feeds from Wikimedia EventStreams. recentchange has every edit on every wiki: 85.9 million
events from November 8 to December 6. page_change has the same edits with MediaWiki's revert tag: was this edit an
undo, a rollback or a manual revert, and which revisions did it undo. I join the two on wiki and revision id, which
works the same in every language. One check I'm proud of: the bronze tables hold exactly as many rows as the collector
wrote, so nothing was lost or doubled across many resumed runs.

## Slide 5: Architecture (0:50)

Everything runs as one scheduled Databricks job on Free Edition, serverless. Task one runs my collector in the cloud,
resuming from a position saved in a Unity Catalog volume. Bronze uses Auto Loader with Structured Streaming. Silver
dedupes with a MERGE and joins the revert tags. Gold builds hourly page scores with a seven-day baseline, a five-minute
streaming table with a watermark, and the ground truth. Then the top flagged pages go to MongoDB Atlas with a search
index, and a Vercel board reads Atlas with a read-only user. Off to the side: Claude Code reads Atlas through the
MongoDB MCP server, and I check the counts in three different engines. All the code, SQL and the agent skill are on GitHub.

## Slide 6: Data model (0:40)

The data model has four layers, and each has one job and one check. Bronze keeps the raw JSON exactly as delivered.
Silver types it, dedupes it and links every revert to the edits it undid. Gold aggregates to page-hours with an attack
score: reverts weigh most, plus temporary-account edits, extra reverting users, bytes removed and how unusual the hour
is for that page. Self-reverts are excluded. The hot layer in Atlas holds only the top flagged Wikipedia pages per hour,
for eight days, and the ground truth never goes there, so neither the board nor Claude can see the answer.

## Slide 7: It runs, and it is right (0:50)

*[Switch to the Databricks job tab: show the run history and one run's six green tasks. Then come back.]*

Here is the job's run history. The first run did all six tasks in 17 minutes 27 seconds, and since then it has run every
12 hours with my laptop off. I chose 12 hours to stay inside the Free Edition compute quota; on a paid tier the same
code could run every few minutes.
To check correctness, I asked one question three ways: edits per hour on English Wikipedia on November 25, in Spark SQL,
in MQL on Atlas, and in DuckDB on the raw files. All three say 254,579, and all 24 hours match exactly.

## Slide 8: Why revert tags (0:50)

This is why the professor's suggestion to use revert tags mattered. Of 269,742 tagged reverts, an English regex on the
edit comment finds only 31.1 percent. It is precise when it fires, 92 percent, but it is blind: it finds 65.2 percent on
English Wikipedia, 1.4 percent on French, 0.4 percent on Russian, and on Welsh it found 2 out of 18,845.
Manual reverts are the worst case, 3.3 percent, because they have no standard comment. And 58.7 percent of manual
reverts are people undoing their own edits, which is why the score ignores self-reverts.

## Slide 9: Who gets reverted (0:40)

Who gets reverted? Edits from temporary accounts, which replaced IP editing, are reverted 21.6 percent of the time.
For editors with more than a thousand edits it is 0.76 percent, a ratio of 28.5. Those edits also get caught faster:
the median is 19 minutes for temporary accounts and 3 hours 41 minutes for registered editors. Overall the median is
68 minutes, 16.9 percent are gone within a minute, but 51.2 percent stay live more than an hour. That long tail is
what the board is for.

## Slide 10: Where the fights are (0:35)

Edit wars, meaning three or more reverts by at least two people in one hour, showed up in 3,456 page-hours out of
39.2 million. They come back to the same pages, and some of the most fought-over pages are Wikipedia's own vandalism
reporting pages. One detail: one user reverted their own edits 33 times in five minutes. The five-minute streaming
table sees it, and the score correctly ignores it, because nobody else was involved.

## Slide 11: Does the board help? (0:50)

*[Optional: switch to the live board tab, show the top rows and one page's embedded edits, then come back.]*

Does the board actually help? I replayed every hour: take the board's top 20 pages and 20 random pages from the same
hour, and ask how many hold an edit that someone else reverted after the hour ended, so a patroller looking at the
board could have caught it sooner. The board: 11.8 percent. Random: 0.9 percent. The board showed 3,562 of these
edits against 153, a median of 1 hour 45 minutes before the revert. The honest limit is recall: 20 pages an hour
covers 2.5 percent of all such edits. It tells you where to start, not everything to fix.

## Slide 12: AI step (0:50)

For the AI step, Claude Code connected to Atlas through the MongoDB MCP server as a read-only user. It sampled 100
edits from flagged pages on 27 wikis, read each edit's own diff, and labeled it blind: no page history, no later
revisions. A script then scored the labels against real reverts. 81 edits had ground truth, and 24 were really reverted.
Claude called 12 edits vandalism, and all 12 had been reverted: precision 1.0, recall 0.5, and an AUC of 0.92.
Simple rules like "temporary account" have precision under 0.4. The caveats: a revert is only a proxy for vandalism,
and 81 edits is a small sample.

## Slide 13: Conclusions (0:40)

To wrap up: WikiWatch is a cloud pipeline on Databricks, MongoDB Atlas and Vercel that points patrollers at live
vandalism a median of 1 hour 45 minutes before it gets reverted. Revert tags were essential, and Claude works well as a precise second check.
The limits are low recall at 20 pages an hour, tags only from November 22, and revert as a proxy.
Next steps: run the job every few minutes on a paid tier, show Claude's label next to each edit on the board,
and add longer baselines from the Wikimedia dumps. The board and all the code are linked here. Thank you.
