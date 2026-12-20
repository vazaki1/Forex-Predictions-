// Vercel serverless function: GET /api/stocks
// Reads the Marketaux key from the MARKETAUX_KEY environment variable (set it in Vercel, never in the code).
// The CDN caches each response for 30 minutes, so visitors do not use up the free Marketaux quota.

const https = (u) => (typeof u === "string" && /^https:\/\//i.test(u) && u.length < 600 ? u : "");
const text = (s, n) => String(s == null ? "" : s).replace(/\s+/g, " ").trim().slice(0, n);

module.exports = async (req, res) => {
  const key = process.env.MARKETAUX_KEY;
  if (!key) {
    res.status(503).json({ error: "Stock news is not configured." });
    return;
  }
  const q = new URLSearchParams({
    api_token: key,
    language: "en",
    filter_entities: "true",
    group_similar: "true",
    sort: "published_at",
    limit: "12",
  });
  let rows;
  try {
    let r = await fetch("https://api.marketaux.com/v1/news/all?" + q, { signal: AbortSignal.timeout(8000) });
    if (!r.ok && r.status !== 429 && r.status !== 401 && r.status !== 403) {
      // some free plans cap the page size: retry with the smallest one
      q.set("limit", "3");
      r = await fetch("https://api.marketaux.com/v1/news/all?" + q, { signal: AbortSignal.timeout(8000) });
    }
    if (!r.ok) throw new Error("Marketaux " + r.status);
    const body = await r.json();
    rows = body && body.data;
    if (!Array.isArray(rows)) throw new Error("Unexpected response");
  } catch (e) {
    res.status(502).json({ error: "Stock news could not be loaded." });
    return;
  }
  const seen = new Set();
  const items = [];
  for (const a of rows) {
    const t = text(a.title, 200);
    const u = https(a.url);
    const d = Date.parse(a.published_at);
    if (!t || !u || !d) continue;
    const id = t.toLowerCase();
    if (seen.has(id)) continue;
    seen.add(id);
    const ents = Array.isArray(a.entities) ? a.entities : [];
    const scores = ents.map((e) => Number(e.sentiment_score)).filter((n) => isFinite(n));
    items.push({
      t,
      s: text(a.description || a.snippet, 220),
      src: text(a.source, 40),
      u,
      i: https(a.image_url),
      d: Math.round(d / 1000),
      m: scores.length ? Math.round((scores.reduce((x, y) => x + y, 0) / scores.length) * 100) / 100 : null,
      y: ents.map((e) => text(e.symbol, 12)).filter(Boolean).filter((v, i, arr) => arr.indexOf(v) === i).slice(0, 3),
    });
  }
  if (!items.length) {
    res.status(502).json({ error: "No stock news could be loaded." });
    return;
  }
  res.setHeader("Cache-Control", "public, s-maxage=1800, stale-while-revalidate=3600");
  res.status(200).json({ updated: new Date().toISOString(), items });
};
