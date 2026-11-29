// name: ask_it_twice_mql
// title: Edits per wiki per UTC hour (MQL over edits_day, loaded straight from raw files by atlas/load_edits_day.py)
// note: Same metric as 07_ask_it_twice_spark.sql and 07_ask_it_twice_duckdb.sql: type = 'edit', deduped on meta.id
//       (it is the _id), canary excluded by the loader. queries/ask_it_twice.py runs this same pipeline and compares.
db = db.getSiblingDB("wikiwatch");
printjson(db.edits_day.aggregate([
  { $match: { type: "edit" } },
  { $group: { _id: { wiki: "$wiki", hour: { $dateTrunc: { date: "$ts", unit: "hour" } } }, edits: { $sum: 1 } } },
  { $sort: { "_id.wiki": 1, "_id.hour": 1 } },
  { $project: { _id: 0, wiki: "$_id.wiki", hour: { $dateToString: { date: "$_id.hour", format: "%Y-%m-%d %H:00" } }, edits: 1 } }
]).toArray());
