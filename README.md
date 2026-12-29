# Forex Predictions

Static site (plain HTML, no build step). Vercel deploys it on every push to `main`.

## Add a daily prediction

1. Save the chart screenshot (PNG or JPG).
2. Write the explanation as plain text. Separate paragraphs with a blank line.
3. Run:

```
python3 tools/add_post.py --image eurusd.png --title "EUR/USD: buyers defend 1.0500" \
  --excerpt "One-line summary for the home page." --body-file eurusd.txt \
  --pair FX:EURUSD --alt "EUR/USD hourly chart with the order block marked"
```

The tool shrinks the image to WebP (about 100 KB), saves it in `images/`, and adds the post
to the top of `data/posts.json`. Commit and push, and the post is live in about a minute.

Options: `--category Crypto`, `--date 2026-12-02`, `--affiliate` (adds the disclosure box),
`--pdf guides/<file>.pdf` (adds a "Read the strategy PDF" button).

## Trades on the home page

- Trade of the day: `python3 tools/add_trade.py add --daily --symbol ... --tv ... --side buy --entry ... --target ... --invalidation ...`
- Featured intraday trade: same command without `--daily`. Buy shows a green icon, sell a red one.
- Record the result: `python3 tools/add_trade.py status <trade-id> hit` (or `stopped`). Record losses too.
- Close a trade into the Results page (before/after charts, R, stats): `python3 tools/close_trade.py --symbol "WTI crude oil" --tv TVC:USOIL --side buy --opened 2026-12-01 --closed 2026-12-03 --entry 82.45 --stop 79.05 --target 86.6 --exit 86.6 --result win --before images/x.webp --after /path/after.png --post <post-id> --summary "..."`. Add `--approx` if levels were read from a chart and `--replace` to correct an existing entry. Record losses and breakevens the same way.
- The Featured trades section stays hidden until the first trade is added.

## News feed (Finnhub)

The News page slider and story cards come from `api/news.js`, a Vercel function. The Finnhub key is never in the
code. In Vercel: Project, Settings, Environment Variables, add `FINNHUB_KEY` with your key (all environments), then
redeploy. Responses are cached for 10 minutes. If the key is missing or Finnhub is down, the page falls back to the
TradingView news timeline automatically.

## News page tools

- **Calendar and Heatmaps:** TradingView widgets, loaded only when the tab is opened.
- **Positioning (COT):** `data/cot.json` is refreshed automatically every Friday evening by
  `.github/workflows/cot.yml` (it runs `tools/update_cot.py`). Run it once by hand after the first deploy:
  GitHub, Actions tab, "Update COT data", Run workflow. The Positioning tab stays hidden until the file exists.
  If the job ever fails, open the run and read the WARNING lines; they name the market or field that changed.
- **Fed:** meeting dates and links live in `data/fed.json`. After each FOMC meeting, update `latest` with the new
  statement, press conference and minutes links. On meeting day, put the YouTube video id of the official Fed
  stream in `streamId` to show a click-to-play video (it does not load until pressed).
- **Week ahead note:** put `{"date": "2026-12-07", "title": "...", "body": ["paragraph", "paragraph"]}` in
  `data/outlook.json` to show your own weekly note at the top of the News page. An empty `{}` hides it.

## Add a strategy PDF

1. Put the file in `guides/`.
2. Add an entry to `data/guides.json` (title, description, file, pages, level, updated).
3. Add its URL to `sitemap.xml`.

## Files

- `index.html` – the whole site
- `data/posts.json`, `data/guides.json` – content
- `images/`, `guides/` – uploads
- `ads.txt`, `robots.txt`, `sitemap.xml`, `vercel.json` – AdSense and SEO setup

## Real page for every post (important)

Every post has its own page at `/post/<id>`, built from `data/posts.json` by:

    python3 tools/build_pages.py

Run it after **any** change to `data/posts.json` (adding a post, recording a result, editing text). It rewrites `post/*.html` and `sitemap.xml`, and needs `pip install playwright` with Chromium installed. Commit the `post/` folder and `sitemap.xml` together with your change. Old `#post-<id>` links still work.

## Stock market news (Marketaux)

The News page has a scrolling stock headline ticker and a Stocks tab with image highlights and sentiment. They are served by `api/stocks.js`, which reads the key from the `MARKETAUX_KEY` environment variable. Add it in Vercel: Project, Settings, Environment Variables, name `MARKETAUX_KEY`, your Marketaux API token (all environments), then redeploy. The key must never be written into the repo. Responses are cached for 60 minutes so the free quota is not used up. Without the key the ticker hides itself and the Stocks tab says news is unavailable.

## Crypto data from CoinMarketCap

On the Charts page, when the chart shows a crypto pair (for example BITSTAMP:BTCUSD or BINANCE:ETHUSDT), a panel above the chart shows the coin's rank, price, 1 hour / 24 hour / 7 day / 30 day change, market cap, volume, supply, plus the whole-market cap, Bitcoin share and the fear and greed reading. It is served by `api/crypto.js`, which reads the key from the `CMC_API_KEY` environment variable. Get a free key at https://pro.coinmarketcap.com, add it in Vercel (Settings, Environment Variables, name `CMC_API_KEY`), then redeploy. Never write the key into the repo. Answers are cached for 10 minutes to save the monthly credits. Without the key the panel simply stays hidden.
