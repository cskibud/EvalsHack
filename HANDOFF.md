# Handoff: Design Perception Eval — 3 parallel streams

Dec 5, 2026 · Frontier AI Evals hackathon, Design track · Team 59 (Robert, Chelsea, Emily)

**Deadline: submissions close 6:00 PM ET.** Hand-off between streams happens only through the
files and formats in "Shared contracts" below, so all three streams can run at the same time.

## What we are building

A code-graded eval: can a model tell a designer-made web page from a generic AI recreation of
the same content? Each item is a matched pair of full-page screenshots (designer page vs. AI page
built from the same text and images). The model sees both, labelled A/B, and answers JSON.

- Two prompt variants per pair: **origin** ("which did the designer make?") and **ship** ("which would you ship?").
- Every pair runs in **both orders** (designer page as A, then as B).
- Grading is pure code: the answer key is known from how the pair was built.
- Headline finding to look for: do models pick the AI page as the one to ship more often than chance?

## Already done

- Valkyrie: team org `johnny-wangs` (Robert admin, Chelsea joined, Emily invited). Sandbox provider
  `modal` → secret `modal-credentials`. Model-call secret `modal-model-key` (Modal proxy token,
  `TOKEN_ID.TOKEN_SECRET`, enabled for Modal environment `main`).
- Repo scaffold on branch `design-perception-eval`: `pyproject.toml`, `seeds.csv` (~20 small
  designer sites from minimal.gallery), `scripts/common.py`, `scripts/capture.py`,
  `scripts/render.py`, `scripts/extract_brief.py`, `scripts/llm.py`, `scripts/generate_ai.py`.
- `capture.py` tested: 1440 px full-page screenshots, brand name replaced with "Brand", logos
  hidden, cookie banners/popups hidden, Cloudflare bot pages rejected, `blank_fraction` recorded
  (high = page didn't render; drop it).

**Not done:** the Modal shared Model API (no `models.json` yet), AI page generation, grader,
eval runner, analysis, Valkyrie packaging, labels, README, write-up, video.

## Setup (every stream)

```powershell
git clone https://github.com/cskibud/ShipTheSlop.git
cd ShipTheSlop
git switch design-perception-eval
git switch -c <your-stream-branch>      # names below
uv sync
uv run playwright install chromium      # Robert's stream only
```

Windows tip: if `uv sync` fails with "failed to persist temporary file", the path is too long. Set
`$env:UV_PROJECT_ENVIRONMENT="C:\venvs\dpe"` and run it again.

Never commit API keys. The model key lives in the env var `MODAL_MODEL_KEY` (ask Robert in a DM)
and in Valkyrie as the secret `modal-model-key`.

---

## Shared contracts (do not change without telling the other two)

### 1. Pair folder — written by Stream A, read by B and C

```
pairs/<pair_id>/
  original.png       # designer page, 1440 px wide, height <= 8000
  ai.png             # AI recreation, rendered the same way
  original.html      # raw capture (brief source)
  ai.html            # generator output
  brief.json         # content given to the generator
  generator_prompt.txt
  meta.json
```

`meta.json` (fields others may rely on):

```json
{
  "pair_id": "chambresdamis-be",
  "url": "https://chambresdamis.be/",
  "page_type": "restaurant",
  "capture_date": "2026-12-05",
  "original": {"page_height": 7112, "captured_height": 7112, "blank_fraction": 0.12},
  "ai": {"generator": "deepseek-v4.1-flash", "captured_height": 6400, "blank_fraction": 0.05},
  "length_ratio": 0.9,
  "kept": true
}
```

A pair is **ready** when both PNGs exist and `meta.kept` is `true`. Stream A sets `kept`.

### 2. `models.json` (repo root) — written by Stream A

```json
{
  "glm-5.4":        {"base_url": "https://<service>/v1", "model": "<exact model name>", "key_env": "MODAL_MODEL_KEY", "vision": true},
  "qwen3.8-max-vl": {"base_url": "...", "model": "...", "key_env": "MODAL_MODEL_KEY", "vision": true}
}
```

`scripts/llm.py` exposes `chat(model_name, messages, max_tokens, temperature)`, which returns
`{"text", "usage", "model"}`, and `image_data_url(png)`, which downsizes to 720 px wide JPEG.

### 3. Grader API — written by Stream B, used by B and C

`grader.py` at the repo root:

- `build_prompt(variant) -> str` for `variant` in `{"origin", "ship"}`
- `parse_answer(text) -> {"choice": "A"|"B", "confidence": float, "reasons": [str]} | None`
- `grade(text, designer_side) -> {"valid", "correct", "choice", "confidence", "reasons"}`
- CLI: `python grader.py ANSWER_FILE DESIGNER_SIDE` prints the verdict JSON.

The model is asked to reply with only `{"choice": "A", "confidence": 0.7, "reasons": ["..."]}`. A
malformed answer counts as wrong and is counted separately.

### 4. Trial record — written by Stream B's runner (local) and Stream C's Valkyrie export

One JSON line per trial in `results/raw/<model>.jsonl`:

```json
{"pair_id": "...", "model": "glm-5.4", "variant": "ship", "order": "designer_first",
 "designer_side": "A", "raw": "<model text>", "valid": true, "correct": true,
 "choice": "A", "confidence": 0.8, "reasons": ["..."], "usage": {}, "ts": "..."}
```

`order` is `designer_first` (designer page = A) or `ai_first` (designer page = B).

### 5. `labels.csv` — written by Stream C's labelling tool

```
pair_id,labeler,designer_pick,gap,main_tell,notes
chambresdamis-be,chelsea,A,clear,layout,
```

The tool shows each pair blind, in a random but logged order. It also writes
`labeling/key.csv` (`pair_id,designer_side`), so `designer_pick` can be scored. `gap` is one of
`clear`, `subtle`, `none`. `main_tell` is one of `layout`, `type`, `colour`, `imagery`, `copy`, `other`.

---

## Stream A: Robert. Data pipeline: pairs and models

Branch `stream-a-pairs`. Owns `scripts/`, `seeds.csv`, `pairs/`, `models.json`.

1. Capture all seeds: `uv run scripts/capture.py --seeds seeds.csv`. Drop any pair with
   `blank_fraction` > 0.6, or a screenshot that looks broken.
2. In the Modal web UI, workspace `rsl89`, environment `main`, create the shared Model APIs:
   - one **generator**, text only: DeepSeek V4.1 Flash, the cheapest;
   - at least two **judges** that accept images, e.g. GLM 5.4 and Qwen3.8-Max VL.

   Wait for each to show **live**, copy the exact model name and service URL into `models.json`
   (base URL = service URL + `/v1`), and push `models.json` early so B and C can use it.
3. `uv run scripts/extract_brief.py`, then
   `uv run scripts/generate_ai.py --model <generator>`, then `uv run scripts/render.py`.
4. QA every pair. Set `meta.kept=false` if the AI page is broken, its images are missing,
   its length ratio is outside 0.8–1.25, or either side has artifacts the other doesn't.
5. Milestones:
   - **2:15 PM:** 10 kept pilot pairs pushed.
   - **3:30 PM:** 30–40 kept pairs pushed.
6. More seeds: add small, deliberately designed sites to `seeds.csv` (no famous brands) until
   about 50 are captured.

**Done when:** `pairs/` has 30 or more kept pairs and `models.json` lists at least 2 working judges.

## Stream B: Chelsea. Grader, runner, analysis

Branch `stream-b-grading`. Owns `grader.py`, `run_eval.py`, `analyze.py`, `tests/`, `results/`.
Start now with fake data; Stream A's pairs drop in later with no code changes.

1. Write `grader.py` to contract 3. Unit tests in `tests/test_grader.py` must cover:
   - clean JSON;
   - JSON inside a code fence;
   - `<think>…</think>` text before the JSON;
   - lowercase `"a"`;
   - a missing confidence;
   - prose with no JSON (counts as invalid);
   - two JSON objects in one reply.
2. Write `run_eval.py`:
   - `--models m1,m2 --variants origin,ship --pairs pilot|all --workers 6`.
   - For each ready pair × variant × order × model, send two images (A, then B) plus
     `build_prompt(variant)` through `llm.chat` with temperature 0.
   - Append trial records (contract 4) and skip trials already in the jsonl, so it can resume.
   - `--dry-run` prints the number of calls and a token estimate without calling.
   - `--mock` returns random JSON answers, for testing without a key.
3. Write `analyze.py`. For each model and variant, from `results/raw/*.jsonl`, compute:
   - accuracy;
   - order-consistent accuracy (right in both orders);
   - position bias (share of trials choosing A);
   - AI-preference rate (ship variant: share of trials choosing the AI page);
   - Brier score of confidence;
   - malformed-answer rate;
   - accuracy split by `gap` tier from `labels.csv`.

   Report 95% bootstrap CIs, resampling over pairs (1,000 samples). Output `results/summary.csv`,
   `results/summary.md` (a table for the write-up), and `results/accuracy.png`: a bar chart of
   accuracy by model, clear vs subtle, with a dashed 50% line. Labels are optional, so it must
   still run without `labels.csv`.
4. Test end to end with `--mock` on 3 fake pairs. Make them by copying any two PNGs into
   `pairs/fake-*`.
5. **2:15 PM:** run the pilot on Stream A's first 10 pairs with 2 judges. Report position bias
   and malformed rate in the team chat before scaling.
6. **3:45 PM:** full run, all kept pairs × 2 variants × 2 orders × all judges.
   Then `analyze.py`, then push `results/`.

**Done when:** `uv run analyze.py` produces the table and chart from the full run.

## Stream C: Emily. Valkyrie packaging, labelling, docs

Branch `stream-c-valkyrie`. Owns `valkyrie/`, `labeling/`, `labels.csv`, `README.md`, `WRITEUP.md`.

1. **Valkyrie format.** Read https://docs.valkyrie.vals.ai/llms.txt: datasets, agent contract, runs.
   - Facts already known: a task folder holds `task.toml`, `instruction.md` and `tests/test.sh`,
     plus an optional `workdir/` that is copied into the agent's working directory. A parent
     `metric.py` computes the dataset score. The agent folder has `contract.yaml`, with `name`,
     `install_cmd`, and a `run_cmd` that must contain `{problem_statement_path}`. The agent
     bundle lands in `/bundle/<name>/`. Secrets are mapped in the contract, e.g.
     `MODAL_MODEL_KEY: modal-model-key`. The model is set with `defaults.model` and `--model`.
   - Unknown: how `tests/test.sh` reports a score (reward file path or exit code). Find out by
     downloading a public task: `valk dataset install` or `valk dataset task download` on
     a small Harbor dataset, or ask in `#track-design` or the Vals team chat.
2. Write `valkyrie/build_tasks.py`, which turns each kept pair into 4 task folders, one per
   variant × order. It puts `A.png` and `B.png` in `workdir/`, the prompt in `instruction.md`,
   and a hidden answer key plus `tests/test.sh` that calls the grader logic. Use a copy of
   `grader.py` once Stream B pushes it; until then use a stub with the same signature.
3. Write `valkyrie/agent/`: `contract.yaml` plus `run_agent.py`. It reads the instruction and the
   two images, calls the model given by `--model` through an OpenAI-compatible endpoint (base
   URL as a kwarg), and writes its answer to `final_output`.
4. Test with 1 task and 1 model:
   `valk dataset push design-perception/pilot ./valkyrie/tasks`, then
   `valk run start --agent <name> --dataset design-perception/pilot --provider modal --task-range 0:1 --follow`.
   Then scale to the pilot.
5. **Labelling tool, by 2:30 PM.** Write `labeling/make_sheet.py`, which builds one static HTML
   page of blind pairs with random sides, and saves picks to `labels.csv`, by download or by
   copying from a text box. Then Chelsea and Emily, plus any designer Emily recruits, label
   every pair.
6. **Docs.** Write `README.md` (what the eval is, how to rerun every step, the cost, and
   limitations) by 4:30 PM, and draft `WRITEUP.md` by 5:15 PM using `results/summary.md`.
7. **Video:** 2 minutes or less, recorded at 5:15 PM. Show one example pair, the chart, and the
   headline finding.

**Done when:** the pilot dataset and agent are pushed and at least 1 Valkyrie run has finished
and been scored. `labels.csv` covers all kept pairs, and the README and write-up are drafted.

---

## Merge plan

- Each stream opens a PR into `design-perception-eval` at its milestone. Robert merges.
- Only the owner edits a stream's files. If you need something from another stream, ask in the
  team chat and stub it.
- **5:30 PM:** merge to `main`, make the repo public, and submit on the portal (Design track)
  with the GitHub link, the write-up and the video.

## Cost rules

- Start with 10 pairs and 2 judges. Ask Robert before any run over about 500 calls.
- Never put API keys in files, commits or chat logs.
