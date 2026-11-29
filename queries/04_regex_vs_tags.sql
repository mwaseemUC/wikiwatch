-- name: regex_vs_tags
-- title: English comment regex vs MediaWiki's language-neutral revert data, on edits both feeds cover
-- note: Only silver_edits rows with has_page_change (page_change has the same (wiki, rev_id)), type = 'edit'.
--       tag revert = page_change revision.revert present (undo / rollback / manual). regex revert = is_revert_comment.
--       recall_of_regex = share of tag reverts the regex also caught; precision_of_regex = share of regex hits that are tag reverts.

-- (a) overall confusion table
SELECT is_revert_comment AS regex_revert, revert_method IS NOT NULL AS tag_revert, count(*) AS edits
FROM workspace.wikiwatch.silver_edits
WHERE has_page_change AND type = 'edit'
GROUP BY 1, 2
ORDER BY 1, 2;

-- (b) per wiki, top 15 by tag reverts: where English matching fails
SELECT wiki,
       count_if(revert_method IS NOT NULL) AS tag_reverts,
       count_if(is_revert_comment) AS regex_reverts,
       count_if(revert_method IS NOT NULL AND is_revert_comment) AS both_methods,
       round(100 * count_if(revert_method IS NOT NULL AND is_revert_comment)
             / nullif(count_if(revert_method IS NOT NULL), 0), 1) AS recall_of_regex_pct,
       round(100 * count_if(revert_method IS NOT NULL AND is_revert_comment)
             / nullif(count_if(is_revert_comment), 0), 1) AS precision_of_regex_pct
FROM workspace.wikiwatch.silver_edits
WHERE has_page_change AND type = 'edit' AND wiki NOT RLIKE '^test'
GROUP BY wiki
ORDER BY tag_reverts DESC
LIMIT 15;

-- (c) by method: manual reverts (restoring an old version by hand) rarely say "revert" in the comment
SELECT revert_method, count(*) AS tag_reverts,
       round(100 * count_if(is_revert_comment) / count(*), 1) AS regex_caught_pct
FROM workspace.wikiwatch.silver_edits
WHERE has_page_change AND type = 'edit' AND revert_method IS NOT NULL
GROUP BY 1
ORDER BY 2 DESC;
