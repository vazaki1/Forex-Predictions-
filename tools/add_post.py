#!/usr/bin/env python3
"""Add a daily prediction post.

Compresses the chart image to WebP (max 1600px wide) and puts the post at the
top of data/posts.json. Example:

  python3 tools/add_post.py --image eurusd.png --title "EUR/USD: buyers defend 1.0500" \
      --excerpt "One-line summary shown on the home page." --body-file eurusd.txt \
      --pair FX:EURUSD --category Forex

The body file is plain text. Separate paragraphs with a blank line.
"""
import argparse, datetime, json, pathlib, re, sys
from PIL import Image

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]

ap = argparse.ArgumentParser()
ap.add_argument("--image", required=True)
ap.add_argument("--title", required=True)
ap.add_argument("--excerpt", required=True)
ap.add_argument("--body-file", required=True)
ap.add_argument("--category", default="Forex")
ap.add_argument("--alt", help="Describe the chart for screen readers and search")
ap.add_argument("--pair", help="TradingView symbol, e.g. FX:EURUSD, adds an Open live chart button")
ap.add_argument("--pdf", help="Path of a guide PDF, e.g. guides/my-guide.pdf, adds a PDF button")
ap.add_argument("--date", default=datetime.date.today().isoformat())
ap.add_argument("--affiliate", action="store_true")
ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
a = ap.parse_args()

root = pathlib.Path(a.root)
pid = f"{a.date}-{slug(a.title)}"
posts_file = root / "data" / "posts.json"
posts = json.loads(posts_file.read_text())
if any(p["id"] == pid for p in posts):
    sys.exit(f"A post with id {pid} already exists.")

img = Image.open(a.image)
img = img.convert("RGB")
if img.width > 1600:
    img = img.resize((1600, round(img.height * 1600 / img.width)), Image.LANCZOS)
(root / "images").mkdir(exist_ok=True)
out = root / "images" / f"{pid}.webp"
img.save(out, "WEBP", quality=82, method=6)

body = [b.strip().replace("\n", " ") for b in re.split(r"\n\s*\n", pathlib.Path(a.body_file).read_text()) if b.strip()]
post = {"id": pid, "title": a.title, "date": a.date, "category": a.category, "excerpt": a.excerpt,
        "affiliate": a.affiliate, "image": f"images/{pid}.webp", "imageW": img.width, "imageH": img.height,
        "imageAlt": a.alt or a.title, "body": body}
if a.pair: post["pair"] = a.pair
if a.pdf: post["pdf"] = a.pdf
posts.insert(0, post)
posts_file.write_text(json.dumps(posts, indent=2, ensure_ascii=False) + "\n")
print(f"Added {pid}: {out.name} {out.stat().st_size // 1024} KB, {img.width}x{img.height}, {len(body)} paragraphs")
