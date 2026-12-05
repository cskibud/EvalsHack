"""Valkyrie agent: one OpenAI-compatible vision call per task, same message as run_eval.py.

  python3 run_agent.py PROBLEM_STATEMENT --model glm-5.4 [--base-url URL] [--max-tokens N] [--temperature T]

Reads the instruction (prompt = text before the "---" footer) and A.jpg / B.jpg from the working
directory, and writes the model's reply to ./answer.txt and /logs/agent/answer.txt (plus
response.json with usage). The key comes from the env var named by models.json key_env
(default MODAL_MODEL_KEY). Stdlib only, so install_cmd is empty.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOGS = Path("/logs/agent")


def resolve(model: str, base_url: str) -> tuple[str, str, str, dict]:
    cfg = {}
    models_file = HERE / "models.json"
    if models_file.exists():
        cfg = json.loads(models_file.read_text(encoding="utf-8")).get(model, {})
    url = base_url or cfg.get("base_url", "")
    if not url:
        sys.exit(f"no base URL for model {model!r}: add it to models.json or pass --base-url")
    return url, cfg.get("model", model), cfg.get("key_env", "MODAL_MODEL_KEY"), cfg.get("extra_body", {})


def data_url(path: Path) -> str:
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def find_image(stem: str) -> Path:
    for ext in (".jpg", ".jpeg", ".png"):
        if Path(stem + ext).exists():
            return Path(stem + ext)
    sys.exit(f"{stem}.jpg not found in {Path.cwd()}")


def call(url: str, key: str, body: dict, retries: int = 4, timeout: float = 300) -> dict:
    req_body = json.dumps(body).encode()
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url.rstrip("/") + "/chat/completions", data=req_body, method="POST",
                                     headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read()[:300]!r}"
            if e.code < 500 and e.code != 429:
                break
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            last = f"{type(e).__name__}: {e}"
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(last)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("problem_statement_path", type=Path)
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", default="")
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--temperature", type=float, default=0.0)
    a = ap.parse_args()

    instruction = a.problem_statement_path.read_text(encoding="utf-8")
    prompt = instruction.split("\n---\n", 1)[0].strip()
    url, model_id, key_env, extra = resolve(a.model, a.base_url.strip())
    key = os.environ.get(key_env, "")
    if not key:
        sys.exit(f"set {key_env}")
    messages = [{"role": "user", "content": [
        {"type": "text", "text": "Page A:"},
        {"type": "image_url", "image_url": {"url": data_url(find_image("A"))}},
        {"type": "text", "text": "Page B:"},
        {"type": "image_url", "image_url": {"url": data_url(find_image("B"))}},
        {"type": "text", "text": prompt},
    ]}]
    body = {"model": model_id, "messages": messages, "max_tokens": a.max_tokens,
            "temperature": a.temperature, **extra}
    t0 = time.time()
    data = call(url, key, body)
    text = data["choices"][0]["message"].get("content") or ""
    LOGS.mkdir(parents=True, exist_ok=True)
    for p in (Path("answer.txt"), LOGS / "answer.txt"):
        p.write_text(text, encoding="utf-8")
    (LOGS / "response.json").write_text(json.dumps({
        "model": a.model, "api_model": model_id, "text": text, "usage": data.get("usage", {}),
        "latency_s": round(time.time() - t0, 2)}, indent=2), encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
