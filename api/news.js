// Vercel serverless function: GET /api/news
// Reads the Finnhub key from the FINNHUB_KEY environment variable (set it in Vercel, never in the code).
// The CDN caches each response for 10 minutes, so visitors never use up the Finnhub quota.

const CATEGORIES = { general: "general", forex: "forex", crypto: "crypto", deals: "merger" };
const PER_CATEGORY = 16;

const https = (u) => (typeof u === "string" && /^https:\/\//i.test(u) && u.length < 600 ? u : "");
const text = (s, n) => String(s == null ? "" : s).replace(/\s+/g, " ").trim().slice(0, n);

async function load(category, key) {
  const r = await fetch("https://finnhub.io/api/v1/news?category=" + encodeURIComponent(category), {
    headers: { "X-Finnhub-Token": key },
    signal: AbortSignal.timeout(8000),
  });
  if (!r.ok) throw new Error("Finnhub " + r.status);
  const rows = await r.json();
  if (!Array.isArray(rows)) throw new Error("Unexpected response");
  return rows;
}

module.exports = async (req, res) => {
  const key = process.env.FINNHUB_KEY;
  if (!key) {
    res.status(503).json({ error: "News is not configured." });
    return;
  }
  const names = Object.keys(CATEGORIES);
  const settled = await Promise.allSettled(names.map((n) => load(CATEGORIES[n], key)));
  const seen = new Set();
  const items = [];
  settled.forEach((result, i) => {
    if (result.status !== "fulfilled") return;
    let kept = 0;
    for (const a of result.value) {
      if (kept >= PER_CATEGORY) break;
      const headline = text(a.headline, 200);
      const url = https(a.url);
      const when = Number(a.datetime);
      if (!headline || !url || !when) continue;
      const id = headline.toLowerCase();
      if (seen.has(id)) continue;
      seen.add(id);
      kept++;
      items.push({
        c: names[i],
        t: headline,
        s: text(a.summary, 220),
        src: text(a.source, 40),
        u: url,
        i: https(a.image),
        d: when,
      });
    }
  });
  if (!items.length) {
    res.status(502).json({ error: "No news could be loaded." });
    return;
  }
  items.sort((a, b) => b.d - a.d);
  res.setHeader("Cache-Control", "public, s-maxage=600, stale-while-revalidate=3600");
  res.status(200).json({ updated: new Date().toISOString(), items });
};
