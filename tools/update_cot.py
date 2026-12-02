#!/usr/bin/env python3
"""Refresh data/cot.json from the CFTC Public Reporting Environment (free, no key needed).

Uses the Legacy "Futures Only" Commitments of Traders dataset. It runs every week from
.github/workflows/cot.yml, and you can run it by hand: python3 tools/update_cot.py
"""
import json, pathlib, sys, time, urllib.parse, urllib.request

URL = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
WEEKS = 53  # 53 reports = one year of weekly changes
# (CFTC contract code, name on the site, text that must appear in the CFTC market name, TradingView symbol, note)
MARKETS = [
    ("099741", "Euro (EUR)", "EURO FX", "FX:EURUSD", ""),
    ("096742", "British pound (GBP)", "BRITISH POUND", "FX:GBPUSD", ""),
    ("097741", "Japanese yen (JPY)", "JAPANESE YEN", "FX:USDJPY", "Yen futures are priced in dollars per yen, so they move opposite to USD/JPY."),
    ("092741", "Swiss franc (CHF)", "SWISS FRANC", "FX:USDCHF", "Franc futures move opposite to USD/CHF."),
    ("090741", "Canadian dollar (CAD)", "CANADIAN DOLLAR", "FX:USDCAD", "Canadian dollar futures move opposite to USD/CAD."),
    ("232741", "Australian dollar (AUD)", "AUSTRALIAN DOLLAR", "FX:AUDUSD", ""),
    ("088691", "Gold", "GOLD", "OANDA:XAUUSD", ""),
    ("084691", "Silver", "SILVER", "OANDA:XAGUSD", ""),
    ("067651", "WTI crude oil", "CRUDE OIL", "TVC:USOIL", ""),
    ("133741", "Bitcoin (CME)", "BITCOIN", "BITSTAMP:BTCUSD", ""),
]
FIELDS = ("report_date_as_yyyy_mm_dd", "noncomm_positions_long_all", "noncomm_positions_short_all", "open_interest_all")

def get(params):
    url = URL + "?" + urllib.parse.urlencode(params)
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "forex-predictions-cot/1.0"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except Exception as e:  # network hiccup: wait and retry
            last = e
            time.sleep(4 * (attempt + 1))
    raise RuntimeError(f"CFTC request failed: {last}")

out, problems = [], []
for code, name, expect, tv, note in MARKETS:
    rows = get({"cftc_contract_market_code": code, "$order": "report_date_as_yyyy_mm_dd DESC", "$limit": WEEKS})
    if not rows:
        problems.append(f"{name}: no rows for code {code}")
        continue
    missing = [f for f in FIELDS if f not in rows[0]]
    if missing:
        problems.append(f"{name}: fields not found {missing}; available: {sorted(rows[0])[:12]}")
        continue
    if expect not in rows[0].get("market_and_exchange_names", "").upper():
        problems.append(f"{name}: code {code} is '{rows[0].get('market_and_exchange_names')}', expected '{expect}'")
        continue
    hist = [[r["report_date_as_yyyy_mm_dd"][:10], int(float(r["noncomm_positions_long_all"])),
             int(float(r["noncomm_positions_short_all"])), int(float(r["open_interest_all"]))] for r in rows]
    hist.sort()
    m = {"code": code, "name": name, "tv": tv, "history": hist}
    if note: m["note"] = note
    out.append(m)

for p in problems:
    print("WARNING:", p, file=sys.stderr)
if not out:
    sys.exit("No markets could be loaded. Nothing was written.")

data = {"updated": max(m["history"][-1][0] for m in out),
        "source": "CFTC Commitments of Traders, Legacy report, futures only. Columns: date, non-commercial long, non-commercial short, open interest.",
        "markets": out}
path = pathlib.Path(__file__).resolve().parent.parent / "data" / "cot.json"
new = json.dumps(data, separators=(",", ":")) + "\n"
if not path.exists() or path.read_text() != new:
    path.write_text(new)
    print(f"Updated {path.name}: {len(out)} markets, latest report {data['updated']}")
else:
    print("No change.")
