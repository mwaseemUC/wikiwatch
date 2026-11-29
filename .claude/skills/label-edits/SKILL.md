---
name: label-edits
description: Label a random sample of edits from WikiWatch's flagged pages (MongoDB Atlas, read-only MCP) as vandalism or good faith, blind to whether they were reverted, and save the labels as a CSV for scoring against real reverts. Use when asked to "label edits", "run the AI step" or "score Claude".
---

# Label edits (WikiWatch AI step)

You are labeling Wikipedia edits that WikiWatch flagged, to measure whether an LLM can tell vandalism from good-faith
edits. Your labels are scored afterwards against **real reverts** by `ai/score_labels.py`. The evaluation is only
valid if you stay blind to the outcome, so the rules below are strict.

## Hard rules

1. **Read-only.** Use the `mongodb` MCP server (it connects as a read-only Atlas user). Never try to write to Atlas.
2. **Stay blind.** Do not look for whether an edit was reverted. That means: no page history, no later revisions,
   no `action=query&prop=revisions`, no user contribution or block logs, no talk pages. Ground truth is not in Atlas
   on purpose. If you see revert evidence by accident, set `used_leak=true` for that edit.
3. **Label edits, not reverts.** Skip edits where `is_revert` is true and bot edits (`is_bot`).
4. **Only edits at least 24 hours older than the newest window**, so the true answer had time to happen.
5. **Every edit gets a label.** If you cannot tell, use `unclear`. Never skip silently.
6. **No invented facts.** The rationale must cite what you saw (comment, size change, diff text, editor type).

## Steps

1. **Find the newest window**: MCP `find` on `wikiwatch.flagged_pages`, sort `{window_start: -1}`, limit 1.
2. **Sample** with MCP `aggregate` on `wikiwatch.flagged_pages` (use the size the user asked for, default 100):
   ```json
   [
     {"$match": {"window_start": {"$lte": "<newest minus 24 h, as a date>"}}},
     {"$unwind": "$edits"},
     {"$match": {"edits.is_bot": false, "edits.is_revert": false}},
     {"$sample": {"size": 100}},
     {"$project": {"_id": 0, "wiki": 1, "title": 1, "server_name": 1, "attack_score": 1, "reasons": 1,
                   "edit": "$edits"}}
   ]
   ```
3. **Fetch each diff** (allowed, it shows only this one edit) with Bash `curl -s` and a generic User-Agent:
   `https://<server_name>/w/api.php?action=compare&fromrev=<edit.rev_old>&torev=<edit.rev_new>&prop=diff|diffsize&format=json`
   Read the added and removed text. If the diff is hidden or fails, label from metadata and set `used_diff=false`.
   Pause about 0.2 s between requests.
4. **Label** each edit:
   - `vandalism`: deliberately damaging (nonsense, insults, blanking without reason, hoaxes, spam links, BLP attacks,
     changing numbers or names with no source in a way that looks intentional).
   - `good_faith`: a genuine attempt to improve, even if clumsy, unsourced or likely to be reverted for policy reasons.
   - `unclear`: not enough evidence.
   - `p_vandalism`: your probability (0.00 to 1.00) that the edit is vandalism.
   - `rationale`: one sentence, citing evidence. Avoid em dashes.
   Do not use the page's attack score as evidence about this edit; judge the edit itself.
5. **Save** to `ai/labels/labels_<YYYY-MM-DD>.csv` (UTF-8, header row, quote fields with commas):
   `event_id,wiki,title,rev_old,rev_new,editor_is_anon,editor_edit_count,byte_delta,label,p_vandalism,rationale,used_diff,used_leak,model,labeled_at`
   `model` = the model you are running as. `labeled_at` = UTC ISO time.
6. **Score** by telling the user to run (Claude Code does not run it if the user prefers to run scripts themselves):
   ```powershell
   python ai\score_labels.py --labels ai\labels\labels_<date>.csv --truth C:\wikiwatch-data\exports\edit_truth
   ```
   (`exports\edit_truth` is downloaded from the Databricks `exports` volume; see README "AI step").
7. Report: how many labeled, label counts, how many used diffs, any leaks. Do not report accuracy yourself; only the
   scoring script's output counts.
