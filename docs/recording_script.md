# WikiWatch: recording script (about 13 minutes)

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
Wikipedia gets vandalized every hour of every day, and WikiWatch tells the volunteers who clean it up where to look
first. I'll walk you through why that matters, how I built it, and whether it actually works.

## Slide 2: The problem (1:00)

**Show:** slide 2. Point at the board card on the right when you get to the example pages.

**Say:**
Anyone can edit Wikipedia, at any time. That's what makes it great, but it also means that when someone vandalizes
a page, the damage goes live instantly. It stays there until a volunteer notices and undoes it, which Wikipedia calls
a revert. And in the meantime, search engines and AI tools are reading that page too.
So how long does vandalism stay up? In my data, an edit that someone else had to revert stayed live for a median of
68 minutes, and more than half stayed up over an hour.
The problem is that volunteers can't watch millions of pages. What they need is someone telling them: look here first.
That's what WikiWatch does. These are real pages from my board. The Albert Einstein article on Kurdish Wikipedia, for
example, was reverted 20 times in a single hour. That's a page under attack.

## Slide 3: The answer in one slide (0:50)

**Show:** slide 3 (four answer cards). Point at each card as you mention it.

**Say:**
Before I explain how it works, let me give you the result, so you know where we're going.
I asked one simple question: if a volunteer only checks the 20 pages at the top of my board each hour, will they find
more vandalism than if they picked 20 pages at random?
They will. 11.8 percent of the board's pages had vandalism that was still live. For random pages, it was 0.9 percent.
That's about 13 times better. And the board flags those pages a median of 1 hour 45 minutes before anyone reverts the edit.
I also learned two things along the way: the usual way of detecting reverts misses most of them, and Claude turned out
to be very good at spotting vandalism. I'll come back to both.

---

# Part 2: The data and what it taught me

## Slide 4: The data (0:40)

**Show:** slide 4. The first number card (85,863,830), then the one next to it (24,081,217), then the dark code panel on the right when you mention the revert tag.

**Say:**
Let's start with the data. Wikimedia publishes a free, public, live stream of every change across all of its
wikis, and I used two feeds from it.
The first is every edit as it happens, about 36 a second, around the clock. Over four weeks, that's 85.9 million events.
The second feed covers the same edits, with one extra piece of information: whether the edit is a revert, and which
earlier edits it undid. That gives me ground truth in every language, without having to guess.
And since this data never stops arriving, I built the pipeline around streaming, with Spark.
## Slide 5: What made it hard (0:50)

**Show:** slide 5 (three challenge cards). Move from card to card as you go.

**Say:**
Working with a live stream turned out to be harder than I expected, for three reasons.
First, the stream only keeps about seven days. If my collector went down for a week, that data would be gone for good.
So it always remembers where it stopped, picks up from exactly that point, and checks that nothing is missing.
Second, when you reconnect, you can get the same event twice. So the pipeline removes duplicates. Across the whole
dataset it found exactly one, which tells me the reconnect logic works.
And third, I built everything on free accounts. So the full history lives in Databricks, and only the small slice the
board needs goes to MongoDB, which gives me just 512 megabytes.

## Slide 6: EDA, shape and distributions (0:40)

**Show:** slide 6. The four number cards, then the left chart (events per second by hour), then the right chart (edit sizes, log scale), pointing at the far right tail.

**Say:**
Before designing anything, I explored the first three weeks of data: 64.4 million events across 853 wikis.
A few things stood out. The stream never stops: there isn't a single empty hour, and it runs between about 31 and 42
events a second at every hour of the day. And bots make up 43.3 percent of everything.
Edit sizes were the biggest surprise. Most edits change anywhere from a few bytes to a few thousand, but a handful
remove around 2 megabytes at once. I assumed those were vandals. They weren't. They were bots archiving old pages, and
people cleaning up their own.
## Slide 7: What EDA changed (1:05)

**Show:** slide 7 (six cards, two columns). Go top left, top right, then down. Read the finding, then point at the orange decision under it.

**Say:**
And what I found changed how I built WikiWatch.
Pages don't have an id in this stream, so I identify each page by its wiki and its title.
I expected vandals to show up as anonymous IP addresses, but there were zero IP edits. Wikipedia now gives anonymous
editors temporary accounts, so that's what I track instead.
Only about a quarter of reverts say in their comment what they undid, and that kind of text matching only works in
English. That's why I rely on the revert information from the second feed.
13 percent of reverts are people undoing their own edit. That's not an attack, so the score ignores them.
Bots, plus Commons and Wikidata, make up most of the traffic, so the board focuses on Wikipedias and leaves bots out.
And because the biggest deletions turned out to be harmless, deletions count on a log scale, so no single giant edit
can top the board.
---

# Part 3: What I built

## Slide 8: Architecture (0:50)

**Show:** slide 8. Trace the boxes left to right with the cursor as you name each step (EventStreams, collect, bronze, silver, gold, export, load, Board), then the three cards underneath.

**Say:**
With all that in mind, here's what I built. It's a single pipeline that runs as a scheduled job on Databricks.
It collects the latest edits and stores them as they arrive. Then it cleans them, removes duplicates and attaches the
revert information. Then it scores every page, every hour, by comparing it with how that page normally behaves over
the past week. A page that's suddenly far busier than usual, with people reverting each other, rises to the top.
The top pages are loaded into MongoDB Atlas, and a small website shows them as the board.
Each tool does what it's best at: Spark handles the full history, MongoDB serves the board quickly with search built
in, and DuckDB lets me double-check the numbers against the raw files.
## Slide 9: Data model (0:40)

**Show:** slide 9 (layer table). Go row by row (Bronze, Silver, Gold, Hot), point at the Check column, and end on the attack score formula at the bottom.

**Say:**
The data moves through four layers, and each one has a check it has to pass. The raw layer matches exactly what
was collected. The clean layer has no duplicates, and every revert is linked to the edit it undid. The scored layer
holds the attack score for every page and hour, where reverts count the most. And the hot layer is the small slice in
MongoDB that the board reads.
One deliberate choice: the answers, meaning which edits really got reverted, never go into MongoDB. So neither the
board nor the AI can cheat.
## Slide 10: Queries and performance (0:40)

**Show:** slide 10. Left card while you talk about what the queries do, then the four cards on the right, top to bottom.

**Say:**
The analysis itself is a set of SQL queries, all in the repo. They join the two feeds, link each revert to the
edits it undid, rank pages within each hour, and test the board against random pages.
Since this runs on a free account, it also had to be efficient. The data is split by date, so each run only touches the
last few days. The joins are written so Spark can do them cheaply. And only new files are read. The first full run,
over all the data, took 17 minutes 27 seconds.
## Slide 11: It runs, and it is right (0:55)

**Show:** slide 11 for a moment, then the demo, then back to slide 11 for the "ask it twice" cards.

**Do (demo 1, about 20 seconds):**
1. Switch to the Databricks tab (Jobs & Pipelines > `wikiwatch-pipeline` > Runs).
2. Point at the list of successful runs, 12 hours apart.
3. Click the latest run to show the six green tasks: collect, bronze, silver, gold, export, load_atlas.
4. Switch back to the deck.

**Say (on the slide, before switching):**
And it really does run. Let me show you.

**Say (during the demo):**
This is the job in Databricks. It runs on its own every 12 hours, even with my laptop closed, and every run goes
through the same six steps.

**Say (back on the slide):**
Running is one thing, but are the numbers right?
To check, I counted the same thing three completely separate ways, with Spark, MongoDB and DuckDB: how many edits
English Wikipedia got on November 25, hour by hour. All three got 254,579, and every one of the 24 hours matched.
---

# Part 4: Does it work?

## Slide 12: Why revert tags (0:40)

**Show:** slide 12. Point at the enwiki bar at the top, then run down the chart to the near-zero bars at the bottom, then the top card on the right (92.0%).

**Say:**
So what did I find? First, the revert information really mattered.
If you detect reverts the usual way, by reading the edit comment, you find only 31.1 percent of them. It works
reasonably on English Wikipedia, at 65.2 percent, and on a few others like Japanese and Spanish. But it drops to
4 percent on German, 1.4 percent on French, almost nothing on Russian, and on Welsh it found 2 out of 18,845.
When it does flag a revert, it's right 92 percent of the time. The problem is everything it misses. Without the revert
information, this project would only work on a handful of wikis.
## Slide 13: Who gets reverted (0:35)

**Show:** slide 13. The chart top to bottom, then the three cards on the right, top to bottom.

**Say:**
Second, who gets reverted. Edits from temporary accounts are reverted about 1 in 5 times, and the rate drops
steadily with experience, to fewer than 1 in 100 for editors with over a thousand edits. That's 28.5 times less.
Those risky edits do get caught faster: a median of 19 minutes, versus 3 hours 41 minutes for registered editors. But
overall, just over half of all reverted edits stay live for more than an hour. That long tail is exactly what WikiWatch
is meant to shorten.
## Slide 14: Does the board help? (1:30)

**Show:** start on slide 14, switch to the live board for the demo, then come back to slide 14 for the numbers.

**Do (demo 2, about 30 seconds):**
1. Switch to the board tab (https://wikiwatch-dashboard.vercel.app/).
2. Point at the top rows: page title, attack score and reasons.
3. Click one page row to expand it and show its embedded edits (editor, comment, bytes).
4. Type `vandalism` in the search box at the top ("Search edit comments and titles (Atlas Search)") and press Enter.
   Point at the matching results.
5. Switch back to slide 14.

**Say (during the demo):**
Here's the board, live. Each row is a page under attack, with its score and the reasons it was flagged. Clicking
a page shows the actual edits behind it. And the search box lets a patroller search titles and edit comments, using
MongoDB's built-in search.

**Say (back on the slide):**
So does it actually help? I went back through every hour of data and compared the board's top 20 pages with
20 random pages from the same hour, looking for vandalism that was still live and got reverted later.
On the board, 11.8 percent of pages had it. On random pages, 0.9 percent. In total, the board pointed to 3,562 of these
edits, a median of 1 hour 45 minutes before they were reverted. Random pages found 153.
To be fair about the limits: 20 pages an hour only covers about 2.5 percent of all of them. So it's a place to start,
not a complete solution.
---

# Part 5: AI, and what it all means

## Slide 15: AI step (1:45)

**Show:** start on slide 15, switch to VS Code for the demo, then come back to slide 15 for the scores.

**Do (demo 3, about 40 seconds):**
1. Switch to VS Code, Claude Code panel.
2. Type this prompt:
   `Using the mongodb MCP server, what are the five highest-scoring flagged pages in the latest hour, and why?`
3. Let it run. Point at the MCP tool calls (`find` or `aggregate` on `wikiwatch.flagged_pages`) as they appear, then
   at the answer. If it asks to approve a tool call, approve it yourself on screen.
4. Make sure no connection string is visible in the output, then switch back to slide 15.

**Say (on the slide, before switching):**
Finally, I wanted to see what AI could add.

**Say (during the demo):**
Here I'm asking Claude about the board, right from my editor. It connects to MongoDB through the MCP server as a
read-only user, so it can look at the data but can't change anything, and it explains why these pages were flagged.

**Say (back on the slide):**
But can Claude actually judge an edit on its own? To test that, it read 100 edits, seeing only the change itself,
nothing about what happened afterwards, and labeled each one. Then I compared its labels with what really happened, for
the 81 edits I could check.
Claude called 12 edits vandalism, and all 12 had really been reverted. It only caught about half of the reverted edits,
but when it says vandalism, it's right. Simple rules, like flagging every temporary account, are right less than
40 percent of the time.
It's a small sample, so I'd call it promising rather than proven, but it makes a strong second opinion.
## Slide 16: Conclusions (0:45)

**Show:** slide 16 (three columns). What works, then Limits, then Next. End on the links line.

**Say:**
So, to wrap up. Vandalism on Wikipedia stays live because volunteers don't know where to look. WikiWatch watches
every edit and points them to the right pages: about 13 times better than chance, and a median of 1 hour 45 minutes
before the revert. Along the way I learned that the revert information is essential for working across languages, and
that Claude makes a strong second check.
It does have limits: it only shows 20 pages an hour, and a revert isn't always vandalism. Next, I'd run it every few
minutes instead of every 12 hours, and show Claude's opinion right on the board.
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
