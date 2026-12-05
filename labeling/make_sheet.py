"""Blind human-labelling sheet: one static HTML page of A/B pairs, sides randomised.

  uv run labeling/make_sheet.py                       # all kept pairs -> labeling/sheet/
  uv run labeling/make_sheet.py --pairs-dir ../EvalsHack-a/pairs --seed 7

Writes:
  labeling/sheet/index.html   open in a browser, label each pair, then "Copy CSV" / "Download CSV"
                              and save as labels.csv at the repo root (append rows for more labelers)
  labeling/sheet/img/*.jpg    the screenshots (same encoding the models see)
  labeling/key.csv            pair_id,designer_side (A/B) - the randomisation log; do not open while labelling

labels.csv columns: pair_id,labeler,designer_pick,gap,main_tell,notes
  designer_pick  A | B           which side the labeler thinks the designer made
  gap            clear | subtle | none
  main_tell      layout | type | colour | imagery | copy | other
Score a labels.csv against the key with --score.
"""

from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

GAPS = ["clear", "subtle", "none"]
TELLS = ["layout", "type", "colour", "imagery", "copy", "other"]
COLUMNS = ["pair_id", "labeler", "designer_pick", "gap", "main_tell", "notes"]


def ready_pairs(pairs_dir: Path) -> list[str]:
    out = []
    for d in sorted(p for p in pairs_dir.iterdir() if p.is_dir()):
        try:
            meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if meta.get("kept") is True and (d / "original.png").exists() and (d / "ai.png").exists():
            out.append(d.name)
    return out


def jpeg(png: Path) -> bytes:
    from llm import image_data_url
    return base64.b64decode(image_data_url(png).split(",", 1)[1])


def radios(name: str, values: list[str]) -> str:
    return " ".join(f'<label><input type="radio" name="{name}" value="{v}">{v}</label>' for v in values)


PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Design perception - blind labelling</title>
<style>
body{{font:14px system-ui,sans-serif;margin:0;background:#f4f4f4}}
header{{position:sticky;top:0;background:#111;color:#fff;padding:10px 16px;z-index:2;display:flex;gap:12px;align-items:center}}
header input{{padding:4px}} header button{{padding:4px 10px}}
.pair{{background:#fff;margin:16px;padding:12px;border-radius:6px}}
.sides{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
.side{{max-height:80vh;overflow-y:auto;border:1px solid #ccc}} .side img{{width:100%;display:block}}
.side h3{{position:sticky;top:0;margin:0;background:#eee;padding:4px 8px}}
.form{{display:flex;flex-wrap:wrap;gap:18px;margin-top:10px}} .form input[type=text]{{width:320px}}
.done{{outline:3px solid #2a2}} textarea{{width:100%;height:140px;font:12px monospace}}
</style></head><body>
<header><b>Blind labelling</b> labeler: <input id="labeler" placeholder="your name">
<span id="progress"></span><button onclick="copyCsv()">Copy CSV</button><button onclick="downloadCsv()">Download CSV</button></header>
<p style="margin:16px">Each pair is the same content: one page was made by a designer, one recreated by AI. Sides are random.
Scroll each side, pick the one you think the <b>designer</b> made, how big the quality gap is, and the main tell.
Answers are kept in this browser (localStorage) until you copy/download them; save as <code>labels.csv</code>.</p>
{pairs}
<div class="pair"><b>CSV</b> (copy from here if the buttons don't work)<textarea id="out" readonly></textarea></div>
<script>
const IDS = {ids};
const COLS = {cols};
const KEY = "dpe-labels";
const store = JSON.parse(localStorage.getItem(KEY) || "{{}}");
const lab = document.getElementById("labeler");
lab.value = localStorage.getItem(KEY + "-labeler") || "";
function q(v) {{ v = String(v ?? ""); return /[",\\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }}
function rows() {{
  return IDS.filter(id => store[id] && store[id].designer_pick).map(id =>
    COLS.map(c => q(c === "pair_id" ? id : c === "labeler" ? lab.value : store[id][c])).join(","));
}}
function csv() {{ return [COLS.join(","), ...rows()].join("\\n") + "\\n"; }}
function refresh() {{
  localStorage.setItem(KEY, JSON.stringify(store));
  localStorage.setItem(KEY + "-labeler", lab.value);
  let n = 0;
  for (const id of IDS) {{
    const ok = store[id] && store[id].designer_pick && store[id].gap && store[id].main_tell;
    document.getElementById(id).classList.toggle("done", !!ok); n += ok ? 1 : 0;
  }}
  document.getElementById("progress").textContent = n + " / " + IDS.length + " done";
  document.getElementById("out").value = csv();
}}
for (const id of IDS) {{
  const el = document.getElementById(id), s = store[id] || {{}};
  el.querySelectorAll("input").forEach(inp => {{
    const f = inp.name.split("|")[1];
    if (inp.type === "radio") inp.checked = s[f] === inp.value; else inp.value = s[f] || "";
    inp.addEventListener("input", () => {{ (store[id] ||= {{}})[f] = inp.value; refresh(); }});
  }});
}}
lab.addEventListener("input", refresh);
function copyCsv() {{ if (!lab.value) alert("Enter your name first"); navigator.clipboard.writeText(csv()); }}
function downloadCsv() {{
  if (!lab.value) {{ alert("Enter your name first"); return; }}
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv()], {{type: "text/csv"}}));
  a.download = "labels-" + lab.value.replace(/\\W+/g, "_") + ".csv"; a.click();
}}
refresh();
</script></body></html>
"""


def build(pairs_dir: Path, out: Path, key_path: Path, seed: int, limit: int | None) -> None:
    ids = ready_pairs(pairs_dir)
    rng = random.Random(seed)
    rng.shuffle(ids)
    if limit:
        ids = ids[:limit]
    (out / "img").mkdir(parents=True, exist_ok=True)
    key, blocks = [], []
    for i, pid in enumerate(ids, 1):
        side = rng.choice("AB")
        files = {side: "original.png", ("B" if side == "A" else "A"): "ai.png"}
        for s, f in files.items():
            (out / "img" / f"{pid}-{s}.jpg").write_bytes(jpeg(pairs_dir / pid / f))
        key.append({"pair_id": pid, "designer_side": side})
        pe = html.escape(pid)
        blocks.append(f'''<div class="pair" id="{pe}"><b>#{i}</b> <code>{pe}</code>
<div class="sides">{"".join(f'<div class="side"><h3>{s}</h3><img loading="lazy" src="img/{pe}-{s}.jpg"></div>' for s in "AB")}</div>
<div class="form"><span>Designer made: {radios(pe + "|designer_pick", ["A", "B"])}</span>
<span>Gap: {radios(pe + "|gap", GAPS)}</span><span>Main tell: {radios(pe + "|main_tell", TELLS)}</span>
<span>Notes: <input type="text" name="{pe}|notes"></span></div></div>''')
    (out / "index.html").write_text(PAGE.format(pairs="\n".join(blocks), ids=json.dumps(ids),
                                                cols=json.dumps(COLUMNS)), encoding="utf-8")
    with open(key_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["pair_id", "designer_side"])
        w.writeheader()
        w.writerows(sorted(key, key=lambda r: r["pair_id"]))
    print(f"{len(ids)} pairs -> {out / 'index.html'}; key -> {key_path} (seed {seed})")


def score(labels: Path, key_path: Path) -> None:
    key = {r["pair_id"]: r["designer_side"] for r in csv.DictReader(open(key_path, encoding="utf-8"))}
    by: dict[str, list[int]] = {}
    gaps: dict[str, int] = {}
    for r in csv.DictReader(open(labels, encoding="utf-8")):
        if r["pair_id"] in key and r["designer_pick"] in ("A", "B"):
            by.setdefault(r["labeler"] or "?", []).append(int(r["designer_pick"] == key[r["pair_id"]]))
            gaps[r["gap"]] = gaps.get(r["gap"], 0) + 1
    for who, hits in sorted(by.items()):
        print(f"{who}: {sum(hits)}/{len(hits)} = {sum(hits) / len(hits):.0%} picked the designer page")
    print("gap:", gaps)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pairs-dir", type=Path, default=ROOT / "pairs")
    ap.add_argument("--out", type=Path, default=ROOT / "labeling" / "sheet")
    ap.add_argument("--key", type=Path, default=ROOT / "labeling" / "key.csv")
    ap.add_argument("--seed", type=int, default=20261205)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--score", type=Path, metavar="LABELS_CSV", help="score a labels.csv against the key")
    a = ap.parse_args()
    if a.score:
        score(a.score, a.key)
    else:
        build(a.pairs_dir.resolve(), a.out, a.key, a.seed, a.limit)


if __name__ == "__main__":
    main()
