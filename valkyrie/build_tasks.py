"""Turn each kept pair into 4 Valkyrie/Harbor task folders (variant x order).

  uv run valkyrie/build_tasks.py --pairs pilot              # -> valkyrie/tasks/
  uv run valkyrie/build_tasks.py --pairs all --out valkyrie/tasks-all
  valk dataset push design-perception/pilot ./valkyrie/tasks

Each task folder:
  task.toml            workdir /app, metadata (pair, variant, order)
  instruction.md       grader.build_prompt(variant), then a "---" footer naming the files
  environment/         Dockerfile (python:3.12-slim pinned, WORKDIR /app) that copies in
                       A.jpg and B.jpg: the screenshots, encoded exactly as run_eval.py sends them
                       (llm.image_data_url: 720 px wide, cropped to 4000 px, JPEG q82).
                       (The CLI drops a task's workdir/ folder on push, so the images go in the image.)
  tests/               test.sh -> verify.py + grader.py + answer_key.json (hidden from the agent;
                       Harbor copies tests/ in only for grading)
plus metric.py at the dataset root (accuracy, malformed rate, position bias, designer-pick rate).

--pairs: "pilot" (pairs/pilot.txt if present, else the first 10 ready pairs by id, as run_eval.py),
"all", or comma-separated pair ids. A pair is ready when both PNGs exist and meta.kept is true.

Check a task's grader locally (no Valkyrie), with a fake answer:
  t=valkyrie/tasks/<task>; docker build -t dpe $t/environment && docker run --rm -v $PWD/$t/tests:/tests dpe \
    sh -c 'echo "{\"choice\": \"A\", \"confidence\": 0.7}" > answer.txt && /tests/test.sh && cat /logs/verifier/reward.json'
"""

from __future__ import annotations

import argparse
import base64
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "scripts"))

from grader import VARIANTS, build_prompt  # noqa: E402  (valkyrie/grader.py, copy of Stream B's)

IMAGE = "docker.io/library/python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"
ORDERS = {"designer_first": "A", "ai_first": "B"}  # order -> side the designer page is on
PILOT_SIZE = 10
FOOTER = (
    "\n\n---\n"
    "Files in your working directory: A.jpg is page A, B.jpg is page B.\n"
    "Write your reply (the JSON object) to answer.txt in your working directory.\n"
)
DOCKERFILE = f"FROM {IMAGE}\nWORKDIR /app\nCOPY A.jpg B.jpg /app/\n"
TEST_SH = "#!/bin/sh\nset -eu\nexec python3 /tests/verify.py\n"


def is_ready(d: Path) -> bool:
    try:
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return meta.get("kept") is True and (d / "original.png").exists() and (d / "ai.png").exists()


def select_pairs(pairs_dir: Path, spec: str) -> list[str]:
    ready = sorted(d.name for d in pairs_dir.iterdir() if d.is_dir() and is_ready(d)) if pairs_dir.exists() else []
    if spec == "all":
        return ready
    if spec == "pilot":
        f = pairs_dir / "pilot.txt"
        if f.exists():
            return [i for i in f.read_text().split() if i in ready]
        return ready[:PILOT_SIZE]
    ids = [x.strip() for x in spec.split(",") if x.strip()]
    missing = [i for i in ids if i not in ready]
    if missing:
        print(f"warning: not ready, skipped: {', '.join(missing)}", file=sys.stderr)
    return [i for i in ids if i in ready]


def jpeg_bytes(png: Path) -> bytes:
    from llm import image_data_url  # same encoding as the local runner

    return base64.b64decode(image_data_url(png).split(",", 1)[1])


def task_toml(task_id: str, meta: dict, variant: str, order: str) -> str:
    return f'''schema_version = "1.3"

[task]
name = "design-perception/{task_id.lower()}"

[metadata]
pair_id = "{meta["pair_id"]}"
page_type = "{meta.get("page_type", "")}"
variant = "{variant}"
order = "{order}"

[agent]
timeout_sec = 600.0

[environment]
workdir = "/app"
cpus = 1
memory_mb = 1024

[verifier]
timeout_sec = 120.0
'''


def build(pairs_dir: Path, out: Path, pair_ids: list[str], variants: list[str]) -> list[str]:
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    ids = []
    for pid in pair_ids:
        d = pairs_dir / pid
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        meta.setdefault("pair_id", pid)
        designer, ai = jpeg_bytes(d / "original.png"), jpeg_bytes(d / "ai.png")
        for variant in variants:
            for order, side in ORDERS.items():
                task_id = f"{pid}.{variant}.{order}"
                t = out / task_id
                (t / "environment").mkdir(parents=True)
                (t / "tests").mkdir()
                a, b = (designer, ai) if side == "A" else (ai, designer)
                (t / "environment" / "A.jpg").write_bytes(a)
                (t / "environment" / "B.jpg").write_bytes(b)
                (t / "environment" / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8")
                (t / "instruction.md").write_text(build_prompt(variant) + FOOTER, encoding="utf-8")
                (t / "task.toml").write_text(task_toml(task_id, meta, variant, order), encoding="utf-8")
                key = {"pair_id": pid, "variant": variant, "order": order, "designer_side": side}
                (t / "tests" / "answer_key.json").write_text(json.dumps(key) + "\n", encoding="utf-8")
                shutil.copy(HERE / "grader.py", t / "tests" / "grader.py")
                shutil.copy(HERE / "verify.py", t / "tests" / "verify.py")
                sh = t / "tests" / "test.sh"
                sh.write_text(TEST_SH, encoding="utf-8")
                sh.chmod(0o755)
                ids.append(task_id)
    shutil.copy(HERE / "metric.py", out / "metric.py")
    return ids


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pairs-dir", type=Path, default=ROOT / "pairs")
    ap.add_argument("--pairs", default="pilot", help="pilot | all | id1,id2,...")
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--out", type=Path, default=HERE / "tasks")
    a = ap.parse_args()
    variants = [v.strip() for v in a.variants.split(",") if v.strip()]
    bad = [v for v in variants if v not in VARIANTS]
    if bad:
        sys.exit(f"unknown variants: {bad}")
    pair_ids = select_pairs(a.pairs_dir, a.pairs)
    if not pair_ids:
        sys.exit(f"no ready pairs in {a.pairs_dir} for --pairs {a.pairs}")
    ids = build(a.pairs_dir, a.out, pair_ids, variants)
    size = sum(f.stat().st_size for f in a.out.rglob("*") if f.is_file())
    print(f"{len(ids)} tasks from {len(pair_ids)} pairs -> {a.out} ({size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
