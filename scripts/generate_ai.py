"""Generate the AI recreation of each page from its content brief (not the screenshot).

Usage:
  uv run scripts/generate_ai.py --model GENERATOR            # every pair with brief.json
  uv run scripts/generate_ai.py --model GENERATOR PAIR_ID ...
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from concurrent.futures import ThreadPoolExecutor

from common import PAIRS, read_json, write_json
from llm import chat

PROMPT = """Build a polished single-page website for this content.

Rules:
- Output one complete HTML file with all CSS inline in a <style> tag. No JavaScript frameworks, no external CSS.
- Use the text below exactly, in the same order. The business is called "Brand".
- Use the listed images by their URLs, in the positions given. Do not invent other images.
- The page is viewed on a 1440 px wide desktop screen.
- Reply with only the HTML, starting with <!DOCTYPE html>.

Page type: {page_type}
Navigation links: {nav}

Content, in order (images are referenced as IMAGE n):
{blocks}

Images:
{images}
"""


def render_prompt(brief: dict) -> str:
    lines = []
    for b in brief["blocks"]:
        if b["type"] == "image":
            lines.append(f"[IMAGE {b['index']}]")
        else:
            lines.append(f"{b['type']}: {b['text']}")
    imgs = "\n".join(f"IMAGE {i}: {im['src']}  (alt: {im['alt'] or 'none'})" for i, im in enumerate(brief["images"]))
    return PROMPT.format(page_type=brief.get("page_type") or "website",
                         nav=", ".join(brief.get("navigation", [])) or "none",
                         blocks="\n".join(lines), images=imgs or "none")


def extract_html(text: str) -> str:
    m = re.search(r"```(?:html)?\s*(.*?)```", text, re.S)
    html = m.group(1) if m else text
    i = html.lower().find("<!doctype")
    return html[i:] if i >= 0 else html


def generate(pid: str, model: str) -> str:
    d = PAIRS / pid
    prompt = render_prompt(read_json(d / "brief.json"))
    out = chat(model, [{"role": "user", "content": prompt}], max_tokens=16000, temperature=0.7)
    html = extract_html(out["text"])
    if "<html" not in html.lower() or len(html) < 500:
        raise RuntimeError(f"no usable HTML (got {len(out['text'])} chars)")
    (d / "ai.html").write_text(html, encoding="utf-8")
    meta = read_json(d / "meta.json")
    meta["ai"] = {"generator": model, "generator_model_id": out["model"], "temperature": 0.7,
                  "generated": dt.datetime.now().isoformat(timespec="seconds"), "usage": out["usage"]}
    write_json(d / "meta.json", meta)
    (d / "generator_prompt.txt").write_text(prompt, encoding="utf-8")
    return pid


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pair_ids", nargs="*")
    ap.add_argument("--model", required=True, help="name from models.json")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--force", action="store_true", help="regenerate pairs that already have ai.html")
    args = ap.parse_args()
    ids = args.pair_ids or sorted(p.name for p in PAIRS.iterdir() if (p / "brief.json").exists())
    if not args.force:
        ids = [i for i in ids if not (PAIRS / i / "ai.html").exists()]
    with ThreadPoolExecutor(args.workers) as ex:
        futs = {ex.submit(generate, pid, args.model): pid for pid in ids}
        for f, pid in futs.items():
            try:
                f.result()
                print(f"ok    {pid}")
            except Exception as e:
                print(f"FAIL  {pid}: {e}")


if __name__ == "__main__":
    main()
