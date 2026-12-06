# WikiWatch: recording script (about 12 minutes)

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
- Total target: about 12 minutes, including about 2.5 minutes of live demos.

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
| The problem | 1 to 3 | Vandalism stays live; patrollers need to know where to look. Here's the result up front | 2:00 |
| The data and what it taught me | 4 to 7 | A live firehose of edits, hard to collect, full of surprises that shaped the design | 3:00 |
| What I built | 8 to 11 | One cloud pipeline, a clean data model, efficient queries, and proof it runs and is right | 3:15 |
| Does it work | 12 to 14 | Revert tags matter, risky edits stay live, and the board finds them 13x better than chance | 2:30 |
| AI and what it means | 15 to 16 | Claude is a precise second check; limits and next steps | 1:45 |

Demos: slide 11 (Databricks job), slide 14 (live board and Atlas Search), slide 15 (Claude Code with the MongoDB MCP server).

---

# Part 1: The problem

## Slide 1: Title (0:25)

**Show:** slide 1 (title, three stat cards).

**Say:**
Hi everyone, I'm Mohammed Afnan Waseem, and this is my final project, WikiWatch.
In one sentence: WikiWatch watches every edit on Wikipedia as it happens and tells volunteers which pages are under
attack right now, so bad edits come down sooner.
In the next few minutes I'll walk you through the problem, how I built it, what the data taught me along the way,
and whether it actually works, because I tested it against what really happened.

## Slide 2: The problem (0:55)

**Show:** slide 2. Point at the board card on the right when you get to the example pages.

**Say:**
Let's start with the problem. Anyone can edit Wikipedia, at any hour. That's its strength, but it also means
vandalism goes live instantly, and it stays live until a volunteer happens to notice it and revert it.
And it's not just Wikipedia's problem anymore. Search engines, assistants and AI models all read Wikipedia, so a bad
edit can travel well beyond the page.
How long does it stay up? In my data, when someone else reverted an edit, it had been live for a median of 68 minutes,
and more than half stayed live over an hour.
The volunteers who patrol for this can't watch millions of pages. What they need is triage: where to look first.
That's what WikiWatch gives them. On the right are real pages from my live board: a reality show page that got 61 edits
from temporary accounts in one hour, and the Kurdish Wikipedia article on Albert Einstein, with 20 reverts in one hour.
Those are the pages you'd want a patroller looking at.

## Slide 3: The answer in one slide (0:40)

**Show:** slide 3 (four answer cards). Point at each card as you mention it.

**Say:**
Before I show you how it works, here's where we're headed.
The question I cared about was simple: if a patroller only looks at the board's top 20 pages each hour, do they find
more live vandalism than if they picked pages at random? I replayed 683 hours to find out. On the board's top 20,
11.8 percent of pages had a bad edit still sitting there. On random pages, 0.9 percent. That's about 13 times better,
and the board points at it a median of 1 hour 45 minutes before anyone reverts it.
Two other results shaped the project. The usual way to detect reverts, reading the edit comment, catches only 31.1
percent of them, so I had to find a better signal. And when I asked Claude to judge edits, every edit it called
vandalism really had been reverted. I'll come back to each of these.

---

# Part 2: The data and what it taught me

## Slide 4: The data (0:45)

**Show:** slide 4. Number cards first, then point at the dark code panel when you mention the revert tag.

**Say:**
So where does the data come from? Wikimedia publishes a live public stream of every change on every wiki, called
EventStreams. It's free, needs no key, and it's licensed CC BY-SA. I used two feeds from it.
The first, recentchange, is the firehose: every edit, in every language, about 36 events a second, day and night.
From November 8 to December 6 that's 85.9 million events.
The second, page_change, describes the same edits, but it carries something recentchange doesn't: MediaWiki's own
revert tag, shown here. It says whether an edit was an undo, a rollback or a manual revert, and exactly which revisions
it undid. Joining the two feeds on wiki and revision id gives me reliable ground truth for what got reverted, in every
language.
And because this data never stops arriving, it's a natural fit for streaming, which is why the pipeline is built on
Spark Structured Streaming.

## Slide 5: What made it hard (0:55)

**Show:** slide 5 (three challenge cards). Move from card to card as you go.

**Say:**
Working with a live stream was harder than it sounds, and three challenges stood out.
The first is memory. The stream only keeps about seven days, so if you miss a week, it's gone for good. I started
collecting early, and the collector always saves its position and resumes exactly where it stopped. Along the way I
found that the stream is really two data-center topics merged together, and a quiet one once fooled the collector into
stopping early. So now it tracks each topic and checks for gaps every time it resumes.
The second is repeats. When you resume a stream, you can get the same event twice. The silver layer removes duplicates
with a MERGE on the event id, and across the whole dataset it found exactly one, which tells me the resume logic works.
The third is cost: everything runs on free tiers. I checked early that Databricks Free Edition could reach the stream at
all, and since Atlas gives me only 512 megabytes, it gets just the small hot slice the board needs. The full history
stays in Delta.

## Slide 6: EDA, shape and distributions (0:45)

**Show:** slide 6. Stat cards first, then the left chart (events per second by hour), then the right chart
(edit size, log scale).

**Say:**
Before designing any scoring, I wanted to understand what this data really looks like. I explored the first three weeks
in DuckDB: 64.4 million events, across 853 wikis, 26.8 million pages and 621,406 different users.
A few things stood out. The feed never stops: there isn't a single empty hour, and as you can see on the left, the rate
only moves between about 31 and 42 events a second across the day. Bots are a huge part of it, 43.3 percent of all
events, and only about half of the events are edits at all; most of the rest is category bookkeeping.
On the right is the size of each edit, on a log scale, and it has a very heavy tail: the biggest edits remove around
2 megabytes at once. My first guess was that those would be vandalism. When I looked, they were bots archiving old
pages and people cleaning up their own pages. Not vandals.

## Slide 7: What EDA changed (0:55)

**Show:** slide 7 (six cards). For each one, read the finding, then point at the orange decision under it.

**Say:**
And that's what made the EDA worth it: almost every surprise changed a design decision.
Pages don't come with an id in this feed, so I identify a page by its wiki and title.
I expected anonymous vandals to show up as IP addresses, but there were zero IP edits. Wikipedia now gives anonymous
editors temporary accounts, so that's what "anonymous" means in WikiWatch.
Only about a quarter of reverts say which edit they undo, and the usual detection only reads English comments. That's
what pushed me to the revert tags.
13 percent of reverts are people undoing their own edit, which isn't an attack, so the score ignores them.
Commons and Wikidata dominate the volume, and bots are 43 percent, so the board focuses on Wikipedias and leaves bots out.
And since the biggest deletions turned out harmless, bytes removed count on a log scale, so one huge edit can't top the
board by itself.

---

# Part 3: What I built

## Slide 8: Architecture (0:55)

**Show:** slide 8. Trace the boxes left to right with the cursor as you name each step, then the three cards below.

**Say:**
With that understanding, here's what I built. The whole pipeline is one scheduled job on Databricks Free Edition,
running serverless, and it flows left to right.
The first task runs the collector in the cloud and pulls in the latest events. Bronze picks up the new files with
Auto Loader and Structured Streaming and stores them untouched. Silver cleans them, removes duplicates and attaches the
revert tags. Gold is where the analysis happens: an hourly attack score for every page, compared with that page's own
seven-day baseline, a five-minute streaming view, and the ground truth I use for testing. Finally, the top flagged
pages go to MongoDB Atlas with a search index, and a small web app on Vercel shows the board.
I chose each store for how it's used. Delta holds the full history, because Spark needs to scan all of it. Atlas holds
one document per flagged page, which is exactly what the board reads, with automatic expiry and full-text search.
And DuckDB lets me check results directly against the raw files.

## Slide 9: Data model (0:40)

**Show:** slide 9 (layer table). Go row by row, and end on the attack score formula at the bottom.

**Say:**
Here's the data model behind it: four layers, each with one job and one check.
Bronze is the raw data, and its row counts match exactly what the collector wrote, so nothing was lost or doubled.
Silver is cleaned and deduplicated, and it links every revert to the edits it undid.
Gold has one row per page per hour, with the attack score you see at the bottom: reverts count the most, then edits
from temporary accounts, extra people reverting, bytes removed, and how unusual this hour is for that page.
And one deliberate choice: the ground truth never goes to Atlas. So neither the board nor Claude can peek at the answer.

## Slide 10: Queries and performance (0:45)

**Show:** slide 10. Left card while you talk about the queries, right cards while you talk about performance.

**Say:**
On top of that model, I wrote the analysis as Spark SQL queries, all in the repo, plus MQL on Atlas. They join the two
feeds, link each revert to the range of revisions it undid, rank pages within each hour using window functions, compute
the seven-day baselines, and replay the board against random pages to measure whether it helps.
It also had to be fast enough for a free tier. Tables are partitioned by date, so deduplication and the gold rebuild
only touch recent days. Linking reverts uses a simple join on wiki and title instead of an expensive range join. And
Auto Loader remembers which files it has already processed, so each run reads only what's new. The first full run, over
everything, took 17 minutes 27 seconds.

## Slide 11: It runs, and it is right (0:50)

**Show:** slide 11 for a moment, then the demo, then back to slide 11 for the "ask it twice" cards.

**Do (demo 1, about 20 seconds):**
1. Switch to the Databricks tab (Jobs & Pipelines > `wikiwatch-pipeline` > Runs).
2. Point at the list of successful runs, 12 hours apart.
3. Click the latest run to show the six green tasks: collect, bronze, silver, gold, export, load_atlas.
4. Switch back to the deck.

**Say (on the slide, before switching):**
Let me show you that it really runs.

**Say (during the demo):**
This is the job in Databricks. It runs every 12 hours on its own, with my laptop off, and every run goes through the
same six tasks, all green. I picked 12 hours to stay inside the free quota; on a paid tier the same code could run
every few minutes.

**Say (back on the slide, pointing at the three 254,579 cards):**
But running isn't enough; the numbers also have to be right. So I asked one question three completely separate ways:
how many edits did English Wikipedia get each hour on November 25? Spark SQL on Delta, MQL on Atlas, and DuckDB on the
raw files. All three say 254,579, and all 24 hours match exactly.

---

# Part 4: Does it work?

## Slide 12: Why revert tags (0:45)

**Show:** slide 12. Point at the enwiki bar at the top, then the bars near zero at the bottom, then the three cards.

**Say:**
Now to the findings. Earlier I said the usual revert detection misses most reverts. Here's the evidence.
Out of 269,742 reverts that MediaWiki tagged, an English comment regex finds only 31.1 percent. When it does fire, it's
right 92 percent of the time, so it's precise, but it's blind. It finds 65.2 percent on English Wikipedia, 1.4 percent
on French, 0.4 percent on Russian, and on Welsh, 2 out of 18,845. Manual reverts are the hardest: only 3.3 percent
found, and 58.7 percent of those are people undoing their own work.
In other words, without the tags this project would only really work in English.

## Slide 13: Who gets reverted (0:40)

**Show:** slide 13. The chart first (top bar against bottom bar), then the three cards.

**Say:**
So who gets reverted? Edits from temporary accounts are reverted 21.6 percent of the time. For experienced editors, with
over a thousand edits, it's 0.76 percent: 28.5 times less. Those risky edits also get caught faster, a median of
19 minutes, against 3 hours 41 minutes for registered editors.
But here's the important part: 51.2 percent of all reverted edits stay live for more than an hour. Patrollers catch the
obvious ones quickly, but there's a long tail that just sits there. That long tail is exactly what WikiWatch is built
to shorten.

## Slide 14: Does the board help? (1:15)

**Show:** start on slide 14, switch to the live board for the demo, then come back to slide 14 for the numbers.

**Do (demo 2, about 30 seconds):**
1. Switch to the board tab (https://wikiwatch-dashboard.vercel.app/).
2. Point at the top rows: page title, attack score and reasons.
3. Click one page row to expand it and show its embedded edits (editor, comment, bytes).
4. Type `vandalism` in the search box at the top ("Search edit comments and titles (Atlas Search)") and press Enter.
   Point at the matching results.
5. Switch back to slide 14.

**Say (during the demo):**
Here's the board itself, live. Each row is a page under attack in a given hour, with its score and the reasons it was
flagged. If I click one, you can see the actual edits behind it: who made them, their comment, and how much changed.
And this search box runs Atlas Search, so a patroller can search titles and edit comments, for example for "vandalism".

**Say (back on the slide):**
But does it actually help? To find out, I replayed every hour of the data. Each hour, I took the board's top 20 pages
and 20 random pages from the same hour, and asked: how many of them held an edit that someone else reverted later,
after the hour ended? Those are bad edits a patroller could have caught sooner by looking at the board.
On the board, 11.8 percent of pages. At random, 0.9 percent. Over the whole period that's 3,562 bad edits surfaced by
the board, against 153, shown a median of 1 hour 45 minutes before they were reverted.
To be honest about the limit: 20 pages an hour covers only 2.5 percent of all such edits. So the board is a smart place
to start, not a complete net.

---

# Part 5: AI, and what it all means

## Slide 15: AI step (1:10)

**Show:** start on slide 15, switch to VS Code for the demo, then come back to slide 15 for the scores.

**Do (demo 3, about 40 seconds):**
1. Switch to VS Code, Claude Code panel.
2. Type this prompt:
   `Using the mongodb MCP server, what are the five highest-scoring flagged pages in the latest hour, and why?`
3. Let it run. Point at the MCP tool calls (`find` or `aggregate` on `wikiwatch.flagged_pages`) as they appear, then
   at the answer. If it asks to approve a tool call, approve it yourself on screen.
4. Make sure no connection string is visible in the output, then switch back to slide 15.

**Say (on the slide, before switching):**
The last piece of the project is AI.

**Say (during the demo):**
Here I'm in Claude Code, asking about the board. It connects to Atlas through the MongoDB MCP server with a read-only
user, so it can query the data but can't change anything. You can see it run the query and explain why these pages
were flagged.

**Say (back on the slide):**
But I wanted to know whether Claude can judge edits, not just summarize them. So I had it sample 100 edits from flagged
pages across 27 wikis, read only each edit's own diff, and label it vandalism or good faith, completely blind: no page
history, and no idea what happened next. Then a script scored those labels against the real reverts.
81 of those edits had ground truth. Claude called 12 of them vandalism, and all 12 really had been reverted. That's a
precision of 1.0. It's cautious, finding half of the reverted edits, but its AUC is 0.92, while simple rules like
"flag every temporary account" stay below 0.4 precision.
Two caveats: a revert isn't always vandalism, and 81 edits is a small sample. Still, it suggests Claude works well as a
precise second opinion.

## Slide 16: Conclusions (0:45)

**Show:** slide 16 (three columns). What works, then Limits, then Next. End on the links line.

**Say:**
So, to bring it all together. Vandalism on Wikipedia stays live because volunteers don't know where to look.
WikiWatch is a cloud pipeline on Databricks, MongoDB Atlas and Vercel that watches every edit and points them at the
pages that matter: it finds live vandalism 13 times more often than chance, a median of 1 hour 45 minutes before it's
reverted. Along the way I learned that revert tags were essential, and that Claude makes a precise second check.
There are limits. The board covers only 20 pages an hour, revert tags only exist in my data from November 22, and a
revert is a stand-in for vandalism, not proof.
Next, I'd run it every few minutes on a paid tier, show Claude's label right next to each edit on the board, and build
longer baselines from Wikimedia's historical dumps.
The board is live, and all the code is on GitHub. Thank you for watching.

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
