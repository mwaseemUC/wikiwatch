# WikiWatch: recording script (about 10 minutes)

This is the full guide for the recording: what to set up, what to show on screen, and what to say for each slide.
The submitted deck has no speaker notes; everything is here.

The talk follows one story: **the problem, what I built, what the data taught me, does it work, what it means.**
Each slide's words lead into the next slide, so read it as one presentation, not 16 separate notes.

Every number below matches the deck and comes from `eda/output/eda_summary.md`, `eda/output/query_results/`,
`eda/output/ask_it_twice_2026-11-25.md`, `ai/output/score_labels_2026-12-06.md` or the README progress log.

## How to use this script

- **Show** is what should be on screen. **Do** is an action during the slide. **Say** is what you read out.
- Speak like you're presenting to the class: about 150 words a minute, natural pauses between slides.
- You don't have to read word for word. Keep the numbers exact; the wording around them can be your own.
- Total target: about 10 minutes, including about 2 minutes of live demos.

## Before you press record

1. **Secrets off screen.** Close `.env` and any terminal or window that shows a connection string or token. Do not
   open Atlas "Connect" dialogs, Databricks secrets, or Vercel environment variables while recording.
2. **Open these, in this order** (so you can switch with Alt+Tab or browser tabs):
   - Tab 1: `WikiWatch Final.pptx` in slideshow mode (or the PDF full screen).
   - Tab 2: Databricks, Jobs & Pipelines > `wikiwatch-pipeline` > Runs. Make sure the latest run is green.
   - Tab 3: https://wikiwatch-dashboard.vercel.app/ loaded and showing the board.
   - Window 4: VS Code with this project open and the Claude Code panel ready. Check the `mongodb` MCP server
     shows as connected (run `/mcp` in Claude Code if unsure).
3. **Warm up the demos once** before recording: load the board, type "vandalism" in its search box, and run the
   Claude prompt from slide 15 once, so nothing is cold.
4. **Recorder:** Zoom (share screen, record to computer) or the Windows Snipping Tool screen recorder. Record the
   whole screen with microphone on. Export as MP4.
5. Silence notifications (Windows Focus / Do not disturb).

## The story at a glance

| Part | Slides | What the audience should take away | Time |
|---|---|---|---|
| The problem | 1 to 3 | Vandalism stays live; patrollers need to know where to look. Here's the result up front | 1:40 |
| The data and what it taught me | 4 to 7 | A live firehose of edits, hard to collect, full of surprises that shaped the design | 2:25 |
| What I built | 8 to 11 | One cloud pipeline, a clean data model, efficient queries, and proof it runs and is right | 2:35 |
| Does it work | 12 to 14 | Revert tags matter, risky edits stay live, and the board finds them 13x better than chance | 2:10 |
| AI and what it means | 15 to 16 | Claude is a precise second check; limits and next steps | 1:45 |

Demos: slide 11 (Databricks job), slide 14 (live board and Atlas Search), slide 15 (Claude Code with the MongoDB MCP server).

---

# Part 1: The problem

## Slide 1: Title (0:20)

**Show:** slide 1 (title, three stat cards).

**Say:**
Hi everyone, I'm Mohammed Afnan Waseem, and this is WikiWatch. It watches every edit on Wikipedia as it happens
and tells volunteers which pages are under attack right now, so bad edits come down sooner. I'll cover the problem,
what I built, what the data taught me, and whether it works.
## Slide 2: The problem (0:45)

**Show:** slide 2. Point at the board card on the right when you get to the example pages.

**Say:**
Anyone can edit Wikipedia at any hour, so vandalism goes live instantly and stays live until a volunteer notices
it. And search engines and AI models read Wikipedia too, so a bad edit travels.
In my data, an edit that someone else reverted had been live a median of 68 minutes, and over half stayed up more
than an hour. Patrollers can't watch millions of pages; they need to know where to look first.
That's WikiWatch. On the right are real pages from the live board: a reality show page with 61 temporary-account
edits in one hour, and the Kurdish article on Albert Einstein with 20 reverts in an hour.
## Slide 3: The answer in one slide (0:35)

**Show:** slide 3 (four answer cards). Point at each card as you mention it.

**Say:**
Here's where we're headed. If a patroller only checks the board's top 20 pages each hour, do they find more live
vandalism than at random? Over 683 hours: 11.8 percent of board pages held a still-live bad edit, against 0.9 percent
at random. About 13 times better, and a median of 1 hour 45 minutes before the revert.
Two more results: the usual revert detection catches only 31.1 percent of reverts, and every edit Claude called
vandalism really was reverted. Let's see how I got there.
---

# Part 2: The data and what it taught me

## Slide 4: The data (0:35)

**Show:** slide 4. Number cards first, then point at the dark code panel when you mention the revert tag.

**Say:**
The data is Wikimedia EventStreams: a free, public, live stream of every change on every wiki. I used two feeds.
recentchange is the firehose, about 36 events a second, 85.9 million events from November 8 to December 6.
page_change has the same edits plus MediaWiki's revert tag, shown here: undo, rollback or manual, and which revisions
it undid. Joining them on wiki and revision id gives me ground truth in every language. And since the data never stops,
the pipeline is built on Spark Structured Streaming.
## Slide 5: What made it hard (0:35)

**Show:** slide 5 (three challenge cards). Move from card to card as you go.

**Say:**
Three things made this hard. First, the stream only keeps about seven days, so the collector saves its position
and always resumes where it stopped, checking for gaps in each data-center topic. Second, resuming can repeat events,
so silver dedupes with a MERGE; it found exactly one duplicate. Third, everything is on free tiers: I tested early that
Databricks could reach the stream, and Atlas only has 512 megabytes, so it gets just the hot slice.
## Slide 6: EDA, shape and distributions (0:35)

**Show:** slide 6. Stat cards first, then the left chart (events per second by hour), then the right chart
(edit size, log scale).

**Say:**
Before designing anything, I explored three weeks in DuckDB: 64.4 million events, 853 wikis, 26.8 million pages
and 621,406 users. The feed never stops, not one empty hour, between about 31 and 42 events a second. 43.3 percent of
events are bots, and only half are edits.
On the right, edit sizes have a heavy tail, up to about 2 megabytes removed at once. I expected vandalism there, but it
was bots archiving pages and people cleaning up their own.
## Slide 7: What EDA changed (0:40)

**Show:** slide 7 (six cards). For each one, read the finding, then point at the orange decision under it.

**Say:**
And almost every surprise changed the design. Pages have no id in this feed, so a page is wiki plus title. There
were zero IP edits; anonymous editors now get temporary accounts, so that's what anonymous means here. Only a quarter
of reverts name the edit they undo, and the regex only reads English, so I switched to revert tags. 13 percent are
self-reverts, so the score ignores them. Bots and Commons dominate, so the board covers Wikipedias without bots. And
bytes removed count on a log scale, so one huge archive edit can't top the board.
---

# Part 3: What I built

## Slide 8: Architecture (0:45)

**Show:** slide 8. Trace the boxes left to right with the cursor as you name each step, then the three cards below.

**Say:**
Here's what I built: one scheduled Databricks job, serverless, flowing left to right. The collector runs in the
cloud. Bronze loads new files with Auto Loader and streaming. Silver cleans, dedupes and attaches the revert tags. Gold
scores every page each hour against its own seven-day baseline, plus a five-minute streaming view and the ground truth.
The top pages go to MongoDB Atlas with Atlas Search, and a Vercel app shows the board.
Each store fits its use: Delta for full history that Spark scans, Atlas for one document per flagged page with expiry
and search, DuckDB for checks on raw files.
## Slide 9: Data model (0:30)

**Show:** slide 9 (layer table). Go row by row, and end on the attack score formula at the bottom.

**Say:**
Four layers, each with one check. Bronze matches the collector's counts exactly. Silver is deduped and links
every revert to the edits it undid. Gold holds the attack score at the bottom: reverts weigh most, plus temporary
accounts, extra reverters, bytes removed and how unusual the hour is. And the ground truth never goes to Atlas, so
neither the board nor Claude can see the answer.
## Slide 10: Queries and performance (0:35)

**Show:** slide 10. Left card while you talk about the queries, right cards while you talk about performance.

**Say:**
The analysis is Spark SQL in the repo, plus MQL on Atlas: joining the two feeds, linking reverts to revision
ranges, ranking pages per hour with window functions, and replaying the board against random pages.
To fit a free tier: tables are partitioned by date so updates touch only recent days, reverts link with a simple join
instead of a range join, and Auto Loader reads only new files. A full run took 17 minutes 27 seconds.
## Slide 11: It runs, and it is right (0:45)

**Show:** slide 11 for a moment, then the demo, then back to slide 11 for the "ask it twice" cards.

**Do (demo 1, about 20 seconds):**
1. Switch to the Databricks tab (Jobs & Pipelines > `wikiwatch-pipeline` > Runs).
2. Point at the list of successful runs, 12 hours apart.
3. Click the latest run to show the six green tasks: collect, bronze, silver, gold, export, load_atlas.
4. Switch back to the deck.

**Say (on the slide, before switching):**
Let me show you that it really runs.

**Say (during the demo):**
This is the job in Databricks. It runs every 12 hours on its own, laptop off, six tasks,
all green. 12 hours keeps it inside the free quota.

**Say (back on the slide, pointing at the three 254,579 cards):**
And the numbers are right. I asked one question
three separate ways: English Wikipedia edits per hour on November 25, in Spark SQL, MQL and DuckDB. All three say
254,579, and all 24 hours match.
---

# Part 4: Does it work?

## Slide 12: Why revert tags (0:30)

**Show:** slide 12. Point at the enwiki bar at the top, then the bars near zero at the bottom, then the three cards.

**Say:**
Now the findings. Of 269,742 tagged reverts, an English regex finds only 31.1 percent. It's 92 percent precise,
but blind: 65.2 percent on English, 1.4 on French, 0.4 on Russian, and 2 out of 18,845 on Welsh. Without the tags,
this would only work in English.
## Slide 13: Who gets reverted (0:30)

**Show:** slide 13. The chart first (top bar against bottom bar), then the three cards.

**Say:**
Who gets reverted? Temporary-account edits, 21.6 percent of the time, against 0.76 percent for experienced
editors: 28.5 times less. They're caught faster too, 19 minutes against 3 hours 41. But 51.2 percent of reverted
edits stay live over an hour. That long tail is what WikiWatch is for.
## Slide 14: Does the board help? (1:10)

**Show:** start on slide 14, switch to the live board for the demo, then come back to slide 14 for the numbers.

**Do (demo 2, about 30 seconds):**
1. Switch to the board tab (https://wikiwatch-dashboard.vercel.app/).
2. Point at the top rows: page title, attack score and reasons.
3. Click one page row to expand it and show its embedded edits (editor, comment, bytes).
4. Type `vandalism` in the search box at the top ("Search edit comments and titles (Atlas Search)") and press Enter.
   Point at the matching results.
5. Switch back to slide 14.

**Say (during the demo):**
Here's the live board. Each row is a page under attack, with its score and reasons.
Click one, and you see the edits behind it. And this search box runs Atlas Search over titles and comments.

**Say (back on the slide):**
Does it help? I replayed every hour: the board's top 20 against 20 random pages. How
many held an edit someone else reverted after that hour, one a patroller could have caught sooner? Board: 11.8 percent.
Random: 0.9. That's 3,562 bad edits against 153, a median of 1 hour 45 minutes before the revert.
The honest limit: 20 pages an hour covers 2.5 percent of these edits. It's where to start, not a complete net.
---

# Part 5: AI, and what it all means

## Slide 15: AI step (1:05)

**Show:** start on slide 15, switch to VS Code for the demo, then come back to slide 15 for the scores.

**Do (demo 3, about 40 seconds):**
1. Switch to VS Code, Claude Code panel.
2. Type this prompt:
   `Using the mongodb MCP server, what are the five highest-scoring flagged pages in the latest hour, and why?`
3. Let it run. Point at the MCP tool calls (`find` or `aggregate` on `wikiwatch.flagged_pages`) as they appear, then
   at the answer. If it asks to approve a tool call, approve it yourself on screen.
4. Make sure no connection string is visible in the output, then switch back to slide 15.

**Say (on the slide, before switching):**
Last, the AI step.

**Say (during the demo):**
Here Claude Code queries Atlas through the MongoDB MCP server, as a read-only user,
and explains why these pages were flagged.

**Say (back on the slide):**
To test its judgment, Claude sampled 100 edits on 27 wikis, read only each edit's
diff, and labeled them blind, with no page history. A script scored them against real reverts. Of 81 with ground truth,
Claude called 12 vandalism, and all 12 were reverted: precision 1.0, recall 0.5, AUC 0.92. Simple rules stay under 0.4
precision. Caveats: a revert is a proxy, and 81 is small. But Claude makes a precise second opinion.
## Slide 16: Conclusions (0:40)

**Show:** slide 16 (three columns). What works, then Limits, then Next. End on the links line.

**Say:**
To wrap up: vandalism stays live because volunteers don't know where to look. WikiWatch watches every edit
and points them at live vandalism 13 times better than chance, a median of 1 hour 45 minutes before the revert.
Revert tags were essential, and Claude is a precise second check.
The limits: 20 pages an hour, tags only from November 22, and revert as a proxy. Next: run it every few minutes,
show Claude's label on the board, and add longer baselines. The board is live and the code is on GitHub. Thank you.
---

## If a demo fails

- **Databricks page slow or logged out:** skip it and say "the job runs on its own every 12 hours"; the slide already
  shows the run facts.
- **Board slow:** refresh once. If it still fails, stay on slide 14; the numbers are on the slide.
- **MCP not connected or slow:** say "here Claude would query Atlas through the MCP server" and move on to the scores.
  Do not paste or show the connection string to fix it during the recording.

## After recording

- Watch it once: check that no `.env`, URI, password or token appears in any frame.
- Export as MP4 (or keep the Zoom recording link) and submit with the GitHub link and the zip.
