"""Run the whole pair pipeline for new seeds: capture -> brief -> generate -> render -> qa.

Skips pairs that are already captured / generated / rendered, so it can be rerun.

Usage:
  uv run scripts/pipeline.py --generator deepseek-v4.1-flash [--workers 6]
Needs MODAL_MODEL_KEY in the environment.
"""

from __future__ import annotations

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor

import capture
import extract_brief
import generate_ai
import qa
import render
from common import PAIRS, ROOT, pair_id_for, read_json

LENGTH_OK = (0.7, 1.3)


def process(row: dict, generator: str) -> str:
    url = row["url"].strip()
    pid = pair_id_for(url)
    d = PAIRS / pid
    if not (d / "original.png").exists():
        capture.capture(url, row.get("page_type", ""), (row.get("brand") or "").strip() or None)
    meta = read_json(d / "meta.json")
    if meta["original"].get("blank_fraction", 1) > 0.4 or meta["original"]["captured_height"] < 1800:
        return f"skip  {pid}: original blank or single-screen"
    if not (d / "brief.json").exists():
        extract_brief.build_brief(pid)
    if not (d / "ai.html").exists():
        generate_ai.generate(pid, generator)
    if not (d / "ai.png").exists():
        meta = render.render(pid)
    meta = read_json(d / "meta.json")
    return f"ok    {pid}  ratio {meta.get('length_ratio')}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--generator", required=True)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    with open(ROOT / "seeds.csv", newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r.get("url")]

    def run(r):
        try:
            return process(r, args.generator)
        except Exception as e:
            return f"FAIL  {r['url']}: {type(e).__name__}: {str(e)[:150]}"

    with ThreadPoolExecutor(args.workers) as ex:
        for line in ex.map(run, rows):
            print(line, flush=True)
    qa.main()


if __name__ == "__main__":
    main()
