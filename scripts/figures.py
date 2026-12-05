"""Example figures for the write-up and video.

  figures/pair_<id>.png   designer page vs AI page, labelled, top of each page
  figures/grid.png        12 kept pairs as small labelled thumbnails
  figures/hero.png        3 pairs side by side, for a title slide

Usage: uv run scripts/figures.py [--pairs id1,id2,...]
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from common import PAIRS, ROOT, read_json

OUT = ROOT / "figures"
DEFAULT_PAIRS = ["kometatype-com", "unionboulangerie-com-en", "oldtomcapital-com", "netcraft-solutions",
                 "odysseeclinic-com-au", "teriksandersstudio-com"]
INK, PAPER, DESIGNER, AI = (20, 20, 20), (250, 249, 246), (30, 110, 60), (170, 60, 40)


def font(size: int, bold: bool = False):
    for name in (["arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold else ["arial.ttf", "DejaVuSans.ttf"]):
        for base in (Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype/dejavu"), Path("/Library/Fonts")):
            if (base / name).exists():
                return ImageFont.truetype(str(base / name), size)
    return ImageFont.load_default()


def top_crop(png: Path, width: int, height: int) -> Image.Image:
    im = Image.open(png).convert("RGB")
    im = im.resize((width, int(im.height * width / im.width)))
    return im.crop((0, 0, width, min(height, im.height)))


def framed(im: Image.Image, label: str, colour) -> Image.Image:
    pad, bar = 2, 44
    out = Image.new("RGB", (im.width + 2 * pad, im.height + bar + pad), colour)
    out.paste(im, (pad, bar))
    ImageDraw.Draw(out).text((14, 9), label, fill="white", font=font(24, bold=True))
    return out


def pair_figure(pid: str, width: int = 640, height: int = 1100) -> Image.Image:
    d = PAIRS / pid
    meta = read_json(d / "meta.json")
    a = framed(top_crop(d / "original.png", width, height), "Designer-made", DESIGNER)
    b = framed(top_crop(d / "ai.png", width, height), f"AI recreation ({meta.get('ai', {}).get('generator', 'AI')})", AI)
    gap, head = 30, 70
    h = max(a.height, b.height)
    canvas = Image.new("RGB", (a.width + b.width + gap * 3, h + head + gap), PAPER)
    ImageDraw.Draw(canvas).text((gap, 20), f"{meta.get('display_name') or pid}  ·  {meta.get('page_type', '')}  ·  same text, same images",
                                fill=INK, font=font(26))
    canvas.paste(a, (gap, head))
    canvas.paste(b, (gap * 2 + a.width, head))
    return canvas


def grid(ids: list[str], cols: int = 4, tw: int = 260, th: int = 420) -> Image.Image:
    cell_w, cell_h, gap = tw * 2 + 12, th + 70, 26
    rows = (len(ids) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * cell_w + (cols + 1) * gap, rows * cell_h + (rows + 1) * gap + 60), PAPER)
    dr = ImageDraw.Draw(canvas)
    dr.text((gap, 18), "Designer page (green)  vs  AI recreation from the same content (red)", fill=INK, font=font(28, True))
    for i, pid in enumerate(ids):
        x = gap + (i % cols) * (cell_w + gap)
        y = 60 + gap + (i // cols) * (cell_h + gap)
        meta = read_json(PAIRS / pid / "meta.json")
        dr.text((x, y), (meta.get("display_name") or pid)[:34], fill=INK, font=font(20))
        a = top_crop(PAIRS / pid / "original.png", tw, th)
        b = top_crop(PAIRS / pid / "ai.png", tw, th)
        dr.rectangle((x - 3, y + 33, x + tw + 2, y + 36 + th + 2), outline=DESIGNER, width=4)
        dr.rectangle((x + tw + 9, y + 33, x + 2 * tw + 14, y + 36 + th + 2), outline=AI, width=4)
        canvas.paste(a, (x, y + 36))
        canvas.paste(b, (x + tw + 12, y + 36))
    return canvas


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default=",".join(DEFAULT_PAIRS))
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    chosen = [p for p in args.pairs.split(",") if (PAIRS / p / "ai.png").exists()]
    for pid in chosen:
        pair_figure(pid).save(OUT / f"pair_{pid}.png", optimize=True)
        print(f"figures/pair_{pid}.png")
    hero = [pair_figure(p, 420, 760) for p in chosen[:3]]
    canvas = Image.new("RGB", (sum(h.width for h in hero), max(h.height for h in hero)), PAPER)
    x = 0
    for h in hero:
        canvas.paste(h, (x, 0))
        x += h.width
    canvas.save(OUT / "hero.png", optimize=True)
    kept = sorted(d.name for d in PAIRS.iterdir() if (d / "meta.json").exists() and read_json(d / "meta.json").get("kept"))
    pick = (chosen + [k for k in kept if k not in chosen])[:12]
    grid(pick).save(OUT / "grid.png", optimize=True)
    print("figures/hero.png\nfigures/grid.png")


if __name__ == "__main__":
    main()
