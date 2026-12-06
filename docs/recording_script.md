# WikiWatch: recording script (about 9 to 10 minutes)

This is the full guide for the recording: what to set up, what to show on screen, and what to say for each slide.
The submitted deck has no speaker notes; everything is here.

The talk follows one story: **the problem, what I built, what the data taught me, does it work, what it means.**
Each slide's words lead into the next slide, so read it as one presentation, not 16 separate notes.

Every number below matches the deck and comes from `eda/output/eda_summary.md`, `eda/output/query_results/`,
`eda/output/ask_it_twice_2026-11-25.md`, `ai/output/score_labels_2026-12-06.md` or the README progress log.

## How to use this script

- **Show** is what should be on screen and where to point. You don't say it; just point while you talk.
- **Do** is an action during the slide. **Say** is what you read out.
- Speak like you're presenting to the class: about 150 words a minute, natural pauses between slides.
- You don't have to read word for word. Keep the numbers exact; the wording around them can be your own.
- Total target: about 9 minutes at 150 words a minute, including about 1.5 minutes of live demos; about 10 at a relaxed pace.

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
| The problem | 1 to 3 | Vandalism stays live; patrollers need to know where to look. Here's the result up front | 1:15 |
| The data and what it taught me | 4 to 7 | A live firehose of edits, hard to collect, full of surprises that shaped the design | 1:55 |
| What I built | 8 to 11 | One cloud pipeline, a clean data model, efficient queries, and proof it runs and is right | 1:50 |
| Does it work | 12 to 14 | Revert tags matter, risky edits stay live, and the board finds them 13x better than chance | 2:00 |
| AI and what it means | 15 to 16 | Claude is a precise second check; limits and next steps | 1:50 |

Demos: slide 11 (Databricks job), slide 14 (live board and Atlas Search), slide 15 (Claude Code with the MongoDB MCP server).

---

# Part 1: The problem

## Slide 1: Title (0:10)

**Show:** slide 1 (title, three stat cards).

**Say:**
Hi, I'm Mohammed Afnan Waseem, and this is WikiWatch. Wikipedia gets vandalized every hour of every day, and
WikiWatch tells the volunteers who clean it up where to look first.

## Slide 2: The problem (0:35)

**Show:** slide 2. Point at the board card on the right when you get to the example pages.

**Say:**
Anyone can edit Wikipedia, so vandalism goes live instantly. It stays there until a volunteer undoes it, which
Wikipedia calls a revert, and meanwhile search engines and AI tools are reading that page.
In my data, edits that someone else reverted stayed live for a median of 68 minutes.
Volunteers can't watch millions of pages. They need to know where to look first, and that's what WikiWatch does.
These are real pages from my board. The Albert Einstein article on Kurdish Wikipedia was reverted 20 times in one hour.

## Slide 3: The answer in one slide (0:30)

**Show:** slide 3 (four answer cards). Point at each card as you mention it.

**Say:**
Here's the result up front. If a volunteer checks only the top 20 pages on my board each hour, 11.8 percent of
them have vandalism that's still live. For 20 random pages, it's 0.9 percent. That's about 13 times better, and the
board flags them a median of 1 hour 45 minutes before the revert.
Along the way I also learned that the usual way of detecting reverts misses most of them, and that Claude is very good
at spotting vandalism.

---

# Part 2: The data and what it taught me

## Slide 4: The data (0:25)

**Show:** slide 4. The first number card (85,863,830), then the one next to it (24,081,217), then the dark code panel on the right when you mention the revert tag.

**Say:**
The data is Wikimedia's free, live stream of every change on every wiki, about 36 events a second. Over four
weeks I collected 85.9 million.
A second feed covers the same edits and says whether each one is a revert and what it undid. That's my ground truth,
in every language. And because this data never stops, I built the pipeline on streaming Spark.

## Slide 5: What made it hard (0:25)

**Show:** slide 5 (three challenge cards). Move from card to card as you go.

**Say:**
Three things made this hard. The stream only keeps about seven days, so the collector remembers where it stopped
and resumes from exactly there. Reconnecting can repeat events, so the pipeline removes duplicates; across the whole
dataset it found exactly one. And everything runs on free accounts, so the full history lives in Databricks and only
the board's small slice goes to MongoDB, which has 512 megabytes.

## Slide 6: EDA, shape and distributions (0:25)

**Show:** slide 6. The four number cards, then the left chart (events per second by hour), then the right chart (edit sizes, log scale), pointing at the far right tail.

**Say:**
I explored the first three weeks: 64.4 million events across 853 wikis. The stream never stops, with no empty
hours and 31 to 42 events a second around the clock, and bots are 43.3 percent of it.
The surprise was edit sizes. The biggest deletions, around 2 megabytes, weren't vandals. They were mostly bots
archiving old pages.

## Slide 7: What EDA changed (0:40)

**Show:** slide 7 (six cards, two columns). Go top left, top right, then down. Read the finding, then point at the orange decision under it.

**Say:**
Those findings shaped the design. Pages have no id in the stream, so I key them by wiki and title.
There were zero IP edits, because anonymous editors now get temporary accounts, so that's what I track.
Only about a quarter of reverts can be found from the comment, so I use the revert feed instead.
13 percent of reverts are people undoing themselves, so the score ignores them.
Bots, Commons and Wikidata dominate the traffic, so the board shows Wikipedias without bots.
And deletions count on a log scale, so one giant edit can't top the board.

---

# Part 3: What I built

## Slide 8: Architecture (0:30)

**Show:** slide 8. Trace the boxes left to right with the cursor as you name each step (EventStreams, collect, bronze, silver, gold, export, load, Board), then the three cards underneath.

**Say:**
Here's what I built: one pipeline, scheduled on Databricks. It collects new edits, cleans and deduplicates them,
attaches the revert information, then scores every page every hour against its own past week. A page that's suddenly
far busier than usual, with people reverting each other, rises to the top. The top pages go to MongoDB Atlas, and a
small website shows the board.
Spark handles the full history, MongoDB serves the board with search built in, and DuckDB double-checks the numbers.

## Slide 9: Data model (0:15)

**Show:** slide 9 (layer table). Go row by row (Bronze, Silver, Gold, Hot), point at the Check column, and end on the attack score formula at the bottom.

**Say:**
The data moves through four layers, raw, clean, scored and hot, and each one has a check it must pass.
One deliberate choice: which edits really got reverted never goes into MongoDB, so neither the board nor the AI can
cheat.

## Slide 10: Queries and performance (0:25)

**Show:** slide 10. Left card while you talk about what the queries do, then the four cards on the right, top to bottom.

**Say:**
The analysis is a set of SQL queries in the repo: joining the two feeds, linking each revert to what it undid,
ranking pages, and testing the board. To fit the free tier, data is split by date, only new files are read, and the
joins stay cheap. A full run over all the data took 17 minutes 27 seconds.

## Slide 11: It runs, and it is right (0:40)

**Show:** slide 11 for a moment, then the demo, then back to slide 11 for the "ask it twice" cards.

**Do (demo 1, about 20 seconds):**
1. Switch to the Databricks tab (Jobs & Pipelines > `wikiwatch-pipeline` > Runs).
2. Point at the list of successful runs, 12 hours apart.
3. Click the latest run to show the six green tasks: collect, bronze, silver, gold, export, load_atlas.
4. Switch back to the deck.

**Say (on the slide, before switching):**
And it runs on its own.

**Say (during the demo):**
Here's the job in Databricks: every 12 hours, the same six steps, with my laptop closed.

**Say (back on the slide):**
To check the numbers are right, I counted English Wikipedia's edits on November 25 three separate ways, with
Spark, MongoDB and DuckDB. All three got 254,579, and all 24 hours matched.

---

# Part 4: Does it work?

## Slide 12: Why revert tags (0:25)

**Show:** slide 12. Point at the enwiki bar at the top, then run down the chart to the near-zero bars at the bottom, then the top card on the right (92.0%).

**Say:**
So what did I find? First, the revert feed was essential. Reading edit comments finds only 31.1 percent of
reverts: 65.2 percent on English, but 4 percent on German, 1.4 on French, and 2 out of 18,845 on Welsh. When it does
flag one, it's right 92 percent of the time. The problem is what it misses.

## Slide 13: Who gets reverted (0:25)

**Show:** slide 13. The chart top to bottom, then the three cards on the right, top to bottom.

**Say:**
Second, edits from temporary accounts are reverted about 1 in 5 times, falling to under 1 in 100 for editors
with over a thousand edits. They're caught faster, a median of 19 minutes versus 3 hours 41 for registered editors, but
just over half of all reverted edits stay live more than an hour. That's what WikiWatch is meant to shorten.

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
Here's the live board. Each row is a page under attack, with its score and reasons. Clicking one shows the
edits behind it, and the search box uses MongoDB Atlas Search over titles and comments.

**Say (back on the slide):**
To test it, I compared the board's top 20 pages each hour with 20 random pages from the same hour. The board
pointed to 3,562 edits that were still live and later reverted, a median of 1 hour 45 minutes before the revert.
Random pages found 153. The limit: 20 pages an hour only covers about 2.5 percent of them, so it's a starting point,
not a complete solution.

---

# Part 5: AI, and what it all means

## Slide 15: AI step (1:20)

**Show:** start on slide 15, switch to VS Code for the demo, then come back to slide 15 for the scores.

**Do (demo 3, about 40 seconds):**
1. Switch to VS Code, Claude Code panel.
2. Type this prompt:
   `Using the mongodb MCP server, what are the five highest-scoring flagged pages in the latest hour, and why?`
3. Let it run. Point at the MCP tool calls (`find` or `aggregate` on `wikiwatch.flagged_pages`) as they appear, then
   at the answer. If it asks to approve a tool call, approve it yourself on screen.
4. Make sure no connection string is visible in the output, then switch back to slide 15.

**Say (on the slide, before switching):**
Finally, what can AI add?

**Say (during the demo):**
Here Claude queries the board through the MongoDB MCP server, as a read-only user, and explains why these
pages were flagged.

**Say (back on the slide):**
To test its judgment, Claude labeled 100 edits seeing only the change itself, and I checked its labels against
real reverts for the 81 I could score. It called 12 edits vandalism, and all 12 had been reverted. It caught only
about half of the reverted edits, but when it says vandalism, it's right. Simple rules, like flagging every temporary
account, are right less than 40 percent of the time. It's a small sample, so promising rather than proven.

## Slide 16: Conclusions (0:30)

**Show:** slide 16 (three columns). What works, then Limits, then Next. End on the links line.

**Say:**
To wrap up: vandalism stays live because volunteers don't know where to look. WikiWatch points them to the
right pages, about 13 times better than chance and a median of 1 hour 45 minutes before the revert.
Its limits: it shows only 20 pages an hour, and a revert isn't always vandalism. Next, I'd run it every few minutes and
show Claude's opinion on the board. The board is live and the code is on GitHub. Thank you.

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
