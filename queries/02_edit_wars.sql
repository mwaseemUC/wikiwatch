-- name: edit_wars
-- title: Edit wars per wiki, and the pages that are fought over on more than one day
-- note: edit war = >= 3 non-self reverts by >= 2 distinct reverting users in one 1-hour page window
--       (EDIT_WAR_MIN_REVERTS / EDIT_WAR_MIN_USERS in wikiwatch_lib.py). Wikipedia language editions only (is_wikipedia in wikiwatch_lib.py).

-- (a) per wiki
SELECT wiki,
       count_if(is_edit_war) AS war_windows,
       count(DISTINCT CASE WHEN is_edit_war THEN title END) AS war_pages,
       count_if(reverts >= 1) AS windows_with_revert,
       round(100 * count_if(is_edit_war) / nullif(count_if(reverts >= 1), 0), 2) AS war_pct_of_revert_windows
FROM workspace.wikiwatch.gold_page_window
WHERE is_wikipedia
GROUP BY wiki
HAVING count_if(is_edit_war) > 0
ORDER BY war_windows DESC
LIMIT 20;

-- (b) recurring targets
SELECT wiki, title,
       count_if(is_edit_war) AS war_windows,
       count(DISTINCT CASE WHEN is_edit_war THEN date(window_start) END) AS war_days,
       sum(reverts) AS reverts_total,
       max(reverting_users) AS max_reverting_users_in_one_hour,
       min(CASE WHEN is_edit_war THEN window_start END) AS first_war,
       max(CASE WHEN is_edit_war THEN window_start END) AS last_war
FROM workspace.wikiwatch.gold_page_window
WHERE is_wikipedia
GROUP BY wiki, title
HAVING count(DISTINCT CASE WHEN is_edit_war THEN date(window_start) END) >= 2
ORDER BY war_days DESC, war_windows DESC
LIMIT 25;
