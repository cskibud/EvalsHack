"""Mark each pair kept / dropped with automatic surface checks plus manual overrides.

Rules (from HANDOFF.md, "Match the surface"):
  - both screenshots exist
  - original rendered (blank_fraction <= 0.4)
  - AI page length within 0.7-1.3x the original
Manual overrides live in qa_overrides.csv (pair_id,kept,reason) and win over the rules.

Usage: uv run scripts/qa.py
"""

from __future__ import annotations

import csv

from common import PAIRS, ROOT, read_json, write_json

OVERRIDES = ROOT / "qa_overrides.csv"


def main() -> None:
    overrides = {}
    if OVERRIDES.exists():
        with open(OVERRIDES, newline="", encoding="utf-8-sig") as f:
            overrides = {r["pair_id"]: r for r in csv.DictReader(f)}
    kept = 0
    for d in sorted(p for p in PAIRS.iterdir() if (p / "meta.json").exists()):
        meta = read_json(d / "meta.json")
        reasons = []
        if not (d / "original.png").exists() or not (d / "ai.png").exists():
            reasons.append("missing screenshot")
        if meta.get("original", {}).get("blank_fraction", 1) > 0.4:
            reasons.append("original mostly blank")
        ratio = meta.get("length_ratio")
        if ratio is None or not 0.7 <= ratio <= 1.3:
            reasons.append(f"length ratio {ratio}")
        ok = not reasons
        if d.name in overrides:
            ok = overrides[d.name]["kept"].strip().lower() in ("1", "true", "yes")
            reasons = [f"override: {overrides[d.name].get('reason', '')}"]
        meta["kept"] = ok
        meta["qa_notes"] = "; ".join(reasons)
        write_json(d / "meta.json", meta)
        kept += ok
        print(f"{'KEEP' if ok else 'drop'}  {d.name:28} {meta['qa_notes']}")
    print(f"{kept} kept")


if __name__ == "__main__":
    main()
