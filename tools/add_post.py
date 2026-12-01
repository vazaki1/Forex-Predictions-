#!/usr/bin/env python3
"""Add a daily prediction post with one or more chart images.

Images are shrunk to WebP and the post is added to the top of data/posts.json.

  python3 tools/add_post.py --title "WTI crude oil: lows swept" --excerpt "One line for the home page." \
      --body-file post.txt --category Commodities --pair TVC:USOIL \
      --image main.png --alt "Describe the chart" --caption "Short caption" \
      --image second.png --alt "..." --caption "..."

The first --image is the main picture (top of the post and the home-page card).
Repeat --image, --alt and --caption in the same order for more pictures.

The body file is plain text. Separate paragraphs with a blank line. A paragraph that is
only [image:2] puts the second picture at that spot (the first is always at the top).
Pictures that are never placed are added after the last paragraph.
"""
import argparse, datetime, json, pathlib, re, sys
from PIL import Image

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]

ap = argparse.ArgumentParser()
ap.add_argument("--image", action="append", required=True)
ap.add_argument("--alt", action="append", default=[], help="Describe each chart for screen readers and search")
ap.add_argument("--caption", action="append", default=[])
ap.add_argument("--title", required=True)
ap.add_argument("--excerpt", required=True)
ap.add_argument("--body-file", required=True)
ap.add_argument("--category", default="Forex")
ap.add_argument("--pair", help="TradingView symbol, e.g. FX:EURUSD, adds an Open live chart button")
ap.add_argument("--pdf", help="Guide PDF path, e.g. guides/my-guide.pdf, adds a PDF button")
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

(root / "images").mkdir(exist_ok=True)
images = []
for n, path in enumerate(a.image):
    img = Image.open(path).convert("RGB")
    if img.width > 1600:
        img = img.resize((1600, round(img.height * 1600 / img.width)), Image.LANCZOS)
    name = f"{pid}.webp" if n == 0 else f"{pid}-{n + 1}.webp"
    out = root / "images" / name
    if img.width <= 1000:
        img.save(out, "WEBP", lossless=True, method=6)  # small screenshots stay sharp
    else:
        img.save(out, "WEBP", quality=85, method=6)
    images.append({"src": f"images/{name}", "w": img.width, "h": img.height,
                   "alt": a.alt[n] if n < len(a.alt) else a.title,
                   "caption": a.caption[n] if n < len(a.caption) else ""})
    print(f"  {name}: {out.stat().st_size // 1024} KB, {img.width}x{img.height}")

body = [b.strip().replace("\n", " ") for b in re.split(r"\n\s*\n", pathlib.Path(a.body_file).read_text()) if b.strip()]
post = {"id": pid, "title": a.title, "date": a.date, "category": a.category, "excerpt": a.excerpt,
        "affiliate": a.affiliate, "image": images[0]["src"], "imageW": images[0]["w"], "imageH": images[0]["h"],
        "imageAlt": images[0]["alt"], "images": images, "body": body}
if a.pair: post["pair"] = a.pair
if a.pdf: post["pdf"] = a.pdf
posts.insert(0, post)
posts_file.write_text(json.dumps(posts, indent=2, ensure_ascii=False) + "\n")
print(f"Added {pid} with {len(images)} image(s) and {len(body)} paragraphs")
