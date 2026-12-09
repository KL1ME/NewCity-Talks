#!/usr/bin/env python3
"""Generate the SEO layer of the site from the HTML pages themselves.

For every top-level *.html page it writes (between <!-- seo:start --> and
<!-- seo:end --> markers, right after <meta name="description">):
canonical URL, Open Graph + Twitter tags, theme colour, RSS link and
JSON-LD structured data (NewsArticle for articles, WebSite/Organization
for the homepage). It also regenerates sitemap.xml, robots.txt and feed.xml.

Run it after adding or editing a page:

    python3 tools/seo.py
    SITE_URL=https://city-talks.gr/ python3 tools/seo.py   # after a domain move

It is idempotent: running it twice gives the same output.
"""
from __future__ import annotations

import html
import json
import os
import re
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_URL = os.environ.get("SITE_URL", "https://kl1me.github.io/NewCity-Talks/").rstrip("/") + "/"
SITE_NAME = "CITY TALKS"
SITE_DESC = "Ανεξάρτητη επιθεώρηση για την Τοπική Αυτοδιοίκηση και τις Έξυπνες Πόλεις."
DEFAULT_IMAGE = "public/hero/city-talks-04-urban-smart-cities.jpg"
LOGO = "public/logo/city-talks-logo-purple.png"
THEME = "#241636"

MONTHS = {
    "Ιανουαρίου": 1, "Φεβρουαρίου": 2, "Μαρτίου": 3, "Απριλίου": 4,
    "Μαΐου": 5, "Ιουνίου": 6, "Ιουλίου": 7, "Αυγούστου": 8,
    "Σεπτεμβρίου": 9, "Οκτωβρίου": 10, "Νοεμβρίου": 11, "Δεκεμβρίου": 12,
}
DATE_RE = re.compile(r"\b([0-3]?\d)\s+(" + "|".join(MONTHS) + r")\s+(20\d\d)\b")
BLOCK_RE = re.compile(r"\n?<!-- seo:start -->.*?<!-- seo:end -->", re.S)
DESC_RE = re.compile(r'<meta name="description"[^>]*>')


def text(fragment: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def first(pattern: str, src: str, flags: int = re.S) -> str | None:
    m = re.search(pattern, src, flags)
    return m.group(1) if m else None


def absolute(path: str) -> str:
    return SITE_URL + path.lstrip("/") if not path.startswith("http") else path


def page_url(name: str) -> str:
    return SITE_URL if name == "index.html" else SITE_URL + name


def share_image(path: str) -> str:
    """Social platforms read JPG/PNG most reliably: prefer the original over its .webp copy."""
    if path.endswith(".webp"):
        for ext in (".jpg", ".jpeg", ".png", ".JPG"):
            original = path[: -len(".webp")] + ext
            if (ROOT / original).exists():
                return original
    return path


def parse(path: Path) -> dict:
    src = path.read_text(encoding="utf-8")
    title = text(first(r"<title>(.*?)</title>", src) or SITE_NAME)
    short_title = re.split(r"\s+[|—]\s+CITY TALKS\s*$", title)[0]
    desc = html.unescape(first(r'<meta name="description" content="([^"]*)"', src) or SITE_DESC)
    info = {"file": path.name, "src": src, "title": title, "short_title": short_title,
            "description": desc, "image": DEFAULT_IMAGE, "article": False}

    if path.name.startswith("arthro-"):
        body = src.split("</head>", 1)[-1]
        hero = re.search(r'class="art-hero".*?<img[^>]*src="([^"]+)"', body, re.S)
        h1 = first(r"<h1[^>]*>(.*?)</h1>", body)
        author = first(r'class="ab-name">(.*?)</div>', body)
        byline_at = body.find('class="ab-name"')
        date = DATE_RE.search(body, max(byline_at, 0))
        section = first(r'<span class="kicker[^"]*">(.*?)</span>', body)
        info.update(
            article=True,
            headline=text(h1) if h1 else short_title,
            image=share_image(hero.group(1)) if hero else DEFAULT_IMAGE,
            author=text(author) if author else SITE_NAME,
            section=text(section) if section else None,
            date=(datetime(int(date.group(3)), MONTHS[date.group(2)], int(date.group(1)), 9, 0,
                           tzinfo=timezone.utc) if date else None),
        )
    return info


def jsonld(info: dict) -> dict:
    publisher = {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL,
                 "logo": {"@type": "ImageObject", "url": absolute(LOGO)}}
    if info["article"]:
        data = {
            "@context": "https://schema.org", "@type": "NewsArticle",
            "headline": info["headline"], "description": info["description"],
            "image": [absolute(info["image"])], "inLanguage": "el",
            "mainEntityOfPage": page_url(info["file"]),
            "author": {"@type": "Organization" if info["author"] == "City Talks" else "Person",
                       "name": info["author"]},
            "publisher": publisher,
        }
        if info["date"]:
            data["datePublished"] = info["date"].date().isoformat()
        if info["section"]:
            data["articleSection"] = info["section"]
        return data
    if info["file"] == "index.html":
        return {"@context": "https://schema.org", "@graph": [
            {"@type": "WebSite", "name": SITE_NAME, "url": SITE_URL, "inLanguage": "el",
             "description": SITE_DESC},
            publisher,
        ]}
    return {"@context": "https://schema.org", "@type": "WebPage", "name": info["short_title"],
            "url": page_url(info["file"]), "inLanguage": "el",
            "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": SITE_URL}}


def block(info: dict) -> str:
    a = lambda s: html.escape(s, quote=True)
    url, img = page_url(info["file"]), absolute(info["image"])
    lines = [
        f'<link rel="canonical" href="{a(url)}" />',
        f'<meta name="theme-color" content="{THEME}" />',
        f'<link rel="alternate" type="application/rss+xml" title="{SITE_NAME}" href="{a(absolute("feed.xml"))}" />',
        f'<meta property="og:site_name" content="{SITE_NAME}" />',
        '<meta property="og:locale" content="el_GR" />',
        f'<meta property="og:type" content="{"article" if info["article"] else "website"}" />',
        f'<meta property="og:title" content="{a(info["short_title"])}" />',
        f'<meta property="og:description" content="{a(info["description"])}" />',
        f'<meta property="og:url" content="{a(url)}" />',
        f'<meta property="og:image" content="{a(img)}" />',
        '<meta name="twitter:card" content="summary_large_image" />',
        f'<meta name="twitter:title" content="{a(info["short_title"])}" />',
        f'<meta name="twitter:description" content="{a(info["description"])}" />',
        f'<meta name="twitter:image" content="{a(img)}" />',
    ]
    if info["article"] and info["date"]:
        lines.append(f'<meta property="article:published_time" content="{info["date"].date().isoformat()}" />')
    if info["article"] and info["section"]:
        lines.append(f'<meta property="article:section" content="{a(info["section"])}" />')
    ld = json.dumps(jsonld(info), ensure_ascii=False, indent=None).replace("</", "<\\/")
    lines.append(f'<script type="application/ld+json">{ld}</script>')
    return "<!-- seo:start -->\n" + "\n".join(lines) + "\n<!-- seo:end -->"


def write_page(info: dict) -> bool:
    src = BLOCK_RE.sub("", info["src"])
    m = DESC_RE.search(src)
    if not m:
        print(f"  ! {info['file']}: no <meta name=description>, skipped")
        return False
    new = src[: m.end()] + "\n" + block(info) + src[m.end():]
    if new != info["src"]:
        Path(ROOT / info["file"]).write_text(new, encoding="utf-8")
        return True
    return False


def write_sitemap(pages: list[dict]) -> None:
    today = datetime.now(timezone.utc).date().isoformat()
    rows = []
    for p in pages:
        lastmod = p["date"].date().isoformat() if p.get("date") else today
        prio = "1.0" if p["file"] == "index.html" else "0.8" if p["article"] else "0.6"
        rows.append(f"  <url><loc>{html.escape(page_url(p['file']))}</loc>"
                    f"<lastmod>{lastmod}</lastmod><priority>{prio}</priority></url>")
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(rows) + "\n</urlset>\n", encoding="utf-8")
    (ROOT / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {absolute('sitemap.xml')}\n", encoding="utf-8")


def write_feed(pages: list[dict]) -> None:
    arts = sorted((p for p in pages if p["article"] and p["date"]), key=lambda p: p["date"], reverse=True)
    e = html.escape
    items = []
    for p in arts:
        items.append(
            "    <item>\n"
            f"      <title>{e(p['headline'])}</title>\n"
            f"      <link>{e(page_url(p['file']))}</link>\n"
            f"      <guid isPermaLink=\"true\">{e(page_url(p['file']))}</guid>\n"
            f"      <pubDate>{format_datetime(p['date'])}</pubDate>\n"
            f"      <dc:creator>{e(p['author'])}</dc:creator>\n"
            + (f"      <category>{e(p['section'])}</category>\n" if p["section"] else "")
            + f"      <description>{e(p['description'])}</description>\n"
            f"      <enclosure url=\"{e(absolute(p['image']))}\" type=\"image/jpeg\" length=\"0\" />\n"
            "    </item>")
    built = format_datetime(arts[0]["date"]) if arts else format_datetime(datetime.now(timezone.utc))
    (ROOT / "feed.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        "  <channel>\n"
        f"    <title>{SITE_NAME}</title>\n"
        f"    <link>{SITE_URL}</link>\n"
        f"    <description>{e(SITE_DESC)}</description>\n"
        "    <language>el</language>\n"
        f"    <lastBuildDate>{built}</lastBuildDate>\n"
        f"    <atom:link href=\"{absolute('feed.xml')}\" rel=\"self\" type=\"application/rss+xml\" />\n"
        + "\n".join(items) + "\n  </channel>\n</rss>\n", encoding="utf-8")


def main() -> None:
    pages = [parse(p) for p in sorted(ROOT.glob("*.html"))]
    changed = [p["file"] for p in pages if write_page(p)]
    write_sitemap(pages)
    write_feed(pages)
    print(f"SITE_URL = {SITE_URL}")
    print(f"{len(pages)} pages, {len(changed)} updated; sitemap.xml, robots.txt, feed.xml written")
    for p in pages:
        if p["article"]:
            d = p["date"].date().isoformat() if p["date"] else "NO DATE"
            print(f"  {p['file']:34} {d}  {p['author']:26} {p['image']}")


if __name__ == "__main__":
    main()
