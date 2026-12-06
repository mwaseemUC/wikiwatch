# WikiWatch: recording script (about 11 to 12 minutes)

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
- Total target: about 11 to 12 minutes, including about 2 minutes of live demos.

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
So, the problem. Anyone can edit Wikipedia, at any time, and most people are trying to help. But when someone
vandalizes a page, the damage is live right away, and it stays there until a volunteer happens to spot it. And today
it doesn't stay on Wikipedia: search engines and AI tools read it too.
How long does it stay up? In my data, a typical edit that someone had to undo stayed live for over an hour. The median
was 68 minutes.
The volunteers can't watch millions of pages. They need someone to say: look here first. That's what WikiWatch does.
On the right are real pages from my board, like the Albert Einstein article on Kurdish Wikipedia, which was reverted
20 times in one hour. That's a page under attack.

## Slide 3: The answer in one slide (0:35)

**Show:** slide 3 (four answer cards). Point at each card as you mention it.

**Say:**
Before I get into how it works, let me give you the answer, so you know where this is going.
I asked one simple question: if a volunteer only looks at the 20 pages my board puts on top, do they actually find
more vandalism than if they picked pages at random?
They do. Top left: on my board, 11.8 percent of pages, more than 1 in 10, had vandalism that was still live. On random
pages, it was 0.9 percent, fewer than 1 in 100. That's about 13 times better.
Top right: the board shows those pages a median of 1 hour 45 minutes before anyone actually fixed them. That's almost
two hours the vandalism doesn't have to stay up.
The bottom two cards are things I learned along the way: the common way of detecting reverts misses most of them, and
Claude turned out to be very accurate at spotting vandalism. I'll come back to both.
So let's start with the data.

---

# Part 2: The data and what it taught me

## Slide 4: The data (0:35)

**Show:** slide 4. Number cards first, then point at the dark code panel when you mention the revert tag.

**Say:**
Wikimedia, the organization behind Wikipedia, publishes a live stream of every single change on every one of its
wikis. It's free and public.
I used two parts of that stream. The first is every edit as it happens, about 36 per second, nonstop. Over four weeks
that came to 85.9 million events.
The second carries something really useful, shown on the right: when an edit undoes another one, Wikipedia tags it as a
revert and records exactly which edits were undone. That tag is my ground truth. It tells me which edits were bad, in
every language.
And because this data never stops coming, I built the pipeline around streaming, with Spark.

## Slide 5: What made it hard (0:35)

**Show:** slide 5 (three challenge cards). Move from card to card as you go.

**Say:**
Working with a live stream came with some real problems.
First, it forgets. The stream only keeps about seven days, so if my collector stopped for a week, that data would be gone
for good. So the collector remembers exactly where it stopped, picks up from there, and checks that nothing is missing.
Second, when you reconnect, you can get the same event twice. So the pipeline removes duplicates. Across the whole
dataset it found exactly one, which tells me the reconnecting works.
Third, I built all of this on free accounts. So everything had to fit: the full history stays in Databricks, and only
the small slice the board needs goes to MongoDB, which gives me just 512 megabytes.

## Slide 6: EDA, shape and distributions (0:35)

**Show:** slide 6. Stat cards first, then the left chart (events per second by hour), then the right chart
(edit size, log scale).

**Say:**
Before building any scoring, I spent time understanding the data. I explored the first three weeks: 64.4 million
events, from 853 different wikis.
A few things jumped out. It never stops: as you see on the left, there wasn't a single empty hour. And a huge share of
it is bots, 43.3 percent of everything.
On the right are edit sizes. Most edits are small, but a few remove huge amounts, up to about 2 megabytes at once. I
assumed those were vandals. They weren't. They were bots archiving old pages and people cleaning up their own pages.

## Slide 7: What EDA changed (0:40)

**Show:** slide 7 (six cards). For each one, read the finding, then point at the orange decision under it.

**Say:**
Surprises like that changed how I built WikiWatch. Let me walk through a few.
I expected vandals to show up as anonymous IP addresses. There were zero. Wikipedia now gives anonymous users temporary
accounts, so that's what I track instead.
I planned to detect reverts by reading the edit comment, like most projects do. But only about a quarter of reverts
say what they undid, and the method only works in English. That's why I switched to the revert tags.
13 percent of reverts are people undoing their own mistake. That's not an attack, so I ignore those.
And since the giant deletions were harmless bots, I leave bots out and dampen the effect of big deletions, so one huge
edit can't top the board on its own.

---

# Part 3: What I built

## Slide 8: Architecture (0:45)

**Show:** slide 8. Trace the boxes left to right with the cursor as you name each step, then the three cards below.

**Say:**
So here's what I built. It's one pipeline that runs in the cloud on Databricks, and it goes left to right.
It collects the latest edits and stores them raw. Then it cleans them, removes duplicates and attaches the revert tags.
Then it scores every page, every hour, by comparing it with how that same page normally behaves over the past week.
A page that's suddenly much busier than normal, with people undoing each other, stands out.
The top pages go to MongoDB Atlas, and a small website shows them as the board.
I used each tool for what it's good at: Databricks and Spark for crunching the full history, MongoDB for serving the
board quickly with search built in, and DuckDB for double-checking the results.

## Slide 9: Data model (0:30)

**Show:** slide 9 (layer table). Go row by row, and end on the attack score formula at the bottom.

**Say:**
Under the hood, the data moves through four layers, and each one has a check. The raw layer matches exactly what
I collected. The clean layer has no duplicates, and every revert is linked to the edit it undid. Then the scored pages,
with the attack score shown at the bottom, where reverts count the most.
One choice I want to point out: the answers, meaning which edits really got reverted, never go to MongoDB. So neither
the board nor the AI can cheat.

## Slide 10: Queries and performance (0:35)

**Show:** slide 10. Left card while you talk about the queries, right cards while you talk about performance.

**Say:**
The analysis itself is a set of SQL queries, all in the repo. They join the two parts of the stream, link each
revert to the edits it undid, rank the pages each hour, and test the board against random pages.
I also had to make it efficient enough for a free account. The data is split by date, so each run only touches recent
days, and only new files get read. The first full run, over everything, took 17 minutes.

## Slide 11: It runs, and it is right (0:45)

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
Wikipedia got each hour on one day. All three gave exactly 254,579, and every single hour matched.

---

# Part 4: Does it work?

## Slide 12: Why revert tags (0:30)

**Show:** slide 12. Point at the enwiki bar at the top, then the bars near zero at the bottom, then the three cards.

**Say:**
So, what did I find? First, why those revert tags mattered so much.
The usual method, reading the comment, finds only 31.1 percent of reverts. Look at the chart: it does reasonably on
English, but on French it finds 1.4 percent, and on Russian almost nothing. Without the tags, this project would only
work in English.

## Slide 13: Who gets reverted (0:30)

**Show:** slide 13. The chart first (top bar against bottom bar), then the three cards.

**Say:**
Second, who gets reverted. Edits from temporary accounts get reverted about 1 in 5 times. From experienced
editors, fewer than 1 in 100. That's 28.5 times less.
The good news is that risky edits get caught faster. The bad news, on the right: just over half of all reverted edits
stay live for more than an hour. That's the gap WikiWatch is trying to close.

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
Here's the board, live. Each row is a page under attack, with its score and the reason
it was flagged. I can click one to see the actual edits. And I can search, say for "vandalism", using the search built
into MongoDB.

**Say (back on the slide):**
So, does it help? I tested it by going back through every hour of data. Each hour, I
compared the board's top 20 pages with 20 random pages, and checked which ones had a bad edit still live that someone
fixed later.
The board: 11.8 percent. Random: 0.9 percent. Over the whole test, the board would have pointed volunteers to 3,562 of
these edits, a median of 1 hour 45 minutes before anyone fixed them. Random picks found 153.
To be fair, 20 pages an hour can't cover everything: it catches about 2.5 percent of them. It's a place to start, not
a complete solution.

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
Last, I wanted to see what AI could add.

**Say (during the demo):**
Here I'm asking Claude about the board, right inside my editor. It connects to the
database through MongoDB's MCP server, as a read-only user, so it can look but not change anything. And it explains why
these pages were flagged.

**Say (back on the slide):**
But can Claude actually judge an edit? I had it look at 100 edits, only the change
itself, nothing about what happened later, and label each one as vandalism or not. Then I compared its labels with what
really happened, for the 81 edits I could check.
Claude flagged 12 edits as vandalism, and all 12 had really been reverted. It doesn't catch everything, about half,
but when it says vandalism, it's right. Simple rules, like flagging every temporary account, are right less than 40
percent of the time.
It's a small sample, so I'd call it promising, not proven. But it makes a great second opinion.

## Slide 16: Conclusions (0:40)

**Show:** slide 16 (three columns). What works, then Limits, then Next. End on the links line.

**Say:**
So, to wrap up. Vandalism on Wikipedia stays live because volunteers don't know where to look. WikiWatch watches
every edit and points them to the right pages: 13 times better than chance, and a median of 1 hour 45 minutes before
the fix.
Along the way I learned that you need Wikipedia's own revert tags to do this in every language, and that Claude makes a
strong second check.
It has limits: it only shows 20 pages an hour, and a revert isn't always vandalism. Next, I'd run it more often, show
Claude's opinion right on the board, and use a longer history.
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
