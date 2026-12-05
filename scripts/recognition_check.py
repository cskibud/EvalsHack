"""Recognition check: do the judges already know these sites?

If a judge knows what a site looks like, it could pick the designer page from memory, not from
design. Text-only prompt with the name and URL; answers saved to pairs/recognition.jsonl and
summarised in pairs/RECOGNITION.md.

Usage: MODAL_MODEL_KEY=... uv run scripts/recognition_check.py [--models glm-5.4,kimi-k3.1-pro]
"""

from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor

from common import PAIRS, read_json
from llm import chat

PROMPT = """Do you know the website {url} ("{name}")? Answer only with JSON:
{{"known": true|false, "description": "if known, one sentence on what its visual design looks like (layout, colours, type); else empty"}}
Say false if you are not sure. Do not guess."""


def parse(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        d = {}
    return {"known": d.get("known") is True, "description": str(d.get("description", ""))[:400], "valid": bool(d)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="glm-5.4,kimi-k3.1-pro")
    args = ap.parse_args()
    metas = [read_json(d / "meta.json") for d in sorted(PAIRS.iterdir())
             if (d / "meta.json").exists() and read_json(d / "meta.json").get("kept")]
    jobs = [(m, meta) for m in args.models.split(",") for meta in metas]

    def run(job):
        model, meta = job
        name = meta.get("display_name") or meta["brand"]
        try:
            r = chat(model, [{"role": "user", "content": PROMPT.format(url=meta["url"], name=name)}],
                     max_tokens=2000, temperature=0)
            return {"pair_id": meta["pair_id"], "model": model, "raw": r["text"], **parse(r["text"])}
        except Exception as e:
            return {"pair_id": meta["pair_id"], "model": model, "raw": f"ERROR {e}", "known": False,
                    "description": "", "valid": False}

    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(run, jobs))
    with open(PAIRS / "recognition.jsonl", "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    lines = ["# Recognition check", "",
             "Text-only question to each judge: do you know this site (name + URL), and what does it look like?",
             "A site a judge claims to know could be recognised from memory rather than judged on design.", "",
             "| model | pairs | valid answers | claims to know |", "|---|---|---|---|"]
    for model in args.models.split(","):
        rs = [r for r in results if r["model"] == model]
        lines.append(f"| {model} | {len(rs)} | {sum(r['valid'] for r in rs)} | {sum(r['known'] for r in rs)} |")
    known = sorted({r["pair_id"] for r in results if r["known"]})
    lines += ["", f"Pairs at least one judge claims to know ({len(known)}): "
              + (", ".join(f"`{p}`" for p in known) or "none"), "",
              "Use these as a robustness check: report judge accuracy with and without them.", ""]
    for r in results:
        if r["known"]:
            lines.append(f"- `{r['pair_id']}` ({r['model']}): {r['description']}")
    (PAIRS / "RECOGNITION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
