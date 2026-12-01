#!/usr/bin/env python3
"""Add or update trades shown on the home page.

Trade of the day (replaces the current one):
  python3 tools/add_trade.py add --daily --symbol "WTI crude oil" --tv TVC:USOIL --side buy \
      --entry "83.20 to 83.60" --target "86.50" --invalidation "Swing low that caused the CISD" \
      --timeframe "Daily chart idea" --post <post-id>

Featured intraday trade (added to the top of the list):
  python3 tools/add_trade.py add --symbol EUR/USD --tv FX:EURUSD --side sell \
      --entry "1.0550" --target "1.0500" --invalidation "Above 1.0580"

Record the result when it is over (shows "Target hit" or "Stopped out"):
  python3 tools/add_trade.py status <trade-id> hit      (or: stopped, open)
"""
import argparse, datetime, json, pathlib, re, sys

root = pathlib.Path(__file__).resolve().parent.parent
f = root / "data" / "trades.json"
data = json.loads(f.read_text())
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]

ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
a = sub.add_parser("add")
a.add_argument("--daily", action="store_true", help="Make this the Trade of the day")
a.add_argument("--symbol", required=True)
a.add_argument("--tv", help="TradingView symbol for the Open chart button, e.g. FX:EURUSD")
a.add_argument("--side", required=True, choices=["buy", "sell"])
a.add_argument("--entry", required=True)
a.add_argument("--target", required=True)
a.add_argument("--invalidation", required=True)
a.add_argument("--timeframe", default="Intraday")
a.add_argument("--date", default=datetime.date.today().isoformat())
a.add_argument("--post", help="id of the post with the full analysis")
s = sub.add_parser("status")
s.add_argument("id")
s.add_argument("status", choices=["open", "hit", "stopped"])
x = ap.parse_args()

if x.cmd == "add":
    t = {"symbol": x.symbol, "tv": x.tv, "side": x.side, "timeframe": x.timeframe, "date": x.date,
         "entry": x.entry, "target": x.target, "invalidation": x.invalidation}
    if x.post: t["post"] = x.post
    if x.daily:
        data["daily"] = t
        print("Trade of the day set:", x.symbol)
    else:
        t["id"] = f"{x.date}-{slug(x.symbol)}-{x.side}"
        t["status"] = "open"
        if any(o["id"] == t["id"] for o in data["featured"]):
            sys.exit(f"{t['id']} already exists.")
        data["featured"].insert(0, t)
        print("Featured trade added:", t["id"])
else:
    for o in data["featured"]:
        if o["id"] == x.id:
            o["status"] = x.status
            print(x.id, "->", x.status)
            break
    else:
        sys.exit("No featured trade with that id: " + ", ".join(o["id"] for o in data["featured"]))
f.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
