"""Shared helpers: paths, pair ids, page rendering."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
PAIRS = ROOT / "pairs"
VIEWPORT = {"width": 1440, "height": 900}
MAX_HEIGHT = 8000  # px; very long pages are cropped so both sides stay comparable


def pair_id_for(url: str) -> str:
    host = urlparse(url).netloc.lower().removeprefix("www.")
    path = urlparse(url).path.strip("/")
    slug = re.sub(r"[^a-z0-9]+", "-", f"{host}-{path}".lower()).strip("-")
    return slug[:60]


def brand_for(url: str) -> str:
    """Best-guess brand word from the domain, e.g. 'acmebakery' from acmebakery.com."""
    host = urlparse(url).netloc.lower().removeprefix("www.")
    return host.split(".")[0]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


# Scroll the page once so lazy-loaded images appear, then return to the top.
SCROLL_JS = """
async () => {
  const step = 350;
  for (let y = 0; y < document.documentElement.scrollHeight && y < 12000; y += step) {
    window.scrollTo(0, y);
    await new Promise(r => setTimeout(r, 250));
  }
  await new Promise(r => setTimeout(r, 1000));
  window.scrollTo(0, 0);
  await new Promise(r => setTimeout(r, 500));
}
"""

# Hide cookie banners, chat widgets, popups and fixed overlays: they are tells, not design.
# Also force scroll-reveal content visible, since a static screenshot never triggers it.
HIDE_OVERLAYS_JS = """
() => {
  const words = /cookie|consent|gdpr|chat-widget|intercom|drift|hubspot|newsletter|popup|modal|announcement/i;
  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    const id = (el.id || '') + ' ' + (el.className && el.className.toString ? el.className.toString() : '');
    const floating = s.position === 'fixed' || s.position === 'sticky';
    const consentText = /cookie|analytics|consent|privacy|accept all/i.test((el.innerText || '').slice(0, 400));
    if ((words.test(id) && (floating || s.position === 'absolute'))
        || (floating && consentText && el.getBoundingClientRect().height < 500)
        || el.getAttribute('role') === 'dialog' || el.tagName === 'DIALOG') {
      el.style.display = 'none';
    }
  }
}
"""

BLOCKED_RE = r"security verification|just a moment|verify you are human|access denied|attention required|are you a robot"


def screenshot_page(page, out_png: Path) -> dict:
    """Full-page screenshot at 1440 px wide, cropped to MAX_HEIGHT. Returns size info."""
    page.evaluate(SCROLL_JS)
    page.wait_for_timeout(1500)
    page.evaluate(HIDE_OVERLAYS_JS)
    height = page.evaluate("() => document.documentElement.scrollHeight")
    clip_h = min(height, MAX_HEIGHT)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(
        path=str(out_png),
        full_page=True,
        clip={"x": 0, "y": 0, "width": VIEWPORT["width"], "height": clip_h},
    )
    return {"page_height": height, "captured_height": clip_h, "blank_fraction": blank_fraction(out_png)}


def blank_fraction(png: Path) -> float:
    """Share of 20 px bands that are a single flat colour. High = capture failed to render content."""
    from PIL import Image, ImageStat

    im = Image.open(png).convert("L")
    w, h = im.size
    bands = [im.crop((0, y, w, min(y + 20, h))) for y in range(0, h, 20)]
    flat = sum(1 for b in bands if ImageStat.Stat(b).stddev[0] < 2.0)
    return round(flat / max(len(bands), 1), 2)
