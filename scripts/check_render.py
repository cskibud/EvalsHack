"""Render check: find pairs where a judge could win on broken rendering instead of design.

For each kept pair, load BOTH pages in Chromium and record:
  - img tags that failed to load (broken), and visible ones (>= 40 px)
  - brief images the AI page never used (missing)
  - repeated text blocks (duplicated copy)
Writes pairs/render_check.csv and prints the pairs that fail.

Usage: uv run scripts/check_render.py [--workers 6]
"""

from __future__ import annotations

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor

from playwright.sync_api import sync_playwright

from common import PAIRS, SCROLL_JS, VIEWPORT, read_json

PAGE_JS = """
() => {
  const imgs = [...document.images];
  const vis = imgs.filter(i => { const r = i.getBoundingClientRect(); return r.width >= 40 && r.height >= 40; });
  const broken = vis.filter(i => !i.complete || i.naturalWidth === 0);
  const blocks = [...document.querySelectorAll('h1,h2,h3,h4,p,li,blockquote,figcaption')]
    .map(e => e.innerText.trim().replace(/\\s+/g, ' ')).filter(t => t.length >= 40);
  const seen = {}; let dup = 0;
  for (const t of blocks) { if (seen[t]) dup++; seen[t] = 1; }
  return { imgs: vis.length, broken: broken.length, dup_blocks: dup,
           srcs: imgs.map(i => i.currentSrc || i.src) };
}
"""


def check_page(browser, url: str) -> dict:
    page = browser.new_page(viewport=VIEWPORT)
    try:
        try:
            page.goto(url, wait_until="networkidle", timeout=45_000)
        except Exception:
            page.goto(url, wait_until="load", timeout=60_000)
        page.evaluate(SCROLL_JS)
        page.wait_for_timeout(2500)
        return page.evaluate(PAGE_JS)
    finally:
        page.close()


def check(pid: str) -> dict:
    d = PAIRS / pid
    meta = read_json(d / "meta.json")
    brief = read_json(d / "brief.json")
    brief_imgs = [i["src"] if isinstance(i, dict) else i for i in brief.get("images", [])]
    with sync_playwright() as p:
        b = p.chromium.launch()
        ai = check_page(b, (d / "ai.html").resolve().as_uri())
        orig = check_page(b, meta["url"])
        b.close()
    used = set(ai.pop("srcs"))
    orig.pop("srcs")
    missing = sum(1 for s in brief_imgs if s and s not in used)
    return {"pair_id": pid, "ai_imgs": ai["imgs"], "ai_broken": ai["broken"], "ai_dup_blocks": ai["dup_blocks"],
            "brief_imgs": len(brief_imgs), "brief_imgs_unused": missing,
            "orig_imgs": orig["imgs"], "orig_broken": orig["broken"], "orig_dup_blocks": orig["dup_blocks"]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    ids = sorted(d.name for d in PAIRS.iterdir()
                 if (d / "meta.json").exists() and read_json(d / "meta.json").get("kept"))

    def run(pid):
        try:
            return check(pid)
        except Exception as e:
            return {"pair_id": pid, "error": f"{type(e).__name__}: {str(e)[:120]}"}

    with ThreadPoolExecutor(args.workers) as ex:
        rows = list(ex.map(run, ids))
    fields = ["pair_id", "ai_imgs", "ai_broken", "ai_dup_blocks", "brief_imgs", "brief_imgs_unused",
              "orig_imgs", "orig_broken", "orig_dup_blocks", "error"]
    with open(PAIRS / "render_check.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        if r.get("error") or r["ai_broken"] or r["ai_dup_blocks"] or r["brief_imgs_unused"]:
            print({k: v for k, v in r.items() if v})
    print(f"{len(rows)} pairs checked")


if __name__ == "__main__":
    main()
