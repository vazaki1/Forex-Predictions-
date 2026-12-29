// Vercel serverless function: GET /api/crypto?symbol=BTC
// Reads the CoinMarketCap key from the CMC_API_KEY environment variable (set it in Vercel, never in the code).
// The CDN caches each answer for 10 minutes, so visitors do not use up the monthly CoinMarketCap credits.

const num = (v) => (typeof v === "number" && isFinite(v) ? v : null);

async function get(path, key) {
  const r = await fetch("https://pro-api.coinmarketcap.com" + path, {
    headers: { "X-CMC_PRO_API_KEY": key, Accept: "application/json" },
    signal: AbortSignal.timeout(8000),
  });
  if (!r.ok) throw new Error("CMC " + r.status);
  const b = await r.json();
  return b && b.data;
}

module.exports = async (req, res) => {
  const key = process.env.CMC_API_KEY;
  if (!key) {
    res.status(503).json({ error: "Crypto data is not configured." });
    return;
  }
  const symbol = String((req.query && req.query.symbol) || "").toUpperCase();
  if (!/^[A-Z0-9]{2,10}$/.test(symbol)) {
    res.status(400).json({ error: "Bad symbol." });
    return;
  }
  const [q, g, f] = await Promise.allSettled([
    get("/v2/cryptocurrency/quotes/latest?convert=USD&symbol=" + symbol, key),
    get("/v1/global-metrics/quotes/latest?convert=USD", key),
    get("/v3/fear-and-greed/latest", key),
  ]);
  let coin = null;
  if (q.status === "fulfilled" && q.value) {
    let rows = q.value[symbol];
    if (rows && !Array.isArray(rows)) rows = [rows];
    // a ticker can belong to several coins: keep the best ranked one
    rows = (rows || []).filter((x) => x && x.quote && x.quote.USD && x.cmc_rank).sort((a, b) => a.cmc_rank - b.cmc_rank);
    const c = rows[0];
    if (c) {
      const u = c.quote.USD;
      coin = {
        name: String(c.name || "").slice(0, 60),
        symbol,
        slug: String(c.slug || "").replace(/[^a-z0-9-]/g, "").slice(0, 80),
        rank: num(c.cmc_rank),
        price: num(u.price),
        c1h: num(u.percent_change_1h),
        c24: num(u.percent_change_24h),
        c7: num(u.percent_change_7d),
        c30: num(u.percent_change_30d),
        cap: num(u.market_cap),
        vol: num(u.volume_24h),
        dom: num(u.market_cap_dominance),
        sup: num(c.circulating_supply),
        max: num(c.max_supply),
      };
    }
  }
  if (!coin) {
    res.status(404).json({ error: "Coin not found." });
    return;
  }
  let market = null;
  if (g.status === "fulfilled" && g.value && g.value.quote && g.value.quote.USD) {
    const u = g.value.quote.USD;
    market = {
      cap: num(u.total_market_cap),
      vol: num(u.total_volume_24h),
      capChange: num(u.total_market_cap_yesterday_percentage_change),
      btcDom: num(g.value.btc_dominance),
      ethDom: num(g.value.eth_dominance),
    };
  }
  let fear = null;
  if (f.status === "fulfilled" && f.value && num(Number(f.value.value)) != null) {
    fear = { value: Math.round(Number(f.value.value)), label: String(f.value.value_classification || "").slice(0, 30) };
  }
  res.setHeader("Cache-Control", "public, s-maxage=600, stale-while-revalidate=1800");
  res.status(200).json({ coin, market, fear });
};
