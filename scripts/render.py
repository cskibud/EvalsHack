"""Render each pair's AI page (ai.html) to ai.png exactly like the original.

Usage:
  uv run scripts/render.py            # every pair with ai.html
  uv run scripts/render.py PAIR_ID ...
"""

from __future__ import annotations

import argparse

from playwright.sync_api import sync_playwright

from common import PAIRS, VIEWPORT, read_json, screenshot_page, write_json


# The generator only saw "Brand"; put the site's real name back so both sides match.
SET_NAME_JS = """
(name) => {
  if (!name) return;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n; while ((n = walker.nextNode())) {
    if (/\\bBrand\\b/.test(n.nodeValue)) n.nodeValue = n.nodeValue.replace(/\\bBrand\\b/g, name);
  }
  document.title = name;
}
"""


def render(pid: str) -> dict:
    d = PAIRS / pid
    meta = read_json(d / "meta.json")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1)
        page.goto((d / "ai.html").resolve().as_uri(), wait_until="networkidle", timeout=60_000)
        page.wait_for_timeout(1000)
        if not meta.get("brand_stripped", True):
            page.evaluate(SET_NAME_JS, meta.get("display_name") or "")
        size = screenshot_page(page, d / "ai.png")
        browser.close()
    meta = read_json(d / "meta.json")
    meta["ai"] = {**meta.get("ai", {}), **size}
    o, a = meta["original"]["captured_height"], size["captured_height"]
    meta["length_ratio"] = round(a / o, 2) if o else None
    write_json(d / "meta.json", meta)
    return meta


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pair_ids", nargs="*")
    args = ap.parse_args()
    ids = args.pair_ids or sorted(p.name for p in PAIRS.iterdir() if (p / "ai.html").exists())
    for pid in ids:
        meta = render(pid)
        flag = "" if meta["length_ratio"] and 0.8 <= meta["length_ratio"] <= 1.25 else "  <- length mismatch"
        print(f"ok    {pid}  length ratio {meta['length_ratio']}{flag}")


if __name__ == "__main__":
    main()
