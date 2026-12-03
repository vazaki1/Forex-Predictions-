#!/usr/bin/env python3
"""Record a closed trade in the permanent history shown on the Results page.

  python3 tools/close_trade.py --symbol "WTI crude oil" --tv TVC:USOIL --side buy --kind daily \
      --opened 2026-12-01 --closed 2026-12-03 --entry 82.45 --stop 79.05 --target 86.60 --exit 86.60 \
      --result win --before before.png --after after.png --post <post-id> --summary "What happened."

The result is win, loss or breakeven. R (the gain or loss measured in units of the risk taken) is worked out
from entry, stop and exit. Add --approx when the levels were read from a chart and are not exact.
Record losses and breakevens the same way. Add --replace to correct an existing entry.
"""
import argparse, datetime, json, pathlib, re, sys
from PIL import Image

root = pathlib.Path(__file__).resolve().parent.parent
f = root / "data" / "trades.json"
data = json.loads(f.read_text())
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]

ap = argparse.ArgumentParser()
ap.add_argument("--symbol", required=True)
ap.add_argument("--tv")
ap.add_argument("--side", required=True, choices=["buy", "sell"])
ap.add_argument("--kind", default="intraday", choices=["daily", "intraday"])
ap.add_argument("--timeframe", default="")
ap.add_argument("--opened", required=True)
ap.add_argument("--closed", default=datetime.date.today().isoformat())
ap.add_argument("--entry", type=float, required=True)
ap.add_argument("--stop", type=float, required=True)
ap.add_argument("--target", type=float)
ap.add_argument("--exit", type=float, required=True)
ap.add_argument("--result", required=True, choices=["win", "loss", "breakeven"])
ap.add_argument("--r", type=float, help="Override the calculated R")
ap.add_argument("--approx", action="store_true", help="Levels are approximate, read from a chart")
ap.add_argument("--before")
ap.add_argument("--after")
ap.add_argument("--post")
ap.add_argument("--summary", default="")
ap.add_argument("--replace", action="store_true")
a = ap.parse_args()

risk = (a.entry - a.stop) if a.side == "buy" else (a.stop - a.entry)
if risk <= 0:
    sys.exit("The stop must be below the entry for a buy, and above it for a sell.")
move = (a.exit - a.entry) if a.side == "buy" else (a.entry - a.exit)
r = round(a.r if a.r is not None else move / risk, 2)
if (a.result == "win" and r <= 0) or (a.result == "loss" and r >= 0):
    sys.exit(f"The result '{a.result}' does not match R = {r}. Check the exit price.")

def save(src, name):
    """Return (path inside the site, width, height). Files already inside images/ are used as they are."""
    p = pathlib.Path(src).resolve()
    if (root / "images") in p.parents:
        w, h = Image.open(p).size
        return p.relative_to(root).as_posix(), w, h
    img = Image.open(p).convert("RGB")
    if img.width > 1600:
        img = img.resize((1600, round(img.height * 1600 / img.width)), Image.LANCZOS)
    out = root / "images" / name
    if img.width <= 1000: img.save(out, "WEBP", lossless=True, method=6)
    else: img.save(out, "WEBP", quality=85, method=6)
    return out.relative_to(root).as_posix(), img.width, img.height

tid = f"{a.opened}-{slug(a.symbol)}-{a.side}"
hist = data.setdefault("history", [])
if any(t["id"] == tid for t in hist):
    if not a.replace: sys.exit(f"{tid} is already recorded. Use --replace to correct it.")
    hist[:] = [t for t in hist if t["id"] != tid]

t = {"id": tid, "symbol": a.symbol, "tv": a.tv, "side": a.side, "kind": a.kind, "timeframe": a.timeframe,
     "opened": a.opened, "closed": a.closed, "entry": a.entry, "stop": a.stop, "target": a.target, "exit": a.exit,
     "result": a.result, "r": r, "approx": a.approx, "summary": a.summary}
if a.post: t["post"] = a.post
if a.before:
    t["before"], t["bW"], t["bH"] = save(a.before, f"{tid}-before.webp")
if a.after:
    t["after"], t["aW"], t["aH"] = save(a.after, f"{tid}-after.webp")
t = {k: v for k, v in t.items() if v not in (None, "")}
hist.append(t)
hist.sort(key=lambda x: (x["closed"], x["opened"]))

status = {"win": "hit", "loss": "stopped", "breakeven": "breakeven"}[a.result]
d = data.get("daily")
if d and d.get("symbol") == a.symbol and d.get("date") == a.opened:
    d["status"] = status
for o in data.get("featured", []):
    if o.get("id") == tid:
        o["status"] = status

f.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
print(f"Recorded {tid}: {a.result}, {r:+.2f}R, {len(hist)} closed trade(s) in total")
