"""Re-capture the designer page and re-render the AI page for existing pairs, without
regenerating. Use after changing capture/render settings (e.g. brand handling).

Usage: uv run scripts/recapture.py [--kept-only] [--workers 8]
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor

import capture
import qa
import render
from common import PAIRS, read_json


def redo(pid: str) -> str:
    meta = read_json(PAIRS / pid / "meta.json")
    capture.capture(meta["url"], meta.get("page_type", ""), meta.get("brand"))
    meta = render.render(pid)
    return f"ok    {pid:28} name={meta.get('display_name')!r} ratio={meta.get('length_ratio')}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kept-only", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    ids = []
    for d in sorted(PAIRS.iterdir()):
        if not (d / "ai.html").exists():
            continue
        meta = read_json(d / "meta.json")
        if args.kept_only and not meta.get("kept"):
            continue
        if "display_name" in meta:  # already recaptured with the current settings
            continue
        ids.append(d.name)

    def run(pid):
        try:
            return redo(pid)
        except Exception as e:
            return f"FAIL  {pid}: {type(e).__name__}: {str(e)[:150]}"

    with ThreadPoolExecutor(args.workers) as ex:
        for line in ex.map(run, ids):
            print(line, flush=True)
    import sys
    sys.argv = sys.argv[:1]
    qa.main()


if __name__ == "__main__":
    main()
