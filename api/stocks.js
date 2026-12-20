// Vercel serverless function: GET /api/stocks
// Reads the Marketaux key from MARKETAUX_KEY and the Finnhub key from FINNHUB_KEY (set them in Vercel, never in the code).
// Either key alone is enough; with both, the stories are combined.
// The CDN caches each response for 60 minutes, so visitors do not use up the free Marketaux quota.

const https = (u) => (typeof u === "string" && /^https:\/\//i.test(u) && u.length < 600 ? u : "");
const text = (s, n) => String(s == null ? "" : s).replace(/\s+/g, " ").trim().slice(0, n);

async function marketaux(key) {
  const base = { api_token: key, language: "en", sort: "published_at", limit: "12" };
  // Three different views of the market, so the site has more than a handful of stories.
  const views = [{}, { industries: "Technology" }, { industries: "Financial Services" }];
  async function load(extra) {
    const q = new URLSearchParams({ ...base, ...extra });
    let r = await fetch("https://api.marketaux.com/v1/news/all?" + q, { signal: AbortSignal.timeout(8000) });
    if (!r.ok && r.status !== 429 && r.status !== 401 && r.status !== 403) {
      q.set("limit", "3"); // some free plans cap the page size
      r = await fetch("https://api.marketaux.com/v1/news/all?" + q, { signal: AbortSignal.timeout(8000) });
    }
    if (!r.ok) throw new Error("Marketaux " + r.status);
    const body = await r.json();
    if (!body || !Array.isArray(body.data)) throw new Error("Unexpected response");
    return body.data;
  }
  const settled = await Promise.allSettled(views.map(load));
  const out = [];
  settled.forEach((x) => {
    if (x.status !== "fulfilled") return;
    for (const a of x.value) {
      const ents = Array.isArray(a.entities) ? a.entities : [];
      const scores = ents.map((e) => Number(e.sentiment_score)).filter((n) => isFinite(n));
      out.push({
        t: text(a.title, 200),
        s: text(a.description || a.snippet, 220),
        src: text(a.source, 40),
        u: https(a.url),
        i: https(a.image_url),
        d: Math.round(Date.parse(a.published_at) / 1000),
        m: scores.length ? Math.round((scores.reduce((p, c) => p + c, 0) / scores.length) * 100) / 100 : null,
        y: ents.map((e) => text(e.symbol, 12)).filter(Boolean).filter((v, i, arr) => arr.indexOf(v) === i).slice(0, 3),
      });
    }
  });
  return out;
}

async function finnhub(key) {
  const cats = ["general", "merger"];
  const settled = await Promise.allSettled(
    cats.map(async (c) => {
      const r = await fetch("https://finnhub.io/api/v1/news?category=" + c, {
        headers: { "X-Finnhub-Token": key },
        signal: AbortSignal.timeout(8000),
      });
      if (!r.ok) throw new Error("Finnhub " + r.status);
      const rows = await r.json();
      if (!Array.isArray(rows)) throw new Error("Unexpected response");
      return rows.slice(0, 14);
    })
  );
  const out = [];
  settled.forEach((x) => {
    if (x.status !== "fulfilled") return;
    for (const a of x.value) {
      out.push({
        t: text(a.headline, 200),
        s: text(a.summary, 220),
        src: text(a.source, 40),
        u: https(a.url),
        i: https(a.image),
        d: Number(a.datetime),
        m: null,
        y: String(a.related || "").split(",").map((v) => text(v, 12)).filter(Boolean).slice(0, 3),
      });
    }
  });
  return out;
}

module.exports = async (req, res) => {
  const mKey = process.env.MARKETAUX_KEY;
  const fKey = process.env.FINNHUB_KEY;
  if (!mKey && !fKey) {
    res.status(503).json({ error: "Stock news is not configured." });
    return;
  }
  const sources = await Promise.allSettled([mKey ? marketaux(mKey) : Promise.resolve([]), fKey ? finnhub(fKey) : Promise.resolve([])]);
  const rows = [];
  const counts = [];
  sources.forEach((x) => {
    const v = x.status === "fulfilled" ? x.value : [];
    counts.push(v.length);
    rows.push(...v);
  });
  if (!rows.length) {
    res.status(502).json({ error: "Stock news could not be loaded." });
    return;
  }
  const seen = new Set();
  const items = [];
  for (const a of rows) {
    if (!a.t || !a.u || !a.d) continue;
    const id = a.t.toLowerCase();
    if (seen.has(id)) continue;
    seen.add(id);
    items.push(a);
  }
  if (!items.length) {
    res.status(502).json({ error: "No stock news could be loaded." });
    return;
  }
  items.sort((a, b) => b.d - a.d);
  items.length = Math.min(items.length, 30);
  res.setHeader("Cache-Control", "public, s-maxage=3600, stale-while-revalidate=3600");
  res.status(200).json({ updated: new Date().toISOString(), raw: counts, items });
};
