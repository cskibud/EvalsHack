"""Turn a Valkyrie run into trial records (contract 4) so analyze.py can read it.

  uv run valkyrie/export_run.py RUN_ID [RUN_ID ...]     # download + append to results/raw/<model>.jsonl

Each run is downloaded to valkyrie/runs/<run_id>/ (skipped if already there). For every task the
verdict written by tests/verify.py is joined with the agent's response.json (raw text, usage).
Trials already in the jsonl (same pair, variant, order) are skipped, like run_eval.py.
Runs on the valk CLI; log in first with `valk auth login`.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "valkyrie" / "runs"
RAW = ROOT / "results" / "raw"


def download(run_id: str) -> Path:
    out = RUNS / run_id
    if not out.exists():
        subprocess.run(["valk", "run", "download", run_id, "--output", str(out)], check=True)
    return out


def model_of(run_dir: Path) -> str:
    for f in run_dir.glob("*.json"):
        try:
            return json.loads(f.read_text(encoding="utf-8"))["benchmark_arguments"]["contract"]["model"]
        except (KeyError, ValueError, TypeError):
            continue
    sys.exit(f"no run summary json with the model name in {run_dir}")


def read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def export(run_id: str) -> None:
    run_dir = download(run_id)
    model = model_of(run_dir)
    out = RAW / f"{model}.jsonl"
    seen = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                seen.add((r["pair_id"], r["variant"], r["order"]))
    RAW.mkdir(parents=True, exist_ok=True)
    added = missing = 0
    with open(out, "a", encoding="utf-8") as f:
        for task in sorted(d for d in run_dir.iterdir() if d.is_dir()):
            v = read(task / "verifier_output" / "verifier" / "verdict.json")
            if not v:
                missing += 1
                continue
            if (v["pair_id"], v["variant"], v["order"]) in seen:
                continue
            resp = read(task / "artifacts" / "response.json") or read(task / "agent_output" / "logs" / "agent" / "response.json")
            rec = {k: v.get(k) for k in ("pair_id", "variant", "order", "designer_side")}
            rec |= {"model": model, "raw": resp.get("text", v.get("raw", "")),
                    **{k: v.get(k) for k in ("valid", "correct", "choice", "confidence")},
                    "reasons": v.get("reasons") or [], "usage": resp.get("usage", {}),
                    "ts": datetime.now(timezone.utc).isoformat(), "valkyrie_run": run_id}
            f.write(json.dumps(rec) + "\n")
            added += 1
    print(f"{run_id}: {model}, {added} trials added to {out.relative_to(ROOT)}"
          + (f", {missing} tasks without a verdict (errored; retry with `valk run retry {run_id}`)" if missing else ""))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_ids", nargs="+")
    for run_id in ap.parse_args().run_ids:
        export(run_id)


if __name__ == "__main__":
    main()
