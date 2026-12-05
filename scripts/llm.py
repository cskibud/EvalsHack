"""Minimal OpenAI-compatible chat client (Modal Model APIs, OpenAI, OpenRouter, ...).

Models are named in models.json at the repo root:
  {"glm-5.4": {"base_url": "https://.../v1", "model": "zai/GLM-5.4", "key_env": "MODAL_MODEL_KEY"}}
The API key is read from the environment variable named by key_env; it is never stored.
"""

from __future__ import annotations

import base64
import io
import os
import time
from pathlib import Path

import httpx
from PIL import Image

from common import ROOT, read_json

MODELS_FILE = ROOT / "models.json"


def model_config(name: str) -> dict:
    cfg = read_json(MODELS_FILE)
    if name not in cfg:
        raise KeyError(f"{name} not in models.json ({', '.join(cfg)})")
    return cfg[name]


def image_data_url(png: Path, width: int = 720, max_height: int = 4000) -> str:
    """Downscale a 1440 px screenshot to `width` and JPEG-encode it, so requests stay small."""
    im = Image.open(png).convert("RGB")
    scale = width / im.width
    im = im.resize((width, int(im.height * scale)))
    im = im.crop((0, 0, width, min(im.height, max_height)))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def chat(model_name: str, messages: list, max_tokens: int = 1024, temperature: float = 0.0,
         retries: int = 3, timeout: float = 300) -> dict:
    """Return {"text", "usage", "model"}; raises after `retries` failures."""
    cfg = model_config(model_name)
    key = os.environ.get(cfg.get("key_env", "MODAL_MODEL_KEY"), "")
    if not key:
        raise RuntimeError(f"set {cfg.get('key_env', 'MODAL_MODEL_KEY')} in the environment")
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    body = {"model": cfg["model"], "messages": messages, "max_tokens": max_tokens,
            "temperature": temperature, **cfg.get("extra_body", {})}
    last = None
    for attempt in range(retries):
        try:
            r = httpx.post(url, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=timeout)
            if r.status_code >= 500 or r.status_code == 429:
                raise httpx.HTTPStatusError(f"{r.status_code}: {r.text[:300]}", request=r.request, response=r)
            r.raise_for_status()
            data = r.json()
            return {"text": data["choices"][0]["message"].get("content") or "",
                    "usage": data.get("usage", {}), "model": cfg["model"]}
        except (httpx.HTTPError, KeyError) as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"{model_name}: {last}")
