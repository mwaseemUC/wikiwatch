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
- Total target: about 9 minutes at 150 words a minute, including about 1.5 minutes of live demo; about 10 at a relaxed pace.
- Slides 1 to 16 run straight through with no switching. All the demos happen together at the end, on slide 17.

## Before you press record

1. **Secrets off screen.** Close `.env` and any terminal or window that shows a connection string or token. Do not
   open Atlas "Connect" dialogs, Databricks secrets, or Vercel environment variables while recording.
2. **Open these, in this order** (so you can switch with Alt+Tab or browser tabs):
   - Tab 1: `WikiWatch Final.pptx` in slideshow mode (or the PDF full screen).
   - Tab 2: Databricks, Jobs & Pipelines > `wikiwatch-pipeline` > Runs. Make sure the latest run is green.
   - Tab 3: https://wikiwatch-dashboard.vercel.app/ loaded and showing the board.
   - Window 4: VS Code with this project open and the Claude Code panel ready. Check the `mongodb` MCP server
     shows as connected (run `/mcp` in Claude Code if unsure).
3. **Warm up the demo once** before recording: load the board, type "vandalism" in its search box, and run the
   Claude prompt from the demo once, so nothing is cold.
4. **Recorder:** Zoom (share screen, record to computer) or the Windows Snipping Tool screen recorder. Record the
   whole screen with microphone on. Export as MP4.
5. Silence notifications (Windows Focus / Do not disturb).

## The story at a glance

| Part | Slides | What the audience should take away | Time |
|---|---|---|---|
| The problem | 1 to 3 | Vandalism stays live; patrollers need to know where to look. Here's the result up front | 1:15 |
| The data and what it taught me | 4 to 7 | A live firehose of edits, hard to collect, full of surprises that shaped the design | 1:30 |
| What I built | 8 to 11 | One cloud pipeline, a clean data model, efficient queries, and proof it runs and is right | 1:30 |
| Does it work | 12 to 14 | Revert tags matter, risky edits stay live, and the board finds them 13x better than chance | 1:20 |
| AI and what it means | 15 to 16 | Claude is a precise second check; limits and next steps | 1:05 |
| Live demo | 17 | The whole project running, end to end, in one go | 1:45 |

Demo: one walkthrough at the end (slide 17): Databricks job, then the live board and Atlas Search, then Claude Code with the MongoDB MCP server.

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

## Slide 6: EDA, shape and distributions (0:15)

**Show:** slide 6. The four number cards, then the two charts.

**Say:**
Exploring the first three weeks, 64.4 million events across 853 wikis, showed a stream that never stops, with bots
making up 43.3 percent of it. And the biggest deletions weren't vandals; they were mostly bots archiving old pages.

## Slide 7: What EDA changed (0:25)

**Show:** slide 7 (six cards). Point at each finding as you mention it.

**Say:**
That changed the design. There were zero IP edits, because anonymous editors now get temporary accounts, so that's
what I track. Only about a quarter of reverts show up in the comment, so I use the revert feed. Self-reverts, 13
percent, are ignored. And the board shows Wikipedias, without bots.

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

**Show:** slide 10. The queries card, then the four performance cards.

**Say:**
The analysis is a set of SQL queries in the repo: joining the two feeds, linking each revert to what it undid,
ranking pages, and testing the board. To fit the free tier, data is split by date, only new files are read, and the
joins stay cheap. A full run over all the data took 17 minutes 27 seconds.

## Slide 11: It runs, and it is right (0:20)

**Show:** slide 11. The run facts, then the three 254,579 cards.

**Say:**
The job runs on its own every 12 hours. To check the numbers are right, I counted English Wikipedia's edits on
November 25 three separate ways, with Spark, MongoDB and DuckDB. All three got 254,579, and all 24 hours matched.

---

# Part 4: Does it work?

## Slide 12: Why revert tags (0:25)

**Show:** slide 12. The enwiki bar at the top, then down the chart to the near-zero bars, then the 92.0% card.

**Say:**
So what did I find? First, the revert feed was essential. Reading edit comments finds only 31.1 percent of
reverts: 65.2 percent on English, but 4 percent on German, 1.4 on French, and 2 out of 18,845 on Welsh. When it does
flag one, it's right 92 percent of the time. The problem is what it misses.

## Slide 13: Who gets reverted (0:25)

**Show:** slide 13. The chart top to bottom, then the three cards.

**Say:**
Second, edits from temporary accounts are reverted about 1 in 5 times, falling to under 1 in 100 for editors
with over a thousand edits. They're caught faster, a median of 19 minutes versus 3 hours 41 for registered editors, but
just over half of all reverted edits stay live more than an hour. That's what WikiWatch is meant to shorten.

## Slide 14: Does the board help? (0:30)

**Show:** slide 14. The chart, then the table.

**Say:**
Third, does the board help? I compared its top 20 pages each hour with 20 random pages from the same hour. The board
pointed to 3,562 edits that were still live and later reverted, a median of 1 hour 45 minutes before the revert.
Random pages found 153. The limit: 20 pages an hour only covers about 2.5 percent of them, so it's a starting point,
not a complete solution.

---

# Part 5: AI, and what it all means

## Slide 15: AI step (0:35)

**Show:** slide 15. The text, then the predictor table, then the 0.920 card.

**Say:**
Finally, can AI judge an edit? Claude labeled 100 edits seeing only the change itself, and I checked its labels against
real reverts for the 81 I could score. It called 12 edits vandalism, and all 12 had been reverted. It caught only
about half of the reverted edits, but when it says vandalism, it's right. Simple rules, like flagging every temporary
account, are right less than 40 percent of the time. It's a small sample, so promising rather than proven.

## Slide 16: Conclusions (0:30)

**Show:** slide 16 (three columns). What works, then Limits, then Next.

**Say:**
To wrap up: vandalism stays live because volunteers don't know where to look. WikiWatch points them to the
right pages, about 13 times better than chance and a median of 1 hour 45 minutes before the revert.
Its limits: it shows only 20 pages an hour, and a revert isn't always vandalism. Next, I'd run it every few minutes and
show Claude's opinion on the board. Now let me show you it running.

---

# Part 6: Live demo, the whole project in one go

## Slide 17: Live demo (about 1:45 with the demo)

**Show:** slide 17 for a moment (the three steps), then run the demo straight through, in the same order as the
slide: Databricks, then the board and search, then Claude Code. Don't return to the deck until the end.

**Say:**
Here's the whole project end to end: the pipeline that builds the data, the board a patroller would use, and Claude
reading the same data.

## Demo 1: The pipeline in Databricks (about 20 seconds)

**Do:**
1. Switch to the Databricks tab (Jobs & Pipelines > `wikiwatch-pipeline` > Runs).
2. Point at the list of successful runs, 12 hours apart.
3. Click the latest run to show the six green tasks: collect, bronze, silver, gold, export, load_atlas.

**Say:**
This is the job in Databricks. It runs every 12 hours with my laptop closed, and every run goes through the same six
steps, from collecting the stream to loading MongoDB.

## Demo 2: The board and Atlas Search (about 30 seconds)

**Do:**
1. Switch to the board tab (https://wikiwatch-dashboard.vercel.app/).
2. Point at the top rows: page title, attack score and reasons.
3. Click one page row to expand it and show its embedded edits (editor, comment, bytes).
4. Type `vandalism` in the search box ("Search edit comments and titles (Atlas Search)") and press Enter. Point at the
   matching results.

**Say:**
This is the board a patroller would use. Each row is a page under attack, with its score and the reasons it was
flagged. Clicking one shows the edits behind it, and the search box uses MongoDB Atlas Search over titles and comments.

## Demo 3: Claude Code with the MongoDB MCP server (about 40 seconds)

**Do:**
1. Switch to VS Code, Claude Code panel.
2. Type this prompt:
   `Using the mongodb MCP server, what are the five highest-scoring flagged pages in the latest hour, and why?`
3. Let it run. Point at the MCP tool calls (`find` or `aggregate` on `wikiwatch.flagged_pages`) as they appear, then
   at the answer. If it asks to approve a tool call, approve it yourself on screen.
4. Make sure no connection string is visible in the output.

**Say:**
And here I'm asking Claude about the board, right from my editor. It reads MongoDB through the MCP server as a
read-only user, so it can look but can't change anything, and it explains why these pages were flagged.
The board is live and all the code is on GitHub. Thank you.

---

## If a demo fails

- **Databricks page slow or logged out:** skip it and say "the job runs on its own every 12 hours", then go to the board.
- **Board slow:** refresh once. If it still fails, say "the board shows the top pages each hour" and move on.
- **MCP not connected or slow:** say "here Claude would query Atlas through the MCP server", then close with the thank you.
  Do not paste or show the connection string to fix it during the recording.

## After recording

- Watch it once: check that no `.env`, URI, password or token appears in any frame.
- Export as MP4 (or keep the Zoom recording link) and submit with the GitHub link and the zip.
