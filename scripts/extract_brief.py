"""Turn each captured original.html into a content brief (text + images, in order).

The brief is what the AI generator sees: same words, same images, same section order,
brand replaced with "Brand". It never sees the screenshot, so design is the only thing
the generator has to invent.

Usage:
  uv run scripts/extract_brief.py            # every pair with original.html
  uv run scripts/extract_brief.py PAIR_ID ...
"""

from __future__ import annotations

import argparse
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from common import PAIRS, read_json, write_json

BLOCK_TAGS = ["h1", "h2", "h3", "h4", "p", "li", "blockquote", "figcaption", "button", "a", "img"]
MAX_TEXT_CHARS = 6000
MAX_IMAGES = 12


def brand_regex(brand: str) -> re.Pattern:
    letters = [re.escape(c) for c in re.sub(r"[^a-z0-9]", "", brand.lower())]
    return re.compile(r"[\s'’\-_.&]*".join(letters), re.I)


def build_brief(pid: str) -> dict:
    d = PAIRS / pid
    meta = read_json(d / "meta.json")
    soup = BeautifulSoup((d / "original.html").read_text(encoding="utf-8"), "html.parser")
    for t in soup(["script", "style", "noscript", "svg", "iframe", "template"]):
        t.decompose()
    brand_re = brand_regex(meta["brand"]) if len(meta.get("brand", "")) >= 3 else None

    def clean(s: str) -> str:
        s = re.sub(r"\s+", " ", s).strip()
        return brand_re.sub("Brand", s) if brand_re else s

    blocks, seen_text, images, total = [], set(), [], 0
    in_nav = lambda el: el.find_parent(["nav", "header"]) is not None
    nav_links = []
    for el in soup.body.find_all(BLOCK_TAGS) if soup.body else []:
        if el.name == "img":
            src = el.get("src") or el.get("data-src") or ""
            alt = clean(el.get("alt", ""))
            if not src or src.startswith("data:") or "logo" in (src + alt).lower():
                continue
            url = urljoin(meta["url"], src)
            if url not in [i["src"] for i in images] and len(images) < MAX_IMAGES:
                images.append({"src": url, "alt": alt})
                blocks.append({"type": "image", "index": len(images) - 1})
            continue
        # skip containers whose text is already covered by a child block
        if el.find(BLOCK_TAGS[:-1]):
            continue
        text = clean(el.get_text(" "))
        if not text or len(text) < 2 or text in seen_text:
            continue
        seen_text.add(text)
        if el.name == "a" and in_nav(el):
            nav_links.append(text)
            continue
        kind = {"a": "link", "button": "button"}.get(el.name, el.name)
        if total + len(text) > MAX_TEXT_CHARS:
            break
        total += len(text)
        blocks.append({"type": kind, "text": text})

    brief = {
        "pair_id": pid,
        "page_type": meta.get("page_type", ""),
        "brand_name": "Brand",
        "navigation": nav_links[:10],
        "blocks": blocks,
        "images": images,
    }
    write_json(d / "brief.json", brief)
    return brief


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pair_ids", nargs="*")
    args = ap.parse_args()
    ids = args.pair_ids or sorted(p.name for p in PAIRS.iterdir() if (p / "original.html").exists())
    for pid in ids:
        b = build_brief(pid)
        print(f"ok    {pid}  {len(b['blocks'])} blocks, {len(b['images'])} images")


if __name__ == "__main__":
    main()
