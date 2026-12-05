"""Blind-labelling game: serves the labelling sheet's pairs side by side and records labels.

  uv run labeling/make_sheet.py          # builds labeling/sheet/img + labeling/key.csv first
  python labeling/game.py --port 8765    # then open http://localhost:8765

Each pick (plus gap and main tell) is appended to labels.csv before the answer is revealed.
With --sync N and GITHUB_PUSH_TOKEN set, labels.csv is committed and pushed every N seconds.
The reveal also shows how the Valkyrie judges did on that pair (origin prompt, both orders).
"""
import argparse
import csv
import json
import os
import subprocess
import threading
import time
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "labeling" / "sheet" / "img"
KEY = ROOT / "labeling" / "key.csv"
LABELS = ROOT / "labels.csv"
RAW = ROOT / "results" / "raw"
COLUMNS = ["pair_id", "labeler", "designer_pick", "gap", "main_tell", "notes"]
GAPS = {"clear", "subtle", "none"}
TELLS = {"layout", "type", "colour", "imagery", "copy", "other"}
MODEL_NAMES = {"kimi-k3.1-pro": "Kimi K3.1 Pro", "glm-5.4": "GLM 5.4"}
LOCK = threading.Lock()


def load_key() -> dict[str, str]:
    with KEY.open() as f:
        return {r["pair_id"]: r["designer_side"] for r in csv.DictReader(f)}


def load_models() -> dict[str, dict[str, list[int]]]:
    out: dict[str, dict[str, list[int]]] = defaultdict(dict)
    for p in sorted(RAW.glob("*.jsonl")) if RAW.exists() else []:
        for line in p.read_text().splitlines():
            r = json.loads(line)
            if r.get("variant") != "origin":
                continue
            name = MODEL_NAMES.get(r["model"], r["model"])
            c = out[r["pair_id"]].setdefault(name, [0, 0])
            c[0] += bool(r.get("correct"))
            c[1] += 1
    return out


def read_labels() -> list[dict]:
    if not LABELS.exists():
        return []
    with LABELS.open() as f:
        return list(csv.DictReader(f))


def write_label(row: dict) -> None:
    rows = [r for r in read_labels()
            if not (r["pair_id"] == row["pair_id"] and r["labeler"] == row["labeler"])]
    rows.append(row)
    with LABELS.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def leaderboard(key: dict[str, str]) -> list[dict]:
    s: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in read_labels():
        if r["pair_id"] in key:
            s[r["labeler"]][0] += r["designer_pick"] == key[r["pair_id"]]
            s[r["labeler"]][1] += 1
    return sorted(({"labeler": k, "correct": v[0], "total": v[1]} for k, v in s.items()),
                  key=lambda x: (-x["correct"] / max(x["total"], 1), -x["total"]))


class Handler(BaseHTTPRequestHandler):
    key: dict[str, str] = {}
    models: dict = {}

    def log_message(self, *a):
        pass

    def send(self, body: bytes, ctype: str, code: int = 200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store" if not ctype.startswith("image") else "max-age=3600")
        self.end_headers()
        self.wfile.write(body)

    def json(self, obj, code: int = 200):
        self.send(json.dumps(obj).encode(), "application/json", code)

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path == "/":
            return self.send(PAGE.encode(), "text/html; charset=utf-8")
        if path.startswith("/img/"):
            f = IMG / Path(path[5:]).name
            if f.exists() and f.suffix == ".jpg":
                return self.send(f.read_bytes(), "image/jpeg")
            return self.json({"error": "not found"}, 404)
        if path == "/api/state":
            params = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
            from urllib.parse import unquote_plus
            who = unquote_plus(params.get("labeler", "")).strip().lower()
            with LOCK:
                done = [r["pair_id"] for r in read_labels() if r["labeler"] == who]
                board = leaderboard(self.key)
            return self.json({"pairs": sorted(self.key), "done": done, "leaderboard": board,
                              "models": self.model_overall()})
        return self.json({"error": "not found"}, 404)

    def model_overall(self) -> dict:
        tot: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for per in self.models.values():
            for name, (c, n) in per.items():
                tot[name][0] += c
                tot[name][1] += n
        return {k: round(c / n, 3) for k, (c, n) in tot.items() if n}

    def do_POST(self):
        if self.path != "/api/label":
            return self.json({"error": "not found"}, 404)
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        except (ValueError, json.JSONDecodeError):
            return self.json({"error": "bad json"}, 400)
        row = {
            "pair_id": str(d.get("pair_id", "")),
            "labeler": str(d.get("labeler", "")).strip().lower()[:40],
            "designer_pick": str(d.get("designer_pick", "")).upper(),
            "gap": str(d.get("gap", "")),
            "main_tell": str(d.get("main_tell", "")),
            "notes": " ".join(str(d.get("notes", "")).split())[:300],
        }
        if (row["pair_id"] not in self.key or not row["labeler"] or row["designer_pick"] not in {"A", "B"}
                or row["gap"] not in GAPS or row["main_tell"] not in TELLS):
            return self.json({"error": "invalid label"}, 400)
        with LOCK:
            write_label(row)
        side = self.key[row["pair_id"]]
        return self.json({"correct": row["designer_pick"] == side, "designer_side": side,
                          "models": self.models.get(row["pair_id"], {})})


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Designer or AI?</title>
<style>
:root{--bg:#FCFCFC;--surface:#FFFFFF;--text:#191919;--text-muted:rgba(25,25,25,.56);--border:rgba(0,0,0,.1);
--accent:#317CFF;--accent-fg:#FFFFFF;--good:#1F9D55;--bad:#D64545;--radius:6px;--font:Inter,system-ui,sans-serif}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.4 var(--font)}
header{position:sticky;top:0;z-index:5;display:flex;gap:16px;align-items:center;padding:10px 16px;background:var(--surface);border-bottom:1px solid var(--border)}
header h1{font-size:16px;margin:0}header .stat{color:var(--text-muted)}header .stat b{color:var(--text);font-variant-numeric:tabular-nums}
.spacer{flex:1}button{font:inherit;border:1px solid var(--border);background:var(--surface);border-radius:var(--radius);padding:6px 12px;cursor:pointer}
button.primary{background:var(--accent);color:var(--accent-fg);border-color:var(--accent)}button:disabled{opacity:.4;cursor:default}
.chip.on{background:var(--accent);color:var(--accent-fg);border-color:var(--accent)}
main{max-width:1520px;margin:0 auto;padding:12px 16px 200px}
.pages{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.page{border:2px solid var(--border);border-radius:var(--radius);background:var(--surface);overflow:hidden;cursor:pointer;position:relative}
.page.picked{border-color:var(--accent)}.page.right{border-color:var(--good)}.page.wrong{border-color:var(--bad)}
.page .tag{position:sticky;top:0;display:flex;justify-content:space-between;padding:8px 12px;background:var(--surface);border-bottom:1px solid var(--border);font-weight:600}
.scroll{height:calc(100vh - 230px);overflow-y:auto}.scroll img{width:100%;display:block}
.dock{position:fixed;left:0;right:0;bottom:0;background:var(--surface);border-top:1px solid var(--border);padding:12px 16px;z-index:6}
.dock .row{display:flex;flex-wrap:wrap;gap:8px;align-items:center;max-width:1520px;margin:0 auto 6px}
.dock label{color:var(--text-muted);min-width:90px}
.reveal{font-size:18px;font-weight:600}.reveal.good{color:var(--good)}.reveal.bad{color:var(--bad)}
.muted{color:var(--text-muted)}
.center{max-width:560px;margin:60px auto;background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:24px}
.center h2{margin-top:0}input[type=text]{font:inherit;padding:8px;border:1px solid var(--border);border-radius:var(--radius);width:100%}
table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:6px 8px;border-bottom:1px solid var(--border)}td.num{text-align:right;font-variant-numeric:tabular-nums}
kbd{border:1px solid var(--border);border-radius:4px;padding:0 4px;font-size:12px}
@media(max-width:760px){.pages{grid-template-columns:1fr}.scroll{height:60vh}}
</style></head><body>
<header><h1>Designer or AI?</h1><span class="stat">Round <b id="round">–</b></span><span class="stat">Score <b id="score">0/0</b></span>
<span class="stat">Streak <b id="streak">0</b></span><span class="spacer"></span><span class="muted" id="who"></span></header>
<main id="main"></main>
<div class="dock" id="dock" hidden></div>
<script>
const $=s=>document.querySelector(s);let S={labeler:localStorage.getItem("dpe-labeler")||"",queue:[],i:0,score:0,n:0,streak:0,best:0,pick:null,gap:null,tell:null,locked:false,models:{},board:[]};
const TELLS=["layout","type","colour","imagery","copy","other"],GAPS=["clear","subtle","none"];
function esc(s){return String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]))}
function shuffle(a){for(let i=a.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a}
function start(){$("#dock").hidden=true;$("#main").innerHTML=`<div class="center"><h2>Which page did a designer make?</h2>
<p>Each round shows two full-page screenshots with the same content. One was made by a designer, the other is an AI recreation. Pick the designer's page, say how big the gap is and what gave it away, then see if you were right and how the AI judges did.</p>
<p class="muted">Keys: <kbd>A</kbd>/<kbd>B</kbd> pick, <kbd>1</kbd>-<kbd>3</kbd> gap, <kbd>Enter</kbd> lock in / next. Don't look the sites up.</p>
<p><input type="text" id="name" placeholder="Your name" value="${esc(S.labeler)}"></p><button class="primary" id="go">Start</button></div>`;
$("#go").onclick=begin;$("#name").onkeydown=e=>{if(e.key==="Enter")begin()};$("#name").focus()}
async function begin(){const n=$("#name").value.trim();if(!n)return $("#name").focus();S.labeler=n;localStorage.setItem("dpe-labeler",n);
const st=await (await fetch("api/state?labeler="+encodeURIComponent(n))).json();S.models=st.models;S.board=st.leaderboard;
S.queue=shuffle(st.pairs.filter(p=>!st.done.includes(p)));S.doneBefore=st.done.length;S.total=st.pairs.length;S.i=0;
$("#who").textContent=n;if(!S.queue.length)return finish();round()}
function round(){S.pick=null;S.gap=null;S.tell=null;S.locked=false;const p=S.queue[S.i];
$("#round").textContent=`${S.doneBefore+S.i+1}/${S.total}`;
$("#main").innerHTML=`<div class="pages">${["A","B"].map(s=>`<div class="page" data-s="${s}"><div class="tag"><span>Page ${s}</span><span class="muted" data-res="${s}"></span></div>
<div class="scroll"><img src="img/${encodeURIComponent(p)}-${s}.jpg" alt="Page ${s}"></div></div>`).join("")}</div>`;
const sc=[...document.querySelectorAll(".scroll")];let lock=false;sc.forEach(el=>el.onscroll=()=>{if(lock)return;lock=true;
const f=el.scrollTop/Math.max(1,el.scrollHeight-el.clientHeight);sc.forEach(o=>{if(o!==el)o.scrollTop=f*(o.scrollHeight-o.clientHeight)});requestAnimationFrame(()=>lock=false)});
document.querySelectorAll(".page").forEach(el=>el.onclick=()=>choose(el.dataset.s));dock();window.scrollTo(0,0)}
function dock(){const d=$("#dock");d.hidden=false;const chips=(name,vals,cur)=>vals.map((v,k)=>`<button class="chip ${cur===v?"on":""}" data-${name}="${v}">${v}${name==="gap"?` <kbd>${k+1}</kbd>`:""}</button>`).join("");
d.innerHTML=`<div class="row"><label>Designer made</label><button class="chip ${S.pick==="A"?"on":""}" data-pick="A">Page A <kbd>A</kbd></button><button class="chip ${S.pick==="B"?"on":""}" data-pick="B">Page B <kbd>B</kbd></button></div>
<div class="row"><label>Gap</label>${chips("gap",GAPS,S.gap)}</div><div class="row"><label>Main tell</label>${chips("tell",TELLS,S.tell)}
<span class="spacer"></span><input type="text" id="notes" placeholder="Notes (optional)" style="max-width:320px"><button class="primary" id="lock" ${S.pick&&S.gap&&S.tell?"":"disabled"}>Lock in <kbd>Enter</kbd></button></div>`;
d.querySelectorAll("[data-pick]").forEach(b=>b.onclick=()=>choose(b.dataset.pick));d.querySelectorAll("[data-gap]").forEach(b=>b.onclick=()=>{S.gap=b.dataset.gap;keepNotes(dock)});
d.querySelectorAll("[data-tell]").forEach(b=>b.onclick=()=>{S.tell=b.dataset.tell;keepNotes(dock)});$("#lock").onclick=lockIn}
function keepNotes(fn){const v=$("#notes")?$("#notes").value:"";fn();if($("#notes"))$("#notes").value=v}
function choose(s){if(S.locked)return;S.pick=s;document.querySelectorAll(".page").forEach(el=>el.classList.toggle("picked",el.dataset.s===s));keepNotes(dock)}
async function lockIn(){if(S.locked||!(S.pick&&S.gap&&S.tell))return;S.locked=true;const p=S.queue[S.i];
const r=await fetch("api/label",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({pair_id:p,labeler:S.labeler,designer_pick:S.pick,gap:S.gap,main_tell:S.tell,notes:$("#notes").value})});
if(!r.ok){S.locked=false;alert("Could not save, try again");return}const v=await r.json();S.n++;if(v.correct){S.score++;S.streak++;S.best=Math.max(S.best,S.streak)}else S.streak=0;
$("#score").textContent=`${S.score}/${S.n}`;$("#streak").textContent=S.streak;
document.querySelectorAll(".page").forEach(el=>{const s=el.dataset.s;el.classList.remove("picked");if(s===S.pick)el.classList.add(v.correct?"right":"wrong");
el.querySelector("[data-res]").textContent=s===v.designer_side?"Designer":"AI recreation"});
const ms=Object.entries(v.models).map(([m,[c,n]])=>`${esc(m)}: ${c}/${n} orders right`).join(" · ")||"no judge data for this pair";
$("#dock").innerHTML=`<div class="row"><span class="reveal ${v.correct?"good":"bad"}">${v.correct?"Correct":"Wrong"}: page ${v.designer_side} was the designer's${S.streak>2?` · ${S.streak} in a row`:""}</span>
<span class="spacer"></span><button class="primary" id="next">${S.i+1<S.queue.length?"Next pair":"See results"} <kbd>Enter</kbd></button></div><div class="row muted">AI judges on this pair: ${ms}</div>`;
$("#next").onclick=next}
function next(){S.i++;if(S.i<S.queue.length)round();else finish()}
async function finish(){$("#dock").hidden=true;const st=await (await fetch("api/state?labeler="+encodeURIComponent(S.labeler))).json();
const me=st.leaderboard.find(r=>r.labeler===S.labeler.toLowerCase());const pct=me?Math.round(100*me.correct/me.total):0;
const ms=Object.entries(st.models).map(([m,a])=>`<tr><td>${esc(m)} (AI judge)</td><td class="num">${Math.round(100*a)}%</td><td class="num">–</td></tr>`).join("");
$("#main").innerHTML=`<div class="center"><h2>Done: ${me?me.correct:0}/${me?me.total:0} right (${pct}%)</h2><p class="muted">Best streak this session: ${S.best}. Your labels are saved.</p>
<table><tr><th>Who</th><th style="text-align:right">Accuracy</th><th style="text-align:right">Pairs</th></tr>
${st.leaderboard.map(r=>`<tr><td>${esc(r.labeler)}</td><td class="num">${Math.round(100*r.correct/r.total)}%</td><td class="num">${r.total}</td></tr>`).join("")}${ms}</table>
<p><button id="again">Switch labeller</button></p></div>`;$("#again").onclick=()=>{S.score=S.n=S.streak=S.best=0;$("#score").textContent="0/0";$("#streak").textContent="0";start()}}
document.addEventListener("keydown",e=>{if(e.target.tagName==="INPUT")return;if($("#dock").hidden)return;const k=e.key.toLowerCase();
if(!S.locked){if(k==="a"||k==="b")choose(k.toUpperCase());else if("123".includes(k)&&k){S.gap=GAPS[+k-1];keepNotes(dock)}else if(k==="enter")lockIn()}
else if(k==="enter"&&$("#next"))next()});
start();
</script></body></html>"""


def git(*args: str, auth: bool = False) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    pre: list[str] = []
    if auth:
        env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
        pre = ["-c", 'credential.helper=!f(){ echo username=x-access-token; echo "password=$GITHUB_PUSH_TOKEN"; }; f']
    return subprocess.run(["git", "-C", str(ROOT), *pre, *args], env=env, capture_output=True, text=True)


def sync_loop(interval: int, remote: str, branch: str) -> None:
    while True:
        time.sleep(interval)
        try:
            with LOCK:
                if git("diff", "--quiet", "--", LABELS.name).returncode == 0:
                    continue
                n = len(read_labels())
                git("commit", "-q", "-m", f"labels: {n} rows from labelling game", "--", LABELS.name)
            if git("push", remote, f"HEAD:refs/heads/{branch}", auth=True).returncode != 0:
                git("fetch", remote, branch, auth=True)
                with LOCK:
                    git("rebase", "FETCH_HEAD")
                r = git("push", remote, f"HEAD:refs/heads/{branch}", auth=True)
                if r.returncode != 0:
                    print("push failed:", r.stderr.strip()[-300:], flush=True)
                    continue
            print(f"synced {n} label rows", flush=True)
        except Exception as e:  # keep serving even if a sync fails
            print("sync error:", e, flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--sync", type=int, default=0, help="push labels.csv every N seconds (needs GITHUB_PUSH_TOKEN)")
    ap.add_argument("--remote", default="https://github.com/cskibud/ShipTheSlop.git")
    ap.add_argument("--branch", default="stream-c-valkyrie")
    ap.add_argument("--no-judges", action="store_true", help="hide judge results (e.g. pairs differ from the judged run)")
    a = ap.parse_args()
    Handler.key, Handler.models = load_key(), ({} if a.no_judges else load_models())
    if not LABELS.exists():
        LABELS.write_text(",".join(COLUMNS) + "\n")
    print(f"{len(Handler.key)} pairs, judge data for {len(Handler.models)}; labels -> {LABELS}")
    if a.sync and os.environ.get("GITHUB_PUSH_TOKEN"):
        threading.Thread(target=sync_loop, args=(a.sync, a.remote, a.branch), daemon=True).start()
        print(f"syncing labels.csv to {a.branch} every {a.sync}s")
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
