# WikiWatch EDA summary

Generated 2026-11-29 01:36 UTC by `eda/run_eda.py` from `C:\wikiwatch-data\staging\events.parquet`. Data window (meta.dt): 2026-11-08 02:27:53.008000 to 2026-11-29 00:44:53.710000 UTC; 64,386,425 deduped events.

Every number below is the result of the query printed under it. Queries are also in `eda/queries.sql`. `events` in the SQL is a view over the deduped staging parquet.

Caveats: revert detection is a comment regex (English-centric, defined once in query `stage_raw`); human edit = `type = 'edit'` and not bot; the first and last day/hour of the window are partial.

## Surprises

- `page_id` is NULL for 100.0% of rows: the recentchange feed does not carry it, so pages are identified by (wiki, title). Source: query `nulls_per_column`.
- 1 duplicate event_ids were removed (query `dup_stats`).
- The busiest wiki is `commonswiki` (35.455% of events), not enwiki (query `top_wikis`). Wikidata and Commons traffic is mostly bots and tooling.
- Only 33,813 reverts (24.441%) name the undone revision in their comment (current enwiki format `Undid revision [[Special:Diff/N|N]]`); the rest are linked through the revert's `rev_old` (query `revert_link_sources`).
- 87.2% of linked reverts matched an edit inside the collected window (query `ttr_summary`); the rest undid edits older than the window.
- 17,991 reverts (13.004%) are self-reverts, a user undoing their own edit (query `self_revert_stats`); they are excluded from the page-window signals.
- Temporary accounts ('~...') are 4.227% of human edits and IP-address edits are 0 (query `anon_breakdown`): anonymous editing now happens through temporary accounts, so IP-only anonymity checks would miss it.
- Review the charts and the tables by hand for anything else odd before putting it on slides.

## Results

### Duplicates removed by the dedupe

| rows_read | rows_after_dedup | duplicates |
|---|---|---|
| 64,386,426 | 64,386,425 | 1 |

Query `dup_stats`:

```sql
WITH a AS (SELECT count(*) AS rows_read FROM read_parquet('C:/wikiwatch-data/staging/events_raw_tmp.parquet')),
b AS (SELECT count(*) AS rows_after_dedup FROM read_parquet('C:/wikiwatch-data/staging/events.parquet'))
SELECT rows_read, rows_after_dedup, rows_read - rows_after_dedup AS duplicates FROM a, b;
```

### Shape: rows, date range, rate, distinct counts

_events_per_sec = rows / (last event_ts - first event_ts). Distinct pages = distinct (wiki, title)._

| rows | first_event_ts | last_event_ts | span_seconds | events_per_sec | distinct_wikis | distinct_pages | distinct_users |
|---|---|---|---|---|---|---|---|
| 64,386,425 | 2026-11-08 02:27:53.008000 | 2026-11-29 00:44:53.710000 | 1,808,220.7 | 35.6076 | 853 | 26,775,506 | 621,406 |

Query `shape`:

```sql
SELECT
  count(*) AS rows,
  min(event_ts) AS first_event_ts,
  max(event_ts) AS last_event_ts,
  epoch(max(event_ts)) - epoch(min(event_ts)) AS span_seconds,
  count(*) / (epoch(max(event_ts)) - epoch(min(event_ts))) AS events_per_sec,
  count(DISTINCT wiki) AS distinct_wikis,
  count(DISTINCT (wiki, title)) AS distinct_pages,
  count(DISTINCT "user") AS distinct_users
FROM events;
```

### Events per second by hour of day (UTC)

_Average over all full hours observed; the first and last (partial) hour buckets are excluded._

| hour_utc | hours_observed | events | events_per_sec |
|---|---|---|---|
| 0 | 20 | 2,368,336 | 32.8936 |
| 1 | 20 | 2,311,985 | 32.1109 |
| 2 | 20 | 2,215,073 | 30.7649 |
| 3 | 21 | 2,505,389 | 33.1401 |
| 4 | 21 | 2,443,767 | 32.325 |
| 5 | 21 | 2,366,242 | 31.2995 |
| 6 | 21 | 2,422,059 | 32.0378 |
| 7 | 21 | 2,399,545 | 31.74 |
| 8 | 21 | 2,566,523 | 33.9487 |
| 9 | 21 | 2,656,546 | 35.1395 |
| 10 | 21 | 2,731,250 | 36.1276 |
| 11 | 21 | 2,673,865 | 35.3686 |
| 12 | 21 | 2,667,683 | 35.2868 |
| 13 | 21 | 2,835,835 | 37.511 |
| 14 | 21 | 2,951,061 | 39.0352 |
| 15 | 21 | 2,898,387 | 38.3385 |
| 16 | 21 | 2,940,100 | 38.8902 |
| 17 | 21 | 2,939,171 | 38.8779 |
| 18 | 21 | 2,938,035 | 38.8629 |
| 19 | 21 | 3,004,806 | 39.7461 |
| 20 | 21 | 3,099,565 | 40.9995 |
| 21 | 21 | 3,171,082 | 41.9455 |
| 22 | 21 | 2,758,709 | 36.4909 |
| 23 | 21 | 2,446,532 | 32.3615 |

Query `by_hour_of_day`:

```sql
WITH h AS (SELECT date_trunc('hour', event_ts) AS hr, count(*) AS n FROM events GROUP BY 1),
b AS (SELECT * FROM h WHERE hr > (SELECT min(hr) FROM h) AND hr < (SELECT max(hr) FROM h))
SELECT hour(hr) AS hour_utc, count(*) AS hours_observed, CAST(sum(n) AS BIGINT) AS events, sum(n) / (3600.0 * count(*)) AS events_per_sec
FROM b GROUP BY 1 ORDER BY 1;
```

### Event-hours with zero events between first and last event

_(no rows)_

Query `empty_hours`:

```sql
WITH h AS (SELECT date_trunc('hour', event_ts) AS hr, count(*) AS n FROM events GROUP BY 1),
rng AS (SELECT min(hr) AS lo, max(hr) AS hi FROM h),
allh AS (SELECT unnest(generate_series(lo, hi, INTERVAL 1 HOUR)) AS hr FROM rng)
SELECT allh.hr AS empty_hour FROM allh LEFT JOIN h USING (hr) WHERE h.n IS NULL ORDER BY 1;
```

### Nulls per column

| column_name | null_count | null_pct |
|---|---|---|
| page_id | 64,386,425 | 100.0 |
| reverted_rev_id | 64,248,079 | 99.785 |
| log_action | 60,211,704 | 93.516 |
| log_type | 60,211,704 | 93.516 |
| patrolled | 38,889,752 | 60.401 |
| byte_delta | 31,941,107 | 49.608 |
| length_old | 31,941,107 | 49.608 |
| rev_old | 31,941,107 | 49.608 |
| length_new | 28,782,171 | 44.702 |
| minor | 28,782,171 | 44.702 |
| rev_new | 28,782,171 | 44.702 |
| user | 728 | 0.001 |
| bot | 0 | 0 |
| comment | 0 | 0 |
| event_id | 0 | 0 |
| event_ts | 0 | 0 |
| ingested_at | 0 | 0 |
| namespace | 0 | 0 |
| server_name | 0 | 0 |
| title | 0 | 0 |
| type | 0 | 0 |
| wiki | 0 | 0 |

Query `nulls_per_column`:

```sql
WITH n AS (
  SELECT
    count(*) - count(event_id) AS event_id,
    count(*) - count(event_ts) AS event_ts,
    count(*) - count(ingested_at) AS ingested_at,
    count(*) - count(wiki) AS wiki,
    count(*) - count(server_name) AS server_name,
    count(*) - count(type) AS type,
    count(*) - count(namespace) AS namespace,
    count(*) - count(title) AS title,
    count(*) - count(page_id) AS page_id,
    count(*) - count("user") AS "user",
    count(*) - count(bot) AS bot,
    count(*) - count(minor) AS minor,
    count(*) - count(patrolled) AS patrolled,
    count(*) - count(comment) AS comment,
    count(*) - count(length_old) AS length_old,
    count(*) - count(length_new) AS length_new,
    count(*) - count(byte_delta) AS byte_delta,
    count(*) - count(rev_old) AS rev_old,
    count(*) - count(rev_new) AS rev_new,
    count(*) - count(log_type) AS log_type,
    count(*) - count(log_action) AS log_action,
    count(*) - count(reverted_rev_id) AS reverted_rev_id
  FROM events
)
SELECT column_name, null_count, round(100.0 * null_count / (SELECT count(*) FROM events), 3) AS null_pct
FROM n UNPIVOT (null_count FOR column_name IN (event_id, event_ts, ingested_at, wiki, server_name, type, namespace, title, page_id, "user", bot, minor, patrolled, comment, length_old, length_new, byte_delta, rev_old, rev_new, log_type, log_action, reverted_rev_id))
ORDER BY null_count DESC, column_name;
```

### Event types

| type | events | pct |
|---|---|---|
| edit | 32,445,318 | 50.392 |
| categorize | 24,607,450 | 38.218 |
| log | 4,174,721 | 6.484 |
| new | 3,158,936 | 4.906 |

Query `event_types`:

```sql
SELECT type, count(*) AS events, round(100.0 * count(*) / sum(count(*)) OVER (), 3) AS pct
FROM events GROUP BY 1 ORDER BY 2 DESC;
```

### Top 15 wikis by events

| wiki | events | pct_of_all |
|---|---|---|
| commonswiki | 22,828,123 | 35.455 |
| wikidatawiki | 9,861,939 | 15.317 |
| enwiki | 7,894,580 | 12.261 |
| zhwikisource | 2,232,301 | 3.467 |
| arwiki | 2,050,233 | 3.184 |
| enwiktionary | 1,339,242 | 2.08 |
| frwiki | 1,065,040 | 1.654 |
| mgwiktionary | 983,063 | 1.527 |
| ruwiki | 837,771 | 1.301 |
| zhwiki | 822,935 | 1.278 |
| dewiki | 712,949 | 1.107 |
| ruwiktionary | 642,374 | 0.998 |
| ttwiki | 584,199 | 0.907 |
| kaawiki | 494,701 | 0.768 |
| elwiktionary | 494,409 | 0.768 |

Query `top_wikis`:

```sql
SELECT wiki, count(*) AS events, round(100.0 * count(*) / (SELECT count(*) FROM events), 3) AS pct_of_all
FROM events GROUP BY 1 ORDER BY 2 DESC LIMIT 15;
```

### Bot vs human, all events

| actor | events | pct |
|---|---|---|
| human | 36,528,898 | 56.734 |
| bot | 27,857,527 | 43.266 |

Query `bot_human_overall`:

```sql
SELECT CASE WHEN bot THEN 'bot' ELSE 'human' END AS actor, count(*) AS events,
  round(100.0 * count(*) / sum(count(*)) OVER (), 3) AS pct
FROM events GROUP BY 1 ORDER BY 2 DESC;
```

### Bot vs human, top 15 wikis (all events)

| wiki | events | bot_events | human_events | bot_pct |
|---|---|---|---|---|
| commonswiki | 22,828,123 | 10,999,222 | 11,828,901 | 48.18 |
| wikidatawiki | 9,861,939 | 839,827 | 9,022,112 | 8.52 |
| enwiki | 7,894,580 | 2,284,657 | 5,609,923 | 28.94 |
| zhwikisource | 2,232,301 | 2,200,093 | 32,208 | 98.56 |
| arwiki | 2,050,233 | 1,834,924 | 215,309 | 89.5 |
| enwiktionary | 1,339,242 | 747,083 | 592,159 | 55.78 |
| frwiki | 1,065,040 | 259,073 | 805,967 | 24.33 |
| mgwiktionary | 983,063 | 982,998 | 65 | 99.99 |
| ruwiki | 837,771 | 314,243 | 523,528 | 37.51 |
| zhwiki | 822,935 | 483,549 | 339,386 | 58.76 |
| dewiki | 712,949 | 145,459 | 567,490 | 20.4 |
| ruwiktionary | 642,374 | 569,984 | 72,390 | 88.73 |
| ttwiki | 584,199 | 579,971 | 4,228 | 99.28 |
| kaawiki | 494,701 | 149,291 | 345,410 | 30.18 |
| elwiktionary | 494,409 | 483,780 | 10,629 | 97.85 |

Query `bot_human_top_wikis`:

```sql
WITH top AS (SELECT wiki FROM events GROUP BY 1 ORDER BY count(*) DESC LIMIT 15)
SELECT wiki, count(*) AS events, count(*) FILTER (WHERE bot) AS bot_events,
  count(*) FILTER (WHERE NOT bot) AS human_events,
  round(100.0 * count(*) FILTER (WHERE bot) / count(*), 2) AS bot_pct
FROM events WHERE wiki IN (SELECT wiki FROM top) GROUP BY 1 ORDER BY 2 DESC;
```

### Namespaces (top 15 by events; all event types)

| namespace | events | pct |
|---|---|---|
| 14 | 25,507,084 | 39.616 |
| 0 | 21,674,430 | 33.663 |
| 6 | 10,922,766 | 16.964 |
| 2 | 1,824,720 | 2.834 |
| 104 | 1,153,949 | 1.792 |
| 3 | 713,615 | 1.108 |
| 1 | 622,601 | 0.967 |
| 4 | 561,434 | 0.872 |
| 10 | 443,409 | 0.689 |
| 118 | 124,866 | 0.194 |
| 15 | 112,960 | 0.175 |
| 102 | 109,049 | 0.169 |
| 146 | 103,783 | 0.161 |
| 7 | 84,613 | 0.131 |
| 100 | 61,589 | 0.096 |

Query `namespaces`:

```sql
SELECT namespace, count(*) AS events, round(100.0 * count(*) / (SELECT count(*) FROM events), 3) AS pct
FROM events GROUP BY 1 ORDER BY 2 DESC LIMIT 15;
```

### Anonymous vs registered among human edits

_IP = IPv4 or IPv6 username; temporary = username starts with "~". is_anon = IP or temporary._

| user_kind | human_edits | pct |
|---|---|---|
| registered | 17,253,079 | 95.773 |
| anonymous (temporary account) | 761,545 | 4.227 |

Query `anon_breakdown`:

```sql
SELECT CASE WHEN is_anon_ip THEN 'anonymous (IP address)' WHEN is_anon_temp THEN 'anonymous (temporary account)'
            ELSE 'registered' END AS user_kind,
  count(*) AS human_edits, round(100.0 * count(*) / sum(count(*)) OVER (), 3) AS pct
FROM events WHERE type = 'edit' AND NOT bot GROUP BY 1 ORDER BY 2 DESC;
```

### byte_delta histogram data (log10 buckets of |byte_delta|, 5 buckets per decade)

_Edits with byte_delta = 0 are excluded from this histogram._

| direction | log10_abs_bucket | edits |
|---|---|---|
| added | 0 | 495,425 |
| added | 0.2 | 286,313 |
| added | 0.4 | 196,195 |
| added | 0.6 | 751,364 |
| added | 0.8 | 452,979 |
| added | 1 | 1,004,853 |
| added | 1.2 | 1,342,061 |
| added | 1.4 | 1,085,131 |
| added | 1.6 | 1,880,828 |
| added | 1.8 | 2,059,907 |
| added | 2 | 1,303,892 |
| added | 2.2 | 1,505,645 |
| added | 2.4 | 2,077,957 |
| added | 2.6 | 2,062,782 |
| added | 2.8 | 831,443 |
| added | 3 | 2,902,344 |
| added | 3.2 | 3,271,474 |
| added | 3.4 | 2,066,312 |
| added | 3.6 | 389,487 |
| added | 3.8 | 313,192 |
| added | 4 | 29,787 |
| added | 4.2 | 14,340 |
| added | 4.4 | 10,151 |
| added | 4.6 | 7,907 |
| added | 4.8 | 3,474 |
| added | 5 | 2,686 |
| added | 5.2 | 2,274 |
| added | 5.4 | 883 |
| added | 5.6 | 419 |
| added | 5.8 | 131 |
| added | 6 | 27 |
| added | 6.2 | 12 |
| added | 6.4 | 1 |
| removed | 0 | 304,506 |
| removed | 0.2 | 284,679 |
| removed | 0.4 | 225,749 |
| removed | 0.6 | 302,193 |
| removed | 0.8 | 203,653 |
| removed | 1 | 322,346 |
| removed | 1.2 | 400,284 |
| removed | 1.4 | 443,384 |
| removed | 1.6 | 589,050 |
| removed | 1.8 | 537,286 |
| removed | 2 | 442,354 |
| removed | 2.2 | 212,448 |
| removed | 2.4 | 162,136 |
| removed | 2.6 | 195,545 |
| removed | 2.8 | 100,625 |
| removed | 3 | 92,774 |
| removed | 3.2 | 77,569 |
| removed | 3.4 | 29,716 |
| removed | 3.6 | 19,405 |
| removed | 3.8 | 15,947 |
| removed | 4 | 12,755 |
| removed | 4.2 | 7,961 |
| removed | 4.4 | 4,888 |
| removed | 4.6 | 3,549 |
| removed | 4.8 | 2,190 |
| removed | 5 | 1,031 |
| removed | 5.2 | 720 |
| removed | 5.4 | 433 |
| removed | 5.6 | 329 |
| removed | 5.8 | 202 |
| removed | 6 | 63 |
| removed | 6.2 | 97 |

Query `byte_hist`:

```sql
SELECT CASE WHEN byte_delta > 0 THEN 'added' ELSE 'removed' END AS direction,
  floor(log10(abs(byte_delta)) * 5) / 5 AS log10_abs_bucket, count(*) AS edits
FROM events WHERE type = 'edit' AND byte_delta IS NOT NULL AND byte_delta <> 0
GROUP BY 1, 2 ORDER BY 1, 2;
```

### Edits with byte_delta = 0 and edits with unknown byte_delta

| zero_delta_edits | null_delta_edits | edits |
|---|---|---|
| 1,097,775 | 0 | 32,445,318 |

Query `byte_zero`:

```sql
SELECT count(*) FILTER (WHERE byte_delta = 0) AS zero_delta_edits,
  count(*) FILTER (WHERE byte_delta IS NULL) AS null_delta_edits, count(*) AS edits
FROM events WHERE type = 'edit';
```

### 10 largest deletions (edits)

| event_ts | wiki | title | user | byte_delta | comment |
|---|---|---|---|---|---|
| 2026-11-26 15:34:48.893000 | plwiki | Dyskusja wikipedysty:KamilosR/Wikidata Newsletter | Wargo | -2,096,879 | Odbarczenie; stan strony można przejrzeć za pomocą historii |
| 2026-11-08 21:45:11.120000 | enwiki | User talk:DrThneed/Newsletters | DrThneed | -2,096,360 | clean up overflowing page |
| 2026-11-22 20:04:30.389000 | zhwiki | User:Cewbot/log/20230418 | Cewbot | -2,091,361 | [[Project:ARCHIVE\|歸檔封存作業]]: [[User:Cewbot/log/20230418]] → [[User:Cewbot/log/20230418/存檔179]] 101231 |
| 2026-11-15 20:04:58.026000 | zhwiki | User:Cewbot/log/20230418 | Cewbot | -2,089,855 | [[Project:ARCHIVE\|歸檔封存作業]]: [[User:Cewbot/log/20230418]] → [[User:Cewbot/log/20230418/存檔178]] 102058 |
| 2026-11-08 20:04:41.870000 | zhwiki | User:Cewbot/log/20230418 | Cewbot | -2,077,081 | [[Project:ARCHIVE\|歸檔封存作業]]: [[User:Cewbot/log/20230418]] → [[User:Cewbot/log/20230418/存檔177]] 100459 |
| 2026-11-17 08:48:44.545000 | plwiki | Wikipedysta:Malarz pl/szablony/Jednostka administracyjna infobox/pierwsze zdanie | MalarzBOT | -2,019,358 | MalarzBOT: regeneracja szablonu {{[[Szablon:Jednostka administracyjna infobox\|Jednostka administracy |
| 2026-11-15 00:23:35.084000 | plwiki | Wikipedysta:Malarz pl/szablony/Jednostka administracyjna infobox/pierwsze zdanie | MalarzBOT | -1,852,544 | MalarzBOT: regeneracja szablonu {{[[Szablon:Jednostka administracyjna infobox\|Jednostka administracy |
| 2026-11-13 23:55:19.666000 | plwiki | Wikipedysta:Malarz pl/szablony/Jednostka administracyjna infobox/pierwsze zdanie | MalarzBOT | -1,852,226 | MalarzBOT: regeneracja szablonu {{[[Szablon:Jednostka administracyjna infobox\|Jednostka administracy |
| 2026-11-12 22:37:33.319000 | plwiki | Wikipedysta:Malarz pl/szablony/Jednostka administracyjna infobox/pierwsze zdanie | MalarzBOT | -1,851,342 | MalarzBOT: regeneracja szablonu {{[[Szablon:Jednostka administracyjna infobox\|Jednostka administracy |
| 2026-11-13 13:59:11.409000 | plwiki | Wikipedysta:Malarz pl/szablony/Jednostka administracyjna infobox/pierwsze zdanie | MalarzBOT | -1,850,896 | MalarzBOT: regeneracja szablonu {{[[Szablon:Jednostka administracyjna infobox\|Jednostka administracy |

Query `top_deletions`:

```sql
SELECT event_ts, wiki, title, "user", byte_delta, left(comment, 100) AS comment
FROM events WHERE type = 'edit' AND byte_delta IS NOT NULL ORDER BY byte_delta ASC LIMIT 10;
```

### 10 largest additions (edits)

| event_ts | wiki | title | user | byte_delta | comment |
|---|---|---|---|---|---|
| 2026-11-13 03:26:07.700000 | wikidatawiki | Q116951302 | Keplersj | 2,520,722 | /* wbeditentity-update:0\| */ QuickStatements 3.0 [[:toollabs:qs-dev/batch/67450\|batch #67450]]: Bulk |
| 2026-11-13 04:22:43.979000 | wikidatawiki | Q114001527 | Keplersj | 2,109,359 | /* wbeditentity-update:0\| */ QuickStatements 3.0 [[:toollabs:qs-dev/batch/67450\|batch #67450]]: Bulk |
| 2026-11-21 00:23:45.527000 | enwiki | Wikipedia:Version 1.0 Editorial Team/Biography (sports and games) articles by quality log | WP 1.0 bot | 2,068,365 | Update logs for past 7 days |
| 2026-11-13 03:59:25.382000 | wikidatawiki | Q130305687 | Keplersj | 1,978,921 | /* wbeditentity-update:0\| */ QuickStatements 3.0 [[:toollabs:qs-dev/batch/67450\|batch #67450]]: Bulk |
| 2026-11-26 06:58:05.165000 | itwiki | Utente:Gerwoman/Fundación Sancho el Sabio | ListeriaBot | 1,939,555 | Wikidata list updated [V2] |
| 2026-11-13 03:36:27.543000 | wikidatawiki | Q116964372 | Keplersj | 1,931,135 | /* wbeditentity-update:0\| */ QuickStatements 3.0 [[:toollabs:qs-dev/batch/67450\|batch #67450]]: Bulk |
| 2026-11-26 06:05:50.659000 | eswiki | Usuario:Gerwoman/Fundación Sancho el Sabio | ListeriaBot | 1,892,955 | Wikidata list updated [V2] |
| 2026-11-09 00:49:21.112000 | enwiki | Wikipedia:Version 1.0 Editorial Team/United Kingdom articles by quality log | WP 1.0 bot | 1,849,268 | Update logs for past 7 days |
| 2026-11-27 00:45:23.398000 | enwiki | Wikipedia:Version 1.0 Editorial Team/United States articles by quality log | WP 1.0 bot | 1,800,134 | Update logs for past 7 days |
| 2026-11-08 18:19:43.228000 | dewiki | Borderline-Persönlichkeitsstörung | WikiHelper232 | 1,771,547 | Versionsgeschichte übernommen von der [[:en:Special:Permalink/1372297826\|englischen Wikipedia]] (Per |

Query `top_additions`:

```sql
SELECT event_ts, wiki, title, "user", byte_delta, left(comment, 100) AS comment
FROM events WHERE type = 'edit' AND byte_delta IS NOT NULL ORDER BY byte_delta DESC LIMIT 10;
```

### Revert rate of human edits, overall and enwiki

_revert_edit_pct = share of human edits that ARE reverts (comment regex). reverted_pct is in revert_anon_vs_registered._

| scope | human_edits | revert_edits | revert_edit_pct |
|---|---|---|---|
| all wikis | 18,014,624 | 136,743 | 0.759 |
| enwiki | 2,587,949 | 95,390 | 3.686 |

Query `revert_overall`:

```sql
SELECT 'all wikis' AS scope, count(*) AS human_edits, count(*) FILTER (WHERE is_revert) AS revert_edits,
  round(100.0 * count(*) FILTER (WHERE is_revert) / count(*), 3) AS revert_edit_pct
FROM events WHERE type = 'edit' AND NOT bot
UNION ALL
SELECT 'enwiki', count(*), count(*) FILTER (WHERE is_revert),
  round(100.0 * count(*) FILTER (WHERE is_revert) / count(*), 3)
FROM events WHERE type = 'edit' AND NOT bot AND wiki = 'enwiki';
```

### Revert rate of human edits, top 15 wikis by events

| wiki | human_edits | revert_edits | revert_edit_pct |
|---|---|---|---|
| wikidatawiki | 8,665,772 | 10,969 | 0.127 |
| commonswiki | 2,649,916 | 5,135 | 0.194 |
| enwiki | 2,587,949 | 95,390 | 3.686 |
| frwiki | 395,509 | 231 | 0.058 |
| dewiki | 390,949 | 701 | 0.179 |
| ruwiki | 230,024 | 54 | 0.023 |
| zhwiki | 180,688 | 1,174 | 0.65 |
| enwiktionary | 131,523 | 1,241 | 0.944 |
| arwiki | 70,022 | 22 | 0.031 |
| kaawiki | 53,446 | 2 | 0.004 |
| zhwikisource | 8,295 | 0 | 0 |
| ruwiktionary | 7,723 | 1 | 0.013 |
| elwiktionary | 5,685 | 0 | 0 |
| ttwiki | 2,426 | 0 | 0 |
| mgwiktionary | 20 | 0 | 0 |

Query `revert_by_wiki`:

```sql
WITH top AS (SELECT wiki FROM events GROUP BY 1 ORDER BY count(*) DESC LIMIT 15)
SELECT wiki, count(*) AS human_edits, count(*) FILTER (WHERE is_revert) AS revert_edits,
  round(100.0 * count(*) FILTER (WHERE is_revert) / count(*), 3) AS revert_edit_pct
FROM events WHERE type = 'edit' AND NOT bot AND wiki IN (SELECT wiki FROM top)
GROUP BY 1 ORDER BY 2 DESC;
```

### How each revert was linked to the edit it undid

| reverted_rev_source | revert_events | pct |
|---|---|---|
| rev_old | 104,533 | 75.559 |
| comment | 33,813 | 24.441 |

Query `revert_link_sources`:

```sql
SELECT COALESCE(reverted_rev_source, 'no link') AS reverted_rev_source, count(*) AS revert_events,
  round(100.0 * count(*) / sum(count(*)) OVER (), 3) AS pct
FROM events WHERE is_revert GROUP BY 1 ORDER BY 2 DESC;
```

### Self-reverts (user undoing their own edit)

_Excluded from the page-window revert counts and the edit-war rule below. Counted only when the reverted edit is inside the window._

| revert_events | self_reverts | self_revert_pct | enwiki_self_reverts |
|---|---|---|---|
| 138,346 | 17,991 | 13.004 | 7,398 |

Query `self_revert_stats`:

```sql
SELECT count(*) FILTER (WHERE is_revert) AS revert_events,
  count(*) FILTER (WHERE is_self_revert) AS self_reverts,
  round(100.0 * count(*) FILTER (WHERE is_self_revert) / count(*) FILTER (WHERE is_revert), 3) AS self_revert_pct,
  count(*) FILTER (WHERE is_self_revert AND wiki = 'enwiki') AS enwiki_self_reverts
FROM events;
```

### Time to revert: match rate and percentiles (seconds)

_Join (wiki, reverted_rev_id) = (wiki, rev_new); reverted_rev_id is the comment's revision or else rev_old (see stage_dedup). Unmatched = the reverted edit is older than the collected window. Pairs with negative time are excluded from the percentiles. Second row leaves out self-reverts (a user undoing their own edit is not a patrol response)._

| scope | revert_events | reverts_with_rev_id | matched_reverts | match_rate_pct | negative_ttr_pairs | median_s | p75_s | p90_s |
|---|---|---|---|---|---|---|---|---|
| all reverts | 138,346 | 138,346 | 120,635 | 87.2 | 2 | 611.6 | 11,182.9 | 78,629.6 |
| excluding self-reverts | 120,355 | 120,355 | 102,644 | 85.28 | 1 | 973.0 | 15,710.6 | 92,183.3 |

Query `ttr_summary`:

```sql
WITH rv AS (
  SELECT event_id, wiki, reverted_rev_id, event_ts AS revert_ts, is_self_revert FROM events
  WHERE is_revert AND reverted_rev_id IS NOT NULL
),
tg AS (
  SELECT wiki, rev_new, min(event_ts) AS edit_ts FROM events
  WHERE type IN ('edit', 'new') AND rev_new IS NOT NULL GROUP BY 1, 2
),
j AS (
  SELECT rv.event_id, rv.is_self_revert, epoch(rv.revert_ts) - epoch(tg.edit_ts) AS ttr_s
  FROM rv JOIN tg ON rv.wiki = tg.wiki AND rv.reverted_rev_id = tg.rev_new
),
k AS (
  SELECT 'all reverts' AS scope, event_id, ttr_s FROM j
  UNION ALL
  SELECT 'excluding self-reverts', event_id, ttr_s FROM j WHERE NOT is_self_revert
)
SELECT scope,
  CASE WHEN scope = 'all reverts' THEN (SELECT count(*) FROM events WHERE is_revert)
       ELSE (SELECT count(*) FROM events WHERE is_revert AND NOT is_self_revert) END AS revert_events,
  CASE WHEN scope = 'all reverts' THEN (SELECT count(*) FROM rv)
       ELSE (SELECT count(*) FROM rv WHERE NOT is_self_revert) END AS reverts_with_rev_id,
  count(DISTINCT event_id) AS matched_reverts,
  round(100.0 * count(DISTINCT event_id) / CASE WHEN scope = 'all reverts' THEN (SELECT count(*) FROM rv)
       ELSE (SELECT count(*) FROM rv WHERE NOT is_self_revert) END, 2) AS match_rate_pct,
  count(*) FILTER (WHERE ttr_s < 0) AS negative_ttr_pairs,
  quantile_cont(ttr_s, 0.5) FILTER (WHERE ttr_s >= 0) AS median_s,
  quantile_cont(ttr_s, 0.75) FILTER (WHERE ttr_s >= 0) AS p75_s,
  quantile_cont(ttr_s, 0.9) FILTER (WHERE ttr_s >= 0) AS p90_s
FROM k GROUP BY scope ORDER BY scope;
```

### Revert rates, anonymous vs registered (human edits)

_revert_edit_pct = share of these edits that are themselves reverts. reverted_pct = share that were undone by a later revert in our window, not counting self-reverts (a lower bound: a revert links only the most recent edit it undid, unless its comment names one)._

| user_kind | human_edits | revert_edits | revert_edit_pct | reverted_edits_lower_bound | reverted_pct |
|---|---|---|---|---|---|
| anonymous | 761,545 | 4,851 | 0.637 | 58,342 | 7.661 |
| registered | 17,253,079 | 131,892 | 0.764 | 42,746 | 0.248 |

Query `revert_anon_vs_registered`:

```sql
WITH tgt AS (SELECT DISTINCT wiki, reverted_rev_id AS rev FROM events
             WHERE is_revert AND NOT is_self_revert AND reverted_rev_id IS NOT NULL),
e AS (
  SELECT wiki, rev_new, is_revert,
    CASE WHEN is_anon_ip OR is_anon_temp THEN 'anonymous' ELSE 'registered' END AS user_kind
  FROM events WHERE type = 'edit' AND NOT bot
)
SELECT e.user_kind, count(*) AS human_edits,
  count(*) FILTER (WHERE e.is_revert) AS revert_edits,
  round(100.0 * count(*) FILTER (WHERE e.is_revert) / count(*), 3) AS revert_edit_pct,
  count(*) FILTER (WHERE tgt.rev IS NOT NULL) AS reverted_edits_lower_bound,
  round(100.0 * count(*) FILTER (WHERE tgt.rev IS NOT NULL) / count(*), 3) AS reverted_pct
FROM e LEFT JOIN tgt ON e.wiki = tgt.wiki AND e.rev_new = tgt.rev
GROUP BY 1 ORDER BY 1;
```

### enwiki 1-hour page windows: how many, how many with reverts, likely edit wars

_Edits are all enwiki type = 'edit' events (bots included, since bot reverts are a real signal). reverts excludes self-reverts. Likely edit war = >= 3 reverts and >= 2 distinct users in the window._

| page_windows | windows_with_a_revert | windows_with_3plus_reverts | likely_edit_war_windows | likely_edit_war_pages |
|---|---|---|---|---|
| 3,154,158 | 78,830 | 1,572 | 1,495 | 1,298 |

Query `page_window_stats`:

```sql
WITH w AS (
  SELECT title, date_trunc('hour', event_ts) AS window_start, count(*) AS edits,
    count(*) FILTER (WHERE is_revert AND NOT is_self_revert) AS reverts, count(DISTINCT "user") AS distinct_users
  FROM events WHERE wiki = 'enwiki' AND type = 'edit' GROUP BY 1, 2
)
SELECT count(*) AS page_windows,
  count(*) FILTER (WHERE reverts >= 1) AS windows_with_a_revert,
  count(*) FILTER (WHERE reverts >= 3) AS windows_with_3plus_reverts,
  count(*) FILTER (WHERE reverts >= 3 AND distinct_users >= 2) AS likely_edit_war_windows,
  count(DISTINCT title) FILTER (WHERE reverts >= 3 AND distinct_users >= 2) AS likely_edit_war_pages
FROM w;
```

### Top 20 enwiki page-windows by reverts

_reverts excludes self-reverts (shown separately). net_bytes_removed = -sum(byte_delta) over the window (positive means the page shrank)._

| title | window_start | edits | reverts | self_reverts | distinct_users | anon_edits | net_bytes_removed |
|---|---|---|---|---|---|---|---|
| Wikipedia:Edit filter/False positives/Reports | 2026-11-16 08:00:00 | 108 | 46 | 0 | 16 | 57 | 295 |
| PBC CSKA Moscow | 2026-11-24 15:00:00 | 35 | 35 | 0 | 1 | 35 | 18 |
| Garbage | 2026-11-18 02:00:00 | 56 | 29 | 0 | 35 | 24 | -30 |
| Wikipedia:Edit filter/False positives/Reports | 2026-11-16 06:00:00 | 89 | 28 | 0 | 26 | 52 | 50 |
| Voĺha Karač | 2026-11-13 01:00:00 | 26 | 25 | 0 | 1 | 0 | 62,938 |
| Wikipedia:Edit filter/False positives/Reports | 2026-11-16 07:00:00 | 61 | 22 | 0 | 19 | 28 | 5,667 |
| Wikipedia:Teahouse | 2026-11-20 20:00:00 | 44 | 21 | 0 | 3 | 0 | -664 |
| Colorado | 2026-11-10 23:00:00 | 21 | 20 | 0 | 11 | 3 | -27 |
| Yutaka Enatsu | 2026-11-17 16:00:00 | 20 | 20 | 0 | 5 | 10 | 0 |
| Rhode Island | 2026-11-16 02:00:00 | 23 | 19 | 0 | 13 | 7 | 0 |
| Tim Duncan | 2026-11-26 20:00:00 | 22 | 19 | 0 | 9 | 4 | 0 |
| Wikipedia:Edit filter/False positives/Reports | 2026-11-16 11:00:00 | 157 | 17 | 0 | 8 | 136 | -6,480 |
| Wikipedia talk:Administrators | 2026-11-10 10:00:00 | 36 | 17 | 0 | 6 | 1 | 1 |
| Draft:Belle Gordon | 2026-11-21 20:00:00 | 33 | 17 | 0 | 5 | 28 | 0 |
| Bonnie Tyler | 2026-11-10 19:00:00 | 22 | 17 | 0 | 5 | 11 | 0 |
| Sajidha Mohamed | 2026-11-08 14:00:00 | 18 | 17 | 0 | 8 | 7 | 0 |
| Talk:Yankees | 2026-11-19 23:00:00 | 25 | 16 | 0 | 6 | 11 | -22 |
| Colorado | 2026-11-14 02:00:00 | 17 | 16 | 0 | 8 | 3 | 27 |
| Winged Victory of Samothrace | 2026-11-09 04:00:00 | 16 | 16 | 0 | 1 | 0 | -7,822 |
| Debe Secondary School | 2026-11-24 00:00:00 | 16 | 16 | 0 | 6 | 1 | 0 |

Query `page_windows_top`:

```sql
SELECT title, date_trunc('hour', event_ts) AS window_start, count(*) AS edits,
  count(*) FILTER (WHERE is_revert AND NOT is_self_revert) AS reverts,
  count(*) FILTER (WHERE is_self_revert) AS self_reverts, count(DISTINCT "user") AS distinct_users,
  count(*) FILTER (WHERE is_anon) AS anon_edits, CAST(-sum(byte_delta) AS BIGINT) AS net_bytes_removed
FROM events WHERE wiki = 'enwiki' AND type = 'edit'
GROUP BY 1, 2 ORDER BY reverts DESC, edits DESC, window_start LIMIT 20;
```

### Daily volume (UTC days; first and last day are partial)

| day | events | enwiki_events | enwiki_edits |
|---|---|---|---|
| 2026-11-08 | 2,986,664 | 342,036 | 167,651 |
| 2026-11-09 | 3,402,611 | 353,082 | 163,802 |
| 2026-11-10 | 3,066,806 | 390,099 | 180,582 |
| 2026-11-11 | 2,930,576 | 321,995 | 160,033 |
| 2026-11-12 | 3,231,641 | 456,061 | 231,745 |
| 2026-11-13 | 2,975,060 | 535,982 | 190,850 |
| 2026-11-14 | 2,728,205 | 308,607 | 148,585 |
| 2026-11-15 | 2,988,084 | 384,090 | 180,825 |
| 2026-11-16 | 3,302,518 | 361,224 | 167,733 |
| 2026-11-17 | 2,970,649 | 393,145 | 212,783 |
| 2026-11-18 | 3,264,687 | 334,602 | 175,159 |
| 2026-11-19 | 3,002,884 | 354,762 | 160,737 |
| 2026-11-20 | 2,968,860 | 287,971 | 148,012 |
| 2026-11-21 | 2,921,974 | 303,199 | 157,162 |
| 2026-11-22 | 3,298,190 | 344,530 | 175,008 |
| 2026-11-23 | 3,355,755 | 443,852 | 244,440 |
| 2026-11-24 | 3,009,860 | 361,824 | 193,834 |
| 2026-11-25 | 3,102,632 | 445,117 | 254,579 |
| 2026-11-26 | 2,949,880 | 486,986 | 270,046 |
| 2026-11-27 | 2,931,396 | 325,174 | 190,496 |
| 2026-11-28 | 2,997,432 | 360,242 | 191,968 |
| 2026-11-29 | 61 | 0 | 0 |

Query `daily_volume`:

```sql
SELECT strftime(CAST(event_ts AS DATE), '%Y-%m-%d') AS day, count(*) AS events,
  count(*) FILTER (WHERE wiki = 'enwiki') AS enwiki_events,
  count(*) FILTER (WHERE wiki = 'enwiki' AND type = 'edit') AS enwiki_edits
FROM events GROUP BY 1 ORDER BY 1;
```

### Time to revert values (used for the chart; not shown as a table)

_(102,643 rows; chart data only, see chart)_

Query `ttr_values`:

```sql
WITH rv AS (SELECT wiki, reverted_rev_id, event_ts AS revert_ts FROM events
            WHERE is_revert AND NOT is_self_revert AND reverted_rev_id IS NOT NULL),
tg AS (SELECT wiki, rev_new, min(event_ts) AS edit_ts FROM events WHERE type IN ('edit', 'new') AND rev_new IS NOT NULL GROUP BY 1, 2)
SELECT epoch(rv.revert_ts) - epoch(tg.edit_ts) AS ttr_s
FROM rv JOIN tg ON rv.wiki = tg.wiki AND rv.reverted_rev_id = tg.rev_new
WHERE epoch(rv.revert_ts) - epoch(tg.edit_ts) >= 0;
```
