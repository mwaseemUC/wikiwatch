// name: board
// title: Pages under attack: the latest 6 hours of flagged page-windows, best score per page (what the dashboard shows)
// note: mongosh "<ATLAS_URI>" queries/mql/01_board.js   (database wikiwatch, collection flagged_pages)
//       One row per page: its highest-scoring window in the period, how many flagged windows it had, latest reasons.
db = db.getSiblingDB("wikiwatch");
const newest = db.flagged_pages.find({}, { window_start: 1 }).sort({ window_start: -1 }).limit(1).next().window_start;
const since = new Date(newest.getTime() - 6 * 3600 * 1000);

const rows = db.flagged_pages.aggregate([
  { $match: { window_start: { $gte: since } } },
  { $sort: { attack_score: -1 } },
  { $group: {
      _id: { wiki: "$wiki", title: "$title" },
      best_score: { $first: "$attack_score" },
      best_window: { $first: "$window_start" },
      reasons: { $first: "$reasons" },
      page_url: { $first: "$page_url" },
      flagged_windows: { $sum: 1 },
      reverts: { $sum: "$signals.reverts" },
      anon_edits: { $sum: "$signals.anon_edits" },
      latest_edit: { $max: { $max: "$edits.ts" } } } },
  { $sort: { best_score: -1 } },
  { $limit: 25 },
  { $project: { _id: 0, wiki: "$_id.wiki", title: "$_id.title", best_score: 1, best_window: 1,
                flagged_windows: 1, reverts: 1, anon_edits: 1, latest_edit: 1, reasons: 1, page_url: 1 } }
]).toArray();
printjson({ newest_window: newest, since, rows });
