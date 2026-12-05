"""Build a static review page: every pair with its answer key and what each judge picked and why.

CONTAINS THE ANSWERS. Labelers must not open it before they finish blind labelling.

  uv run review.py                        # results/raw/*.jsonl -> results/review/index.html
  uv run review.py --raw other/raw --out other/review

For each pair: the designer page and the AI page side by side (downscaled JPEGs, scrollable),
the designer-rated tier if labels.csv exists, and one row per judge x question x order with the
judge's pick (designer page or AI page), confidence and reasons. Pairs are sorted with the most
wrong answers first; buttons filter to pairs a judge got wrong.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from analyze import load_tiers, load_trials  # noqa: E402

THUMB_W = 560
THUMB_MAX_H = 3400
QUESTION = {"origin": "Origin", "ship": "Ship"}
ORDER = {"A": "designer = A", "B": "designer = B"}


def thumb(src: Path, dst: Path) -> None:
    from PIL import Image

    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return
    im = Image.open(src).convert("RGB")
    im = im.resize((THUMB_W, round(im.height * THUMB_W / im.width)))
    im = im.crop((0, 0, THUMB_W, min(im.height, THUMB_MAX_H)))
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, "JPEG", quality=80, optimize=True)


def esc(x) -> str:
    return html.escape(str(x if x is not None else ""))


def verdict(t: dict) -> tuple[str, str]:
    if not t["valid"]:
        return "bad", "No valid answer"
    return ("ok", "Designer page") if t["correct"] else ("wrong", "AI page")


CSS = """
:root{--ink:#191919;--ink2:#5f5f5f;--line:#e4e4e4;--bg:#fafafa;--card:#fff;--ok:#0a7a2f;--okbg:#e8f5ec;
--bad:#b42318;--badbg:#fdecea;--warn:#8a5a00;--warnbg:#fdf3dc;--accent:#257de0}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;color:var(--ink);background:var(--bg)}
header{background:var(--card);border-bottom:1px solid var(--line);padding:12px 24px}
h1{font-size:18px;margin:0 0 4px}.sub{color:var(--ink2);font-size:13px}
.spoiler{background:var(--warnbg);color:var(--warn);padding:8px 24px;font-size:13px;border-bottom:1px solid #f0dfb0}
.controls{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;align-items:center}
.controls button{border:1px solid var(--line);background:var(--card);border-radius:6px;padding:5px 10px;cursor:pointer;font:inherit;font-size:13px}
.controls button[aria-pressed=true]{background:var(--ink);color:#fff;border-color:var(--ink)}
.controls input{border:1px solid var(--line);border-radius:6px;padding:5px 10px;font:inherit;font-size:13px;width:220px}
.stats{display:flex;gap:16px;flex-wrap:wrap;margin-top:10px}
.stat{border:1px solid var(--line);border-radius:8px;padding:6px 10px;background:var(--card);font-size:13px}
.stat b{font-variant-numeric:tabular-nums}
main{padding:20px 24px;display:flex;flex-direction:column;gap:22px;max-width:1500px;margin:0 auto}
.pair{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}
.pair h2{font-size:16px;margin:0}.meta{color:var(--ink2);font-size:13px;margin:2px 0 12px}
.meta a{color:var(--accent)}
.tag{display:inline-block;border-radius:999px;padding:1px 8px;font-size:12px;margin-left:6px;border:1px solid var(--line);color:var(--ink2)}
.grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(440px,1.35fr);gap:14px;align-items:start}
.shot{border:1px solid var(--line);border-radius:8px;overflow:hidden}
.shot .lab{font-size:12px;font-weight:600;padding:6px 10px;border-bottom:1px solid var(--line);background:#f4f4f4}
.shot .scroll{height:520px;overflow-y:auto}.shot img{width:100%;display:block}
table{border-collapse:collapse;width:100%;font-size:13px}
th{text-align:left;font-weight:600;color:var(--ink2);font-size:12px;padding:4px 6px;border-bottom:1px solid var(--line)}
td{padding:6px;border-bottom:1px solid var(--line);vertical-align:top}td:nth-child(-n+4){white-space:nowrap}
.legend{color:var(--ink2);font-size:12px;margin-top:6px}
.pill{display:inline-block;border-radius:4px;padding:1px 6px;font-weight:600;font-size:12px;white-space:nowrap}
.pill.ok{background:var(--okbg);color:var(--ok)}.pill.wrong{background:var(--badbg);color:var(--bad)}
.pill.bad{background:#eee;color:var(--ink2)}
.reasons{color:var(--ink2);font-size:12px;margin:3px 0 0;padding-left:16px}
.score{font-variant-numeric:tabular-nums}
.hidden{display:none}
@media (max-width:1100px){.grid{grid-template-columns:1fr 1fr}.answers{grid-column:1/-1}}
"""

JS = """
const pairs=[...document.querySelectorAll('.pair')];
let mode='all', q='';
function apply(){pairs.forEach(p=>{
  const wrong=p.dataset.wrong.split(' ').filter(Boolean);
  const okMode = mode==='all' || (mode==='anywrong' ? wrong.length>0 : wrong.includes(mode));
  const okQ = !q || p.dataset.search.includes(q);
  p.classList.toggle('hidden', !(okMode && okQ));});
  document.getElementById('shown').textContent=pairs.filter(p=>!p.classList.contains('hidden')).length;}
document.querySelectorAll('[data-mode]').forEach(b=>b.addEventListener('click',()=>{
  mode=b.dataset.mode;document.querySelectorAll('[data-mode]').forEach(x=>x.setAttribute('aria-pressed',x===b));apply();}));
document.getElementById('q').addEventListener('input',e=>{q=e.target.value.toLowerCase();apply();});
apply();
"""


def build(raw: Path, out: Path, labels: Path, pairs_dir: Path, include_mock: bool,
          name: str = "index.html", back: str = "") -> Path:
    trials = load_trials(raw, include_mock)
    if not trials:
        sys.exit(f"no trials in {raw}")
    tiers = load_tiers(labels)
    by_pair = defaultdict(list)
    for t in trials:
        by_pair[t["pair_id"]].append(t)
    models = sorted({t["model"] for t in trials})

    def wrong_models(ts):
        return sorted({t["model"] for t in ts if not t["correct"]})

    order = sorted(by_pair, key=lambda p: (-sum(not t["correct"] for t in by_pair[p]), p))
    blocks = []
    for pid in order:
        ts = by_pair[pid]
        d = pairs_dir / pid
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8")) if (d / "meta.json").exists() else {}
        imgs = {}
        for kind in ("original", "ai"):
            src = d / f"{kind}.png"
            if src.exists():
                thumb(src, out / "img" / f"{pid}-{kind}.jpg")
                imgs[kind] = f"img/{pid}-{kind}.jpg"
        rows = []
        for t in sorted(ts, key=lambda t: (t["model"], t["variant"] != "origin", t["designer_side"])):
            cls, label = verdict(t)
            conf = f"{t['confidence']:.2f}" if t.get("confidence") is not None else "–"
            reasons = "".join(f"<li>{esc(r)}</li>" for r in (t.get("reasons") or [])[:4])
            raw_note = "" if t["valid"] else f"<div class='reasons'>raw reply: {esc((t.get('raw') or '(empty)')[:200])}</div>"
            rows.append(f"<tr><td>{esc(t['model'])}</td><td>{esc(QUESTION.get(t['variant'], t['variant']))}"
                        f"<div class='sub'>{esc(ORDER[t['designer_side']])}</div></td>"
                        f"<td><span class='pill {cls}'>{label}</span></td><td class='score'>{conf}</td>"
                        f"<td>{'<ul class=reasons>' + reasons + '</ul>' if reasons else ''}{raw_note}</td></tr>")
        n_ok = sum(t["correct"] for t in ts)
        tier = tiers.get(pid)
        tags = "".join(f"<span class='tag'>{esc(x)}</span>" for x in
                       [meta.get("page_type"), f"designer-rated: {tier}" if tier else None] if x)
        url = meta.get("url", "")
        shots = "".join(
            f"<div class='shot'><div class='lab'>{lab}</div><div class='scroll'>"
            + (f"<img loading='lazy' src='{imgs[k]}' alt='{lab} screenshot'>" if k in imgs else "<p>missing</p>")
            + "</div></div>"
            for k, lab in (("original", "Designer page (correct answer)"), ("ai", "AI recreation")))
        search = " ".join([pid, url, meta.get("page_type") or ""]).lower()
        blocks.append(
            f"<section class='pair' id='{esc(pid)}' data-wrong='{' '.join(wrong_models(ts))}' data-search='{esc(search)}'>"
            f"<h2>{esc(pid)}{tags}</h2><div class='meta'>"
            + (f"<a href='{esc(url)}' target='_blank' rel='noopener'>{esc(url)}</a> · " if url else "")
            + f"<span class='score'>{n_ok}/{len(ts)}</span> judge answers picked the designer page</div>"
            f"<div class='grid'>{shots}<div class='answers'><table><thead><tr><th>Judge</th><th>Question</th>"
            f"<th>Picked</th><th>Conf.</th><th>Reasons given</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
            f"</div></div></section>")

    stats = []
    for m in models:
        for v in ("origin", "ship"):
            ts = [t for t in trials if t["model"] == m and t["variant"] == v]
            if ts:
                acc = sum(t["correct"] for t in ts) / len(ts)
                stats.append(f"<div class='stat'>{esc(m)} · {v}: <b>{acc:.0%}</b> designer page "
                             f"<span class='sub'>({len(ts)} answers)</span></div>")
    buttons = ("<button data-mode='all' aria-pressed='true'>All pairs</button>"
               "<button data-mode='anywrong' aria-pressed='false'>Any judge wrong</button>"
               + "".join(f"<button data-mode='{esc(m)}' aria-pressed='false'>{esc(m)} wrong</button>" for m in models))
    mock = any(t.get("mock") for t in trials)
    back = (f"<div class='spoiler' style='background:#f4f4f4;color:inherit;border-color:#e4e4e4'>"
            f"<a href='{esc(back)}'>Back to the handout</a></div>") if back else ""
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Design perception eval: answer review</title>
<style>{CSS}</style></head><body>
{back}<div class="spoiler">Contains the answers. Don't open this before you finish blind labelling.{' Includes MOCK answers.' if mock else ''}</div>
<header><h1>Design perception eval: answer review</h1>
<div class="sub">{len(by_pair)} pairs · {len(trials)} judge answers · sorted by most wrong answers first ·
<span id="shown"></span> shown</div>
<div class="stats">{''.join(stats)}</div>
<div class="legend">Origin = "which did the designer make?" · Ship = "which would you ship?" · designer = A/B: the side the designer page was shown on</div>
<div class="controls">{buttons}<input id="q" type="search" placeholder="Filter by site or page type"></div></header>
<main>{''.join(blocks)}</main><script>{JS}</script></body></html>"""
    out.mkdir(parents=True, exist_ok=True)
    (out / name).write_text(page, encoding="utf-8")
    return out / name


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=ROOT / "results" / "raw")
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "review")
    ap.add_argument("--labels", type=Path, default=ROOT / "labels.csv")
    ap.add_argument("--pairs", type=Path, default=ROOT / "pairs")
    ap.add_argument("--include-mock", action="store_true")
    ap.add_argument("--name", default="index.html", help="output file name inside --out")
    ap.add_argument("--back", default="", help="optional link back to another page, e.g. index.html")
    a = ap.parse_args()
    path = build(a.raw, a.out, a.labels, a.pairs, a.include_mock, a.name, a.back)
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
