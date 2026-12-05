"""Capture designer pages: HTML + 1440 px full-page screenshot, brand stripped.

Usage:
  uv run scripts/capture.py --seeds seeds.csv          # every row
  uv run scripts/capture.py https://example.com ...    # specific URLs
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import shutil
import sys

from playwright.sync_api import sync_playwright

from common import BLOCKED_RE, PAIRS, VIEWPORT, brand_for, pair_id_for, screenshot_page, write_json

# Replace the brand word in visible text and hide likely logos, so models can't
# recognise the site and so both sides of a pair carry the same placeholder.
STRIP_BRAND_JS = """
(brand) => {
  if (brand && brand.length >= 3) {
    // letters of the brand with any punctuation/space between them: matches
    // "chambresdamis" against "Chambres d'Amis" or "CHAMBRES D’AMIS"
    const letters = brand.replace(/[^a-z0-9]/gi, '').split('');
    const re = new RegExp(letters.join("[\\\\s'’\\\\-_.&]*"), 'gi');
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let n; while ((n = walker.nextNode())) {
      if (re.test(n.nodeValue)) n.nodeValue = n.nodeValue.replace(re, 'Brand');
    }
    document.title = 'Brand';
  }
  for (const img of document.querySelectorAll('img, svg')) {
    const tag = ((img.getAttribute('alt') || '') + ' ' + (img.getAttribute('src') || '') + ' ' +
                 (img.getAttribute('class') || '') + ' ' + (img.id || '')).toLowerCase();
    if (tag.includes('logo')) img.style.visibility = 'hidden';
  }
}
"""


DISPLAY_NAME_JS = """
() => {
  const og = document.querySelector('meta[property="og:site_name"]');
  let name = (og && og.content) || document.title || '';
  name = name.split(/\\s[|–—:·-]\\s/)[0].trim();
  return name.slice(0, 40);
}
"""


def capture(url: str, page_type: str = "", brand: str | None = None, strip_brand: bool = False) -> str:
    """Capture a designer page. By default the real name stays visible, and render.py puts
    the same name into the AI page, so the name is identical on both sides and can't be a tell."""
    pid = pair_id_for(url)
    out = PAIRS / pid
    brand = brand or brand_for(url)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1)
        try:
            page.goto(url, wait_until="networkidle", timeout=25_000)
        except Exception:  # sites with endless analytics/video never go idle
            page.goto(url, wait_until="load", timeout=60_000)
        page.wait_for_timeout(2500)
        html = page.content()  # raw HTML, before brand stripping (for the brief)
        text = page.evaluate("() => document.body.innerText.slice(0, 2000)")
        if re.search(BLOCKED_RE, text, re.I) or len(text.strip()) < 80:
            browser.close()
            raise RuntimeError("blocked by bot check or page has almost no text")
        out.mkdir(parents=True, exist_ok=True)
        (out / "original.html").write_text(html, encoding="utf-8")
        display_name = page.evaluate(DISPLAY_NAME_JS) or brand
        if strip_brand:
            page.evaluate(STRIP_BRAND_JS, brand)
        size = screenshot_page(page, out / "original.png")
        browser.close()
    old = {}
    if (out / "meta.json").exists():  # keep generation info when recapturing
        from common import read_json
        old = read_json(out / "meta.json")
    write_json(out / "meta.json", {
        **old,
        "pair_id": pid,
        "url": url,
        "page_type": page_type or old.get("page_type", ""),
        "brand": brand,
        "display_name": display_name,
        "brand_stripped": strip_brand,
        "capture_date": dt.date.today().isoformat(),
        "original": size,
    })
    return pid


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--seeds", help="CSV with url,page_type[,brand] columns")
    args = ap.parse_args()
    rows = [{"url": u} for u in args.urls]
    if args.seeds:
        with open(args.seeds, newline="", encoding="utf-8-sig") as f:
            rows += [r for r in csv.DictReader(f) if r.get("url")]
    if not rows:
        ap.error("give URLs or --seeds")
    failed = 0
    for r in rows:
        try:
            pid = capture(r["url"].strip(), r.get("page_type", ""), (r.get("brand") or "").strip() or None)
            print(f"ok    {pid}")
        except Exception as e:  # keep going; a bad seed shouldn't stop the batch
            failed += 1
            print(f"FAIL  {r['url']}: {type(e).__name__}: {e}", file=sys.stderr)
    print(f"{len(rows) - failed}/{len(rows)} captured")


if __name__ == "__main__":
    main()
