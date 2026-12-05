"""Run judges on ready pairs and append trial records (contract 4) to results/raw/<model>.jsonl.

A trial = pair x variant x order x model. Each call sends page A's screenshot, then page B's, then
build_prompt(variant), at temperature 0. Finished trials are skipped, so a crashed run resumes.
API failures are logged to results/errors/<model>.jsonl and NOT recorded as trials, so they are
retried on the next run; only a reply the grader can't parse counts as malformed.

  uv run run_eval.py --models glm-5.4,qwen3.8-max-vl --pairs pilot --dry-run
  uv run run_eval.py --models glm-5.4,qwen3.8-max-vl --pairs pilot --workers 6
  uv run run_eval.py --mock --pairs all            # random answers, no key needed

--pairs: "pilot" (ids in pairs/pilot.txt if present, else the first 10 ready pairs by id),
"all" (every ready pair), or a comma-separated list of pair ids.
A pair is ready when original.png and ai.png exist and meta.json has "kept": true.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

from grader import VARIANTS, build_prompt, grade  # noqa: E402

PAIRS = ROOT / "pairs"
RAW = ROOT / "results" / "raw"
ERRORS = ROOT / "results" / "errors"
ORDERS = {"designer_first": "A", "ai_first": "B"}  # order -> side the designer page is on
PILOT_SIZE = 10
IMAGE_WIDTH = 720  # llm.image_data_url default
IMAGE_MAX_HEIGHT = 4000


# ---------------------------------------------------------------------------------------------- pairs

def is_ready(d: Path) -> bool:
    if not ((d / "original.png").exists() and (d / "ai.png").exists() and (d / "meta.json").exists()):
        return False
    try:
        return json.loads((d / "meta.json").read_text(encoding="utf-8")).get("kept") is True
    except ValueError:
        return False


def ready_pairs() -> list[str]:
    if not PAIRS.exists():
        return []
    return sorted(d.name for d in PAIRS.iterdir() if d.is_dir() and is_ready(d))


def select_pairs(spec: str) -> list[str]:
    ready = ready_pairs()
    if spec == "all":
        return ready
    if spec == "pilot":
        pilot_file = PAIRS / "pilot.txt"
        if pilot_file.exists():
            ids = [x.strip() for x in pilot_file.read_text().split() if x.strip()]
            missing = [i for i in ids if i not in ready]
            if missing:
                print(f"warning: pilot pairs not ready, skipped: {', '.join(missing)}")
            return [i for i in ids if i in ready]
        return ready[:PILOT_SIZE]
    ids = [x.strip() for x in spec.split(",") if x.strip()]
    not_ready = [i for i in ids if i not in ready]
    if not_ready:
        print(f"warning: not ready, skipped: {', '.join(not_ready)}")
    return [i for i in ids if i in ready]


# ---------------------------------------------------------------------------------------------- trials

def safe_name(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", model)


def trial_key(r: dict) -> tuple:
    return (r["pair_id"], r["model"], r["variant"], r["order"])


def done_keys(model: str) -> set[tuple]:
    f = RAW / f"{safe_name(model)}.jsonl"
    keys = set()
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                keys.add(trial_key(json.loads(line)))
            except (ValueError, KeyError):
                continue
    return keys


def plan_trials(models: list[str], variants: list[str], pair_ids: list[str]) -> list[dict]:
    todo = []
    for m in models:
        done = done_keys(m)
        for pid in pair_ids:
            for v in variants:
                for order, side in ORDERS.items():
                    t = {"pair_id": pid, "model": m, "variant": v, "order": order, "designer_side": side}
                    if trial_key(t) not in done:
                        todo.append(t)
    return todo


def images_for(t: dict) -> tuple[Path, Path]:
    d = PAIRS / t["pair_id"]
    designer, ai = d / "original.png", d / "ai.png"
    return (designer, ai) if t["designer_side"] == "A" else (ai, designer)


def build_messages(t: dict) -> list[dict]:
    from llm import image_data_url

    a, b = images_for(t)
    return [{"role": "user", "content": [
        {"type": "text", "text": "Page A:"},
        {"type": "image_url", "image_url": {"url": image_data_url(a)}},
        {"type": "text", "text": "Page B:"},
        {"type": "image_url", "image_url": {"url": image_data_url(b)}},
        {"type": "text", "text": build_prompt(t["variant"])},
    ]}]


# ---------------------------------------------------------------------------------------------- mock

def mock_chat(t: dict) -> dict:
    """Deterministic random answers that exercise every metric: ~65% correct, a lean towards A,
    ~5% malformed, some fenced or <think>-prefixed replies."""
    rng = random.Random("|".join(trial_key(t)))
    roll = rng.random()
    if roll < 0.05:
        text = "I think the first page looks more professional overall."
    else:
        skill = 0.70 if t["model"].endswith("a") else 0.55
        choice = t["designer_side"] if rng.random() < skill else ("B" if t["designer_side"] == "A" else "A")
        if rng.random() < 0.15:
            choice = "A"  # position bias
        body = json.dumps({"choice": choice if rng.random() > 0.1 else choice.lower(),
                           "confidence": round(rng.uniform(0.5, 0.95), 2),
                           "reasons": [rng.choice(["generic three-card row", "default font pairing",
                                                   "deliberate type scale", "stock hero layout",
                                                   "considered whitespace"])]})
        text = rng.choice([body, f"```json\n{body}\n```", f"<think>Comparing layouts...</think>\n{body}"])
    return {"text": text, "usage": {"prompt_tokens": 0, "completion_tokens": 0}, "model": t["model"]}


# ---------------------------------------------------------------------------------------------- run

_lock = threading.Lock()


def append(path: Path, rec: dict) -> None:
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def run_trial(t: dict, mock: bool, max_tokens: int) -> tuple[bool, str]:
    t0 = time.time()
    try:
        if mock:
            resp = mock_chat(t)
        else:
            from llm import chat
            resp = chat(t["model"], build_messages(t), max_tokens=max_tokens, temperature=0.0)
    except Exception as e:  # noqa: BLE001 - API failure: log it, retry on the next run
        append(ERRORS / f"{safe_name(t['model'])}.jsonl",
               {**t, "error": f"{type(e).__name__}: {str(e)[:500]}", "ts": now()})
        return False, f"{type(e).__name__}"
    g = grade(resp["text"], t["designer_side"])
    rec = {"pair_id": t["pair_id"], "model": t["model"], "variant": t["variant"], "order": t["order"],
           "designer_side": t["designer_side"], "raw": resp["text"], **g,
           "usage": resp.get("usage") or {}, "api_model": resp.get("model"),
           "latency_s": round(time.time() - t0, 2), "mock": mock, "ts": now()}
    append(RAW / f"{safe_name(t['model'])}.jsonl", rec)
    return True, "ok" if g["valid"] else "malformed"


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def estimate_tokens(trials: list[dict], max_tokens: int) -> dict:
    """Rough input estimate: ~1 token per 28x28 px patch of each downscaled image (Qwen/GLM-style
    vision encoders; other providers differ) plus ~150 prompt tokens. Output: ~150 typical."""
    from PIL import Image

    cache: dict[Path, int] = {}

    def img_tokens(p: Path) -> int:
        if p not in cache:
            w, h = Image.open(p).size
            sh = min(h * IMAGE_WIDTH / w, IMAGE_MAX_HEIGHT)
            cache[p] = math.ceil(IMAGE_WIDTH / 28) * math.ceil(sh / 28)
        return cache[p]

    inp = sum(img_tokens(a) + img_tokens(b) + 150 for a, b in (images_for(t) for t in trials))
    return {"input_tokens": inp, "output_tokens_typical": 150 * len(trials),
            "output_tokens_max": max_tokens * len(trials)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", help="comma-separated names from models.json (default with --mock: mock-a,mock-b)")
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--pairs", default="pilot", help="pilot | all | id1,id2,...")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--max-tokens", type=int, default=8192,
                    help="reasoning judges think first; 2048 cut off 10%% of pilot replies")
    ap.add_argument("--dry-run", action="store_true", help="print the number of calls and a token estimate")
    ap.add_argument("--mock", action="store_true", help="random JSON answers instead of model calls")
    a = ap.parse_args()

    models = [m.strip() for m in (a.models or ("mock-a,mock-b" if a.mock else "")).split(",") if m.strip()]
    if not models:
        ap.error("--models is required (or use --mock)")
    variants = [v.strip() for v in a.variants.split(",") if v.strip()]
    bad = [v for v in variants if v not in VARIANTS]
    if bad:
        ap.error(f"unknown variant(s): {bad}")
    if not a.mock and not a.dry_run:
        import os

        from llm import MODELS_FILE, model_config
        if not MODELS_FILE.exists():
            sys.exit(f"{MODELS_FILE.name} not found: Stream A writes it once the Modal Model APIs are live "
                     "(use --mock or --dry-run until then)")
        for m in models:
            try:
                cfg = model_config(m)  # fail fast on a name missing from models.json
            except KeyError as e:
                sys.exit(str(e).strip("'\""))
            if not os.environ.get(cfg.get("key_env", "MODAL_MODEL_KEY")):
                sys.exit(f"set {cfg.get('key_env', 'MODAL_MODEL_KEY')} in the environment (ask Robert in a DM)")
            if cfg.get("vision") is False:
                sys.exit(f"{m} is marked vision: false in models.json; judges must accept images")

    pair_ids = select_pairs(a.pairs)
    trials = plan_trials(models, variants, pair_ids)
    per_model = {m: sum(t["model"] == m for t in trials) for m in models}
    print(f"{len(pair_ids)} pairs x {len(variants)} variants x {len(ORDERS)} orders x {len(models)} models"
          f" -> {len(trials)} calls to make ({', '.join(f'{m}: {n}' for m, n in per_model.items())})")
    if a.dry_run:
        if trials:
            est = estimate_tokens(trials, a.max_tokens)
            print(f"estimated tokens: ~{est['input_tokens']:,} input, ~{est['output_tokens_typical']:,} output"
                  f" (at most {est['output_tokens_max']:,} if every reply hits --max-tokens)")
        return 0
    if not trials:
        print("nothing to do")
        return 0

    counts = {"ok": 0, "malformed": 0, "error": 0}
    with ThreadPoolExecutor(max_workers=max(1, a.workers)) as ex:
        futs = [ex.submit(run_trial, t, a.mock, a.max_tokens) for t in trials]
        for i, f in enumerate(as_completed(futs), 1):
            ok, status = f.result()
            counts[status if ok else "error"] += 1
            if i % 20 == 0 or i == len(futs):
                print(f"  {i}/{len(futs)}  ok={counts['ok']} malformed={counts['malformed']} api_errors={counts['error']}")
    if counts["error"]:
        print(f"{counts['error']} API errors logged in {ERRORS}/ ; rerun the same command to retry them")
    return 0


if __name__ == "__main__":
    sys.exit(main())
