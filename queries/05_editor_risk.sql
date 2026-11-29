-- name: editor_risk
-- title: Share of human edits later reverted by someone else, by editor type and experience
-- note: edit_truth.was_reverted comes from silver_revert_links with self-reverts excluded. Experience = editor_edit_count
--       from page_change, so only edits with has_page_change. Human = not is_bot. Lower bound: reverts that happen after
--       the end of the collected data are not seen.
SELECT CASE WHEN e.is_anon THEN '1 temporary account'
            WHEN e.editor_edit_count < 10 THEN '2 registered, < 10 edits'
            WHEN e.editor_edit_count < 100 THEN '3 registered, 10-99 edits'
            WHEN e.editor_edit_count < 1000 THEN '4 registered, 100-999 edits'
            ELSE '5 registered, 1000+ edits' END AS editor,
       count(*) AS human_edits,
       count_if(t.was_reverted) AS reverted,
       round(100 * count_if(t.was_reverted) / count(*), 3) AS reverted_pct,
       percentile_approx(t.time_to_revert_s, 0.5) AS median_time_to_revert_s
FROM workspace.wikiwatch.silver_edits e
JOIN workspace.wikiwatch.edit_truth t USING (event_id)
WHERE e.type = 'edit' AND NOT e.is_bot AND e.has_page_change AND e.is_wikipedia
GROUP BY 1
ORDER BY 1;
