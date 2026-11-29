// Vercel serverless function: GET /api/board?hours=6&wiki=enwiki&q=vandalism
// Reads MongoDB Atlas wikiwatch.flagged_pages with a READ-ONLY user (env ATLAS_READ_URI, set in Vercel project settings).
// Same logic as queries/mql/01_board.js; with q it uses the Atlas Search index "flagged_search" (queries/mql/02_search.js).
const { MongoClient } = require("mongodb");

let clientPromise = null;
function client() {
  if (!clientPromise) {
    clientPromise = new MongoClient(process.env.ATLAS_READ_URI, { appName: "wikiwatch-dashboard", maxPoolSize: 5 }).connect();
  }
  return clientPromise;
}

module.exports = async (req, res) => {
  try {
    const hours = Math.min(Math.max(parseInt(req.query.hours || "6", 10) || 6, 1), 168);
    const wiki = (req.query.wiki || "").replace(/[^a-z_]/g, "");
    const q = (req.query.q || "").slice(0, 100);
    const db = (await client()).db("wikiwatch");
    const coll = db.collection("flagged_pages");

    const newestDoc = await coll.find({}, { projection: { window_start: 1 } }).sort({ window_start: -1 }).limit(1).next();
    if (!newestDoc) return res.status(200).json({ rows: [], meta: null });
    const since = new Date(newestDoc.window_start.getTime() - hours * 3600 * 1000);

    const match = { window_start: { $gte: since } };
    if (wiki) match.wiki = wiki;
    const pipeline = [];
    if (q) {
      pipeline.push({ $search: { index: "flagged_search", compound: {
        should: [{ text: { path: "edits.comment", query: q } }, { text: { path: "title", query: q } }],
        minimumShouldMatch: 1 } } });
    }
    pipeline.push(
      { $match: match },
      { $sort: { attack_score: -1 } },
      { $group: {
          _id: { wiki: "$wiki", title: "$title" },
          best: { $first: "$$ROOT" },
          flagged_windows: { $sum: 1 },
          reverts: { $sum: "$signals.reverts" },
          anon_edits: { $sum: "$signals.anon_edits" } } },
      { $sort: { "best.attack_score": -1 } },
      { $limit: 50 },
      { $project: {
          _id: 0, wiki: "$_id.wiki", title: "$_id.title", flagged_windows: 1, reverts: 1, anon_edits: 1,
          attack_score: "$best.attack_score", window_start: "$best.window_start", reasons: "$best.reasons",
          signals: "$best.signals", page_url: "$best.page_url", server_name: "$best.server_name",
          is_edit_war: "$best.is_edit_war",
          edits: { $slice: ["$best.edits", 12] } } }
    );
    const rows = await coll.aggregate(pipeline).toArray();
    const meta = await db.collection("meta").findOne({ _id: "last_load" });
    const wikis = await coll.distinct("wiki", { window_start: { $gte: since } });
    res.setHeader("Cache-Control", "s-maxage=120, stale-while-revalidate=600");
    res.status(200).json({ rows, meta, newest_window: newestDoc.window_start, since, wikis: wikis.sort() });
  } catch (e) {
    res.status(500).json({ error: String(e.message || e).slice(0, 300) });
  }
};
