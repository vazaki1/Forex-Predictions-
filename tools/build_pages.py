#!/usr/bin/env python3
"""Build a real, crawlable page for every post, plus sitemap.xml.

Run after adding or changing posts (add_post.py, close_trade.py, or editing data/posts.json):

    python3 tools/build_pages.py

Each post gets post/<id>.html, served at https://forexpredictions.online/post/<id>.
The page is index.html with the post's own title, description, canonical link, social card,
structured data and the full article text already in the HTML, so search engines see it
without running JavaScript. Needs: pip install playwright (Chromium already installed).
"""
import json, re, html, sys, threading, http.server, socketserver, functools
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://forexpredictions.online"
esc = lambda s: html.escape(s, quote=True)


def prerender(posts):
    from playwright.sync_api import sync_playwright

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    handler = functools.partial(Quiet, directory=str(ROOT))
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    out = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1100, "height": 900}, color_scheme="light")
        # outside widgets are not needed for the article text
        pg.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        for p in posts:
            pg.goto(base + "#post-" + p["id"])
            pg.wait_for_selector("#article h1", timeout=15000)
            out[p["id"]] = pg.inner_html("#article")
        b.close()
    srv.shutdown()
    return out


def build():
    posts = json.loads((ROOT / "data/posts.json").read_text(encoding="utf-8"))
    tpl = (ROOT / "index.html").read_text(encoding="utf-8")
    articles = prerender(posts)
    outdir = ROOT / "post"
    outdir.mkdir(exist_ok=True)
    keep = set()
    for p in posts:
        url = f"{SITE}/post/{p['id']}"
        title = f"{p['title']} – Forex Predictions"
        desc = p.get("excerpt", "")
        imgs = p.get("images") or []
        img = (imgs[0]["src"] if imgs else p.get("image")) or "images/og.png"
        img_abs = f"{SITE}/{img}"
        ld = {
            "@context": "https://schema.org", "@type": "Article", "headline": p["title"],
            "description": desc, "datePublished": p["date"], "dateModified": (p.get("result") or {}).get("date", p["date"]),
            "image": [img_abs], "mainEntityOfPage": url,
            "author": {"@type": "Organization", "name": "Forex Predictions"},
            "publisher": {"@type": "Organization", "name": "Forex Predictions", "logo": {"@type": "ImageObject", "url": f"{SITE}/icon-512.png"}},
        }
        h = tpl
        def sub(pattern, repl, count=1):
            nonlocal h
            h2, n = re.subn(pattern, lambda m: repl, h, count=count, flags=re.S)
            assert n >= 1, pattern
            h = h2
        sub(r"<head>\n", '<head>\n<base href="/">\n')
        sub(r"<title>.*?</title>", f"<title>{esc(title)}</title>")
        sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{esc(desc)}">')
        sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">')
        sub(r'<meta property="og:type" content="website">', '<meta property="og:type" content="article">')
        sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{esc(title)}">')
        sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{esc(desc)}">')
        sub(r'<meta property="og:image" content="[^"]*">', f'<meta property="og:image" content="{img_abs}"><meta property="og:url" content="{url}">')
        sub(r"<style>", '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n<style>")
        sub(r"</style>", "body:not(.ready) #v-post section{visibility:visible}\n</style>")
        sub(r'<div class="view" id="v-post"><section><article class="prose" id="article"></article></section></div>',
            '<div class="view on" id="v-post"><section><article class="prose" id="article">' + articles[p["id"]] + "</article></section></div>")
        (outdir / f"{p['id']}.html").write_text(h, encoding="utf-8")
        keep.add(f"{p['id']}.html")
    for f in outdir.glob("*.html"):
        if f.name not in keep:
            f.unlink()
    # sitemap
    urls = [(SITE + "/", max(p["date"] for p in posts))]
    urls += [(f"{SITE}/post/{p['id']}", (p.get("result") or {}).get("date", p["date"])) for p in posts]
    try:
        for g in json.loads((ROOT / "data/guides.json").read_text(encoding="utf-8")):
            if g.get("file"):
                urls.append((f"{SITE}/{g['file']}", None))
    except Exception:
        pass
    x = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u, d in urls:
        x.append(f"<url><loc>{esc(u)}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>")
    x.append("</urlset>\n")
    (ROOT / "sitemap.xml").write_text("\n".join(x), encoding="utf-8")
    print(f"Built {len(posts)} post pages and sitemap.xml")


if __name__ == "__main__":
    build()
