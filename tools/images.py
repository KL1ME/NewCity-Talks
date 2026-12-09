#!/usr/bin/env python3
"""Make the site's images fast to load.

1. Writes a .webp next to every .jpg/.jpeg/.png under public/ (logos excluded,
   they are tiny and used as favicons). The originals stay: tools/seo.py uses
   the JPGs for social-media previews, which not every platform reads as WebP.
2. Rewrites every <img> in the top-level pages:
   - src points at the .webp version when one exists
   - width/height from the real file, so the page doesn't jump while loading
   - decoding="async" everywhere
   - loading="lazy" for images below the fold; the masthead logo, the
     homepage hero and the first content image of each page load eagerly,
     and that first image also gets fetchpriority="high"
3. Points data/articles.json and assets/latest.js at the .webp files.

Needs Pillow:  python3 -m pip install pillow
Run after adding images or pages:  python3 tools/images.py
It is idempotent.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
RASTER = {".jpg", ".jpeg", ".png"}
QUALITY = 80
MAX_SIDE = 1600

IMG_RE = re.compile(r"<img\b[^>]*>", re.S)
ATTR_RE = re.compile(r'\s([a-zA-Z-]+)="([^"]*)"')


def convertible(path: Path) -> bool:
    return path.suffix.lower() in RASTER and "logo" not in path.parts


def make_webp(src: Path) -> tuple[int, int]:
    dst = src.with_suffix(".webp")
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return src.stat().st_size, dst.stat().st_size
    with Image.open(src) as im:
        im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
        im.save(dst, "WEBP", quality=QUALITY, method=6)
    return src.stat().st_size, dst.stat().st_size


def webp_for(path: str) -> str:
    p = Path(path)
    if p.suffix.lower() in RASTER and (ROOT / p.with_suffix(".webp")).exists() and "logo" not in p.parts:
        return str(p.with_suffix(".webp"))
    return path


_size_cache: dict[str, tuple[int, int] | None] = {}


def size_of(path: str) -> tuple[int, int] | None:
    if path not in _size_cache:
        f = ROOT / path
        try:
            with Image.open(f) as im:
                _size_cache[path] = im.size
        except (FileNotFoundError, OSError):
            _size_cache[path] = None
    return _size_cache[path]


def set_attr(tag: str, name: str, value: str) -> str:
    if re.search(rf'\s{name}="[^"]*"', tag):
        return re.sub(rf'(\s{name}=")[^"]*(")', lambda m: m.group(1) + value + m.group(2), tag)
    return re.sub(r"\s*/?>$", lambda m: f' {name}="{value}"' + m.group(0), tag, count=1)


def drop_attr(tag: str, name: str) -> str:
    return re.sub(rf'\s{name}="[^"]*"', "", tag)


def rewrite_page(path: Path) -> bool:
    src = path.read_text(encoding="utf-8")
    main_at = src.find("<main")
    masthead_end = src.find("</header>")
    first_content_done = False
    # Everything inside the page's hero section (<section class="hero ...">) is above the fold.
    hero_start = src.find('<section class="hero')
    hero_end = src.find("</section>", hero_start) if hero_start != -1 else -1

    def fix(m: re.Match) -> str:
        nonlocal first_content_done
        tag, pos = m.group(0), m.start()
        attrs = dict(ATTR_RE.findall(tag))
        url = attrs.get("src", "")
        if not url.startswith("public/"):
            return tag
        new_url = webp_for(url)
        tag = set_attr(tag, "src", new_url)
        dims = size_of(new_url)
        if dims:
            tag = set_attr(set_attr(tag, "width", str(dims[0])), "height", str(dims[1]))
        tag = set_attr(tag, "decoding", "async")

        line_start = src.rfind("\n", 0, pos)
        context = src[line_start:pos]
        in_masthead = pos < masthead_end
        in_hero = 'class="hb ' in context or hero_start < pos < hero_end
        is_first = main_at != -1 and pos > main_at and not first_content_done and "logo" not in url
        if is_first:
            first_content_done = True
        if in_masthead or in_hero or is_first or "/logo/" in url:
            tag = drop_attr(tag, "loading")
            if is_first or 'hb-1' in context:
                tag = set_attr(tag, "fetchpriority", "high")
        else:
            tag = drop_attr(tag, "fetchpriority")
            tag = set_attr(tag, "loading", "lazy")
        return tag

    new = IMG_RE.sub(fix, src)
    if new != src:
        path.write_text(new, encoding="utf-8")
        return True
    return False


def rewrite_data() -> None:
    data_file = ROOT / "data" / "articles.json"
    data = json.loads(data_file.read_text(encoding="utf-8"))
    for a in data.get("articles", []):
        if a.get("image"):
            a["image"] = webp_for(a["image"])
    data_file.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    js = ROOT / "assets" / "latest.js"
    code = js.read_text(encoding="utf-8")
    code = re.sub(r"'(public/[^']+\.(?:jpe?g|png))'", lambda m: f"'{webp_for(m.group(1))}'", code)
    js.write_text(code, encoding="utf-8")


def main() -> None:
    before = after = 0
    count = 0
    for f in sorted(PUBLIC.rglob("*")):
        if f.is_file() and convertible(f):
            b, a = make_webp(f)
            before, after, count = before + b, after + a, count + 1
    print(f"{count} images: {before / 1e6:.1f} MB as JPG/PNG -> {after / 1e6:.1f} MB as WebP")
    changed = [p.name for p in sorted(ROOT.glob("*.html")) if rewrite_page(p)]
    rewrite_data()
    print(f"{len(changed)} pages updated")


if __name__ == "__main__":
    main()
