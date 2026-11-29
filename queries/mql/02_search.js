// name: search
// title: Atlas Search over flagged pages: edit comments and titles (index atlas/search_index.json, "flagged_search")
// note: mongosh "<ATLAS_URI>" queries/mql/02_search.js
//       (a) windows whose edit comments talk about vandalism / BLP / sourcing problems, ranked by search score x attack score
//       (b) title autocomplete for the dashboard's search box
//       (c) facet-free count of windows per wiki that mention "vandalism"
db = db.getSiblingDB("wikiwatch");

print("== (a) comments mentioning vandalism, BLP or unsourced content ==");
printjson(db.flagged_pages.aggregate([
  { $search: { index: "flagged_search", compound: {
      should: [
        { text: { path: "edits.comment", query: "vandalism", score: { boost: { value: 3 } } } },
        { text: { path: "edits.comment", query: ["BLP", "unsourced", "disruptive", "spam"] } } ],
      minimumShouldMatch: 1 } } },
  { $project: { _id: 0, wiki: 1, title: 1, window_start: 1, attack_score: 1, reasons: 1,
                search_score: { $meta: "searchScore" } } },
  { $addFields: { rank_score: { $multiply: ["$search_score", { $add: [1, "$attack_score"] }] } } },
  { $sort: { rank_score: -1 } },
  { $limit: 15 }
]).toArray());

print("== (b) title autocomplete: 'trump' ==");
printjson(db.flagged_pages.aggregate([
  { $search: { index: "flagged_search", autocomplete: { path: "title", query: "trump" } } },
  { $group: { _id: { wiki: "$wiki", title: "$title" }, windows: { $sum: 1 }, best: { $max: "$attack_score" } } },
  { $sort: { best: -1 } }, { $limit: 10 }
]).toArray());

print("== (c) windows mentioning 'vandalism' per wiki ==");
printjson(db.flagged_pages.aggregate([
  { $search: { index: "flagged_search", text: { path: "edits.comment", query: "vandalism" } } },
  { $group: { _id: "$wiki", windows: { $sum: 1 } } },
  { $sort: { windows: -1 } }, { $limit: 10 }
]).toArray());
