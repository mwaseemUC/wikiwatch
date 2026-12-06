# WikiWatch: recording script (about 13 minutes)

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
- Total target: about 13 minutes at a relaxed pace (about 11 if you speak a little faster), including about 2 minutes of live demos.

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
Hi everyone, I'm Mohammed Afnan Waseem, and this is my final project, WikiWatch.
Here's the idea in one line: Wikipedia gets vandalized every hour, and WikiWatch tells the volunteers who clean it up
where to look first. Let me show you why that matters, how I built it, and whether it actually works.

## Slide 2: The problem (0:45)

**Show:** slide 2. Point at the board card on the right when you get to the example pages.

**Say:**
So, the problem. Anyone can edit Wikipedia, at any time. When someone vandalizes a page, the damage is live right
away, and it stays until a volunteer happens to spot it. And search engines and AI tools read Wikipedia too.
In my data, a typical edit that someone had to undo stayed live 68 minutes, and over half stayed more than an hour.
Volunteers can't watch millions of pages. They need someone to say: look here first. That's WikiWatch.
On the right are real pages from my board, like the Albert Einstein article on Kurdish Wikipedia, reverted 20 times in
one hour. That's a page under attack.

## Slide 3: The answer in one slide (0:50)

**Show:** slide 3 (four answer cards). Point at each card as you mention it.

**Say:**
Before I get into how it works, here's the answer, so you know where this is going.
I asked one question: if a volunteer only looks at the 20 pages my board puts on top, do they find more vandalism than
by picking pages at random?
They do. Top left: on my board, 11.8 percent of pages, more than 1 in 10, had vandalism still live. On random pages,
0.9 percent, fewer than 1 in 100. About 13 times better. Top right: and the board shows those pages a median of
1 hour 45 minutes before anyone fixed them.
The bottom two cards are things I learned along the way, about detecting reverts and about Claude. I'll come back to
both. So let's start with the data.

---

# Part 2: The data and what it taught me

## Slide 4: The data (0:50)

**Show:** slide 4. The first number card (85,863,830), then the one next to it (24,081,217), then the dark code panel on the right when you mention the revert tag.

**Say:**
Wikimedia, the organization behind Wikipedia, publishes a live stream of every single change on every one of its
wikis. It's free and public, and I used two parts of it.
The first number card is the main feed: every edit as it happens, about 36 per second, nonstop. Over four weeks that came to
85.9 million events.
The card next to it is a second feed that carries something really useful, shown in the dark panel on the right: when an edit
undoes another one, Wikipedia tags it as a revert and records exactly which edits were undone. That tag is my ground
truth. It tells me which edits were bad, in every language.
And because this data never stops coming, I built the pipeline around streaming, with Spark.
## Slide 5: What made it hard (0:40)

**Show:** slide 5 (three challenge cards). Move from card to card as you go.

**Say:**
Working with a live stream came with three real problems, one per card.
First, it forgets: the stream keeps only about seven days. So the collector remembers exactly where it stopped, picks up
from there, and checks that nothing is missing.
Second, reconnecting can deliver the same event twice. So the pipeline removes duplicates, and across the whole dataset
it found exactly one, which tells me reconnecting works.
Third, everything runs on free accounts. So the full history stays in Databricks, and only the small slice the board
needs goes to MongoDB, which gives me just 512 megabytes.

## Slide 6: EDA, shape and distributions (0:50)

**Show:** slide 6. The four number cards, then the left chart (events per second by hour), then the right chart (edit sizes, log scale), pointing at the far right tail.

**Say:**
Next, I explored the first three weeks of data: 64.4 million events, from 853 different wikis.
A few things jumped out. It never stops: zero empty hours. And on the left you can see it stays busy all day, between about
31 and 42 events a second at every hour. A huge share of it is bots, 43.3 percent of everything.
On the right are edit sizes, on a log scale. Most edits change somewhere between a few bytes and a few thousand, and
then the counts drop off fast, out to edits that remove about 2 megabytes at once. I assumed those giant edits were
vandals. They weren't. They were bots archiving old pages and people cleaning up their own pages.
## Slide 7: What EDA changed (1:00)

**Show:** slide 7 (six cards, two columns). Go top left, top right, then down. Read the finding, then point at the orange decision under it.

**Say:**
Surprises like that changed how I built WikiWatch. Each card shows what I found, and in orange, what I did about it.
Top left: pages have no id in this feed, so a page is its wiki plus its title.
Top right: there were zero anonymous IP edits. Wikipedia now gives anonymous users temporary accounts, so that's
what I track.
Middle left: only about a quarter of reverts say in the comment what they undid, and reading comments only works
in English. So I switched to the revert tags.
Middle right: 13 percent of reverts are people undoing their own mistake. That's not an attack, so the score ignores it.
Bottom left: Commons, Wikidata and bots make up most of the traffic, so the board covers Wikipedias and leaves bots out.
And bottom right: big deletions count on a log scale, so one harmless giant edit can't top the board.
---

# Part 3: What I built

## Slide 8: Architecture (0:45)

**Show:** slide 8. Trace the boxes left to right with the cursor as you name each step (EventStreams, collect, bronze, silver, gold, export, load, Board), then the three cards underneath.

**Say:**
So here's what I built: one scheduled job on Databricks, going left to right.
Step one collects the latest edits, and bronze stores them raw. Silver cleans them and attaches the revert tags.
Gold scores every page, every hour, against how that page normally behaves over the past week, so a page that's
suddenly much busier, with people undoing each other, stands out. Then the top pages are exported and loaded into
MongoDB Atlas, and a small website on Vercel shows them as the board.
Each tool has one job: Spark crunches the full history, MongoDB serves the board fast with search built in, and
DuckDB, in the cards below, double-checks the numbers against the raw files.
## Slide 9: Data model (0:35)

**Show:** slide 9 (layer table). Go row by row (Bronze, Silver, Gold, Hot), point at the Check column, and end on the attack score formula at the bottom.

**Say:**
Here's how the data is organized: four layers, one per row, and the last column is the check each one passed.
Bronze is raw and matches what I collected exactly. Silver is clean, with no duplicates, and links every revert to the
edit it undid. Gold holds the scored pages, with the attack score at the bottom: reverts count the most. Hot is the small
slice in MongoDB the board reads, and the answers, which edits really got reverted, never go there. So neither the board
nor the AI can cheat.
## Slide 10: Queries and performance (0:40)

**Show:** slide 10. Left card while you talk about what the queries do, then the four cards on the right, top to bottom.

**Say:**
On the left is what the analysis does. It's a set of SQL queries in the repo, plus queries on MongoDB. They join
the two feeds, link each revert to the edits it undid, rank the pages each hour, test the board against random pages,
run the search, and do the three-way check.
On the right is how I kept it fast on a free account: data split by date so each run touches only recent days,
a simple join instead of an expensive range join, and only new files read each run. The first full run, over everything, took 17 minutes 27 seconds.
## Slide 11: It runs, and it is right (0:55)

**Show:** slide 11 for a moment, then the demo, then back to slide 11 for the "ask it twice" cards.

**Do (demo 1, about 20 seconds):**
1. Switch to the Databricks tab (Jobs & Pipelines > `wikiwatch-pipeline` > Runs).
2. Point at the list of successful runs, 12 hours apart.
3. Click the latest run to show the six green tasks: collect, bronze, silver, gold, export, load_atlas.
4. Switch back to the deck.

**Say (on the slide, before switching):**
Let me show you that it actually runs.

**Say (during the demo):**
This is the job in Databricks. It runs on its own every 12 hours, even with my laptop off.
Every run goes through the same six steps, all green.

**Say (back on the slide, pointing at the three 254,579 cards):**
Running is one thing, but are the numbers right?
To check, I counted the same thing three completely different ways, in three different tools: how many edits English
Wikipedia got on November 25, hour by hour. Spark, MongoDB and DuckDB all gave the same total, 254,579, and all 24
hours matched.
---

# Part 4: Does it work?

## Slide 12: Why revert tags (0:45)

**Show:** slide 12. Point at the enwiki bar at the top, then run down the chart to the near-zero bars at the bottom, then the top card on the right (92.0%).

**Say:**
So, what did I find? First, why those revert tags mattered so much.
This chart shows how many of the tagged reverts the usual method, reading the comment, also finds. On English
Wikipedia, at the top, it finds 65.2 percent, and a few others like Japanese and Spanish do reasonably. But then it falls
off a cliff: 4 percent on German, 1.4 on French, almost nothing on Russian, and on Welsh, at the bottom, 2 out of 18,845. Overall it
finds only 31.1 percent.
On the right: when it does find one, it's right 92 percent of the time. The problem is what it misses. Without the
tags, this project would only work on a handful of wikis.
## Slide 13: Who gets reverted (0:40)

**Show:** slide 13. The chart top to bottom, then the three cards on the right, top to bottom.

**Say:**
Second, who gets reverted. On the chart, edits from temporary accounts get reverted about 1 in 5 times, and the
risk drops steadily with experience, down to fewer than 1 in 100 for editors with over a thousand edits. That's 28.5
times less.
On the right: the typical reverted edit stays live 68 minutes, and just over half stay live for more than an hour.
Risky edits do get caught faster, 19 minutes for temporary accounts against 3 hours 41 for registered editors. But
that long tail of edits sitting there for hours is the gap WikiWatch is trying to close.
## Slide 14: Does the board help? (1:20)

**Show:** start on slide 14, switch to the live board for the demo, then come back to slide 14 for the numbers.

**Do (demo 2, about 30 seconds):**
1. Switch to the board tab (https://wikiwatch-dashboard.vercel.app/).
2. Point at the top rows: page title, attack score and reasons.
3. Click one page row to expand it and show its embedded edits (editor, comment, bytes).
4. Type `vandalism` in the search box at the top ("Search edit comments and titles (Atlas Search)") and press Enter.
   Point at the matching results.
5. Switch back to slide 14.

**Say (during the demo):**
Here's the board, live. Each row is a page under attack, with its score and the reason
it was flagged. I can click one to see the actual edits. And I can search, say for "vandalism", using the search built
into MongoDB.

**Say (back on the slide):**
So, does it help? I went back through every hour and compared the board's top 20 pages
with 20 random pages: which ones had a bad edit still live that someone fixed later?
The chart: board 11.8 percent, random 0.9. The table: the board pointed to 3,562 of these edits, a median of 1 hour 45
minutes before the fix. Random found 153.
To be fair, the last row: 20 pages an hour catches about 2.5 percent of them. It's a place to start, not a complete
solution.
---

# Part 5: AI, and what it all means

## Slide 15: AI step (1:40)

**Show:** start on slide 15, switch to VS Code for the demo, then come back to slide 15 for the scores.

**Do (demo 3, about 40 seconds):**
1. Switch to VS Code, Claude Code panel.
2. Type this prompt:
   `Using the mongodb MCP server, what are the five highest-scoring flagged pages in the latest hour, and why?`
3. Let it run. Point at the MCP tool calls (`find` or `aggregate` on `wikiwatch.flagged_pages`) as they appear, then
   at the answer. If it asks to approve a tool call, approve it yourself on screen.
4. Make sure no connection string is visible in the output, then switch back to slide 15.

**Say (on the slide, before switching):**
Last, I wanted to see what AI could add.

**Say (during the demo):**
Here I'm asking Claude about the board, right inside my editor. It connects to the
database through MongoDB's MCP server, as a read-only user, so it can look but not change anything. And it explains why
these pages were flagged.

**Say (back on the slide):**
But can Claude actually judge an edit? On the left is how I tested it. Claude read 100
edits, only the change itself, nothing about what happened later, and labeled each one. Then I compared with what
really happened, for the 81 I could check.
Top row of the table: Claude flagged 12 edits as vandalism, and all 12 had really been reverted. It caught about half of
them, but when it says vandalism, it's right. Simple rules, at the bottom, are right less than 40 percent of the time.
It's a small sample, so it's promising, not proven. But it makes a great second opinion.
## Slide 16: Conclusions (0:40)

**Show:** slide 16 (three columns). What works, then Limits, then Next. End on the links line.

**Say:**
So, to wrap up. Vandalism on Wikipedia stays live because volunteers don't know where to look. WikiWatch watches
every edit and points them to the right pages: 13 times better than chance, and a median of 1 hour 45 minutes before
the fix. That's the first column.
The middle column is the limits, mainly that it shows only 20 pages an hour and a revert isn't always vandalism.
And the last column is next: run it every few minutes, and show Claude's opinion right on the board.
The board is live, and all the code is on GitHub. Thank you.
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
