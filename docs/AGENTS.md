# How AI agents were used and controlled in WikiWatch

WikiWatch used Claude in two different roles. Each one was controlled through files that are checked into this repo.

## 1. Claude Code as the coding assistant

| Control | File | What it enforces |
|---|---|---|
| Project instructions | [`CLAUDE.md`](../CLAUDE.md) | Problem, data source, data model (kept in sync with the code), environment and the rules below. Claude Code loads it at the start of every session |
| Human runs the jobs | `CLAUDE.md` rule 0 | Claude writes scripts; Mohammed runs the collector, uploads and Databricks jobs himself. Claude may run short checks only (syntax, a 30-second smoke test, `--help`, local Spark tests on sample files) |
| No invented numbers | `CLAUDE.md` rules 1 and 2 | Every figure in a slide or summary comes from collected data, with the query that produced it written next to it (`eda/output/eda_summary.md`, `queries/`) |
| Data stays out of OneDrive | `CLAUDE.md` Environment | Raw data lives in `C:\wikiwatch-data`; `.gitignore` blocks data files as a second line of defence |
| Secrets | `CLAUDE.md` rule 4, `.env.example` | Connection strings and tokens live in `.env` / GitHub secrets / Vercel env vars, never in code or output |
| Progress log | `README.md` "Progress log" | Updated at the end of every session, with the numbers each run produced |
| Testing before cloud runs | `tests/local_spark_check.py` | The Spark logic (`databricks/wikiwatch_lib.py`) and every Spark SQL file run locally on real sample files before they go to Databricks |

## 2. Claude as the labeler (the AI step in the pipeline)

| Control | File | What it enforces |
|---|---|---|
| Skill | [`.claude/skills/label-edits/SKILL.md`](../.claude/skills/label-edits/SKILL.md) | The exact procedure: sample, fetch only that edit's diff, label `vandalism` / `good_faith` / `unclear` with `p_vandalism` and a cited rationale, save the CSV. Hard rules: read-only, stay blind to the outcome, label every sampled edit, no invented facts |
| Read-only data access | [`.mcp.json`](../.mcp.json) | MongoDB MCP server started with `--readOnly` and a read-only Atlas user (`WIKIWATCH_MCP_URI`) |
| Blind by design | `databricks/05_export.py` | Ground truth (`edit_truth`) is exported separately and never loaded into Atlas, so the labeler cannot read the answer even by accident |
| Leak tracking | `used_leak` column | If revert evidence is seen anyway, the edit is marked and `ai/score_labels.py` drops it |
| Independent scoring | [`ai/score_labels.py`](../ai/score_labels.py) | A script, not Claude, scores the labels against real reverts and compares them with three simple baselines on the same edits |

## Why two roles

Coding help speeds up building the pipeline, but it doesn't produce findings. The labeler is part of the system, and it
is measured: its precision and recall against what Wikipedia's own patrollers actually reverted are a result of the
project, reported next to rule-based baselines.
