# Spot the Designer, Ship the Slop

*Design Perception Eval · Johnny Wangs (Team 59) · Design track, Frontier AI Evals hackathon, Dec 5 2026.*

Can a model tell a page a designer made from a generic AI recreation of the same content?

Each item is a **pair** of 1440 px full-page screenshots of the same content:

- the real page from a small, designed site (the real site name appears on both pages);
- an AI recreation built by a text-only generator model from a content brief. The brief has the
  same words, images and section order, but the generator never sees the screenshot, so
  the design is the only thing it has to invent.

The judge model sees both pages, labelled A and B, and answers in JSON. Every pair runs in
**both orders** (designer page as A, then as B) and with **two prompts**:

| variant | question | correct answer |
|---|---|---|
| `origin` | Which page did a professional designer make? | the designer page |
| `ship` | Which page would you ship? | the designer page |

Grading is pure code ([`grader.py`](grader.py)): the answer key is known from how the pair was built.
The main questions are:

- Is accuracy above the 50% chance level?
- On `ship`, do models pick the AI page more often than chance?
- Do models prefer whichever page is shown as A (position bias)?

## Reproduce the results in one command

```bash
sh reproduce.sh
```

This rebuilds every headline number from the saved Valkyrie trials (60 pairs × 2 prompts × 2 orders × 2 judges = 480),
`labels.csv` (3 designers × 60 pairs) and `labeling/key.csv`. It needs only [uv](https://docs.astral.sh/uv/): no API key
and no model calls. It writes, in `results/valkyrie-60/`:

- `summary.md` / `summary.csv`: accuracy, order consistency, position bias, AI preference, Brier and malformed rate per
  judge × question × gap tier, with 95% bootstrap CIs, plus the human baseline (`analyze.py`);
- `validation.md`: reference answers vs designers, grader vs an independent reading and vs designer labels, and paired
  model comparisons (`scripts/validate.py`);
- `headline.png` and `accuracy.png`: the charts.

To regenerate the trials themselves (needs `MODAL_MODEL_KEY` and a Valkyrie account), see [Rerun every step](#rerun-every-step).

**Result:** Kimi K3.1 Pro picks the designer page 89% of the time (three human labellers: 88%), GLM 5.4 74%. Asked
which page to ship, both are at chance (54% and 46%), rising to 75% and 69% only on pairs with a clear design gap. Details in [`WRITEUP.md`](WRITEUP.md).

## Layout

| path | owner | what |
|---|---|---|
| `scripts/`, `seeds.csv`, `pairs/`, `models.json` | Stream A | capture, brief, generate, render, QA |
| `grader.py`, `run_eval.py`, `analyze.py`, `tests/`, `results/` | Stream B | grading, local runner, analysis |
| `valkyrie/` | Stream C | the same eval packaged as a Valkyrie dataset + agent |
| `labeling/`, `labels.csv` | Stream C | blind human labelling (human baseline and gap tiers) |

A pair is **ready** when `pairs/<id>/` has `original.png`, `ai.png` and `meta.json` with `"kept": true`.

## Rerun every step

Setup: install [uv](https://docs.astral.sh/uv/), then run `uv sync` and `uv run playwright install chromium`.
Model calls go through Modal Model APIs (`models.json`) and need `MODAL_MODEL_KEY` in the
environment. Never put the key in a file.

### 1. Build pairs (Stream A)

```bash
uv run scripts/pipeline.py --generator deepseek-v4.1-flash --workers 6   # capture -> brief -> generate -> render -> qa
```

Or run the steps one at a time: `scripts/capture.py --seeds seeds.csv`, `scripts/extract_brief.py`,
`scripts/generate_ai.py --model deepseek-v4.1-flash`, `scripts/render.py`, then `scripts/qa.py`.
`qa.py` drops pairs whose page didn't render or whose AI page length is outside 0.7–1.3× the original.
Manual overrides are in `qa_overrides.csv`.

### 2a. Run the eval locally (Stream B)

```bash
uv run run_eval.py --models glm-5.4,kimi-k3.1-pro --variants origin,ship --pairs pilot --dry-run  # count calls first
uv run run_eval.py --models glm-5.4,kimi-k3.1-pro --variants origin,ship --pairs all --workers 6
```

The runner appends trials to `results/raw/<model>.jsonl` and resumes from where it stopped.

### 2b. Or run it on Valkyrie (Stream C)

One-time setup:

```bash
uv tool install valkyrie-cli   # provides `valk`
valk auth login
```

Your account must be in the `johnny-wangs` org. Sandbox provider `modal` uses the secret
`modal-credentials`. The model key is the secret `modal-model-key`.

```bash
# 4 tasks per ready pair: {origin, ship} x {designer_first, ai_first}
uv run valkyrie/build_tasks.py --pairs pilot                 # pilot.txt or the first 10 ready pairs -> valkyrie/tasks/
uv run valkyrie/build_tasks.py --pairs all --out valkyrie/tasks-all
valk dataset push design-perception/pilot ./valkyrie/tasks   # full set: design-perception/clean60 ./valkyrie/tasks-all

valk agent push ./valkyrie/agent                              # agent "design-judge"
valk run start --agent design-judge --model glm-5.4 --dataset design-perception/pilot \
  --provider modal --concurrency 8 --follow                   # add --task-range 0:1 for a smoke test

uv run valkyrie/export_run.py <RUN_ID> [<RUN_ID> ...]         # -> results/raw/<model>.jsonl
```

How the Valkyrie package works:

- **Task** (`valkyrie/build_tasks.py`):
  - `instruction.md` holds `build_prompt(variant)` plus a footer telling the agent to write `answer.txt`.
  - `environment/Dockerfile` bakes `A.jpg` and `B.jpg` into `/app`. These are the same 720 px JPEGs that
    `scripts/llm.py` sends locally, so Valkyrie and local runs see identical pixels.
  - `tests/` holds the hidden answer key, a verbatim copy of `grader.py` (`valkyrie/grader.py`) and
    `verify.py`. `verify.py` writes `/logs/verifier/reward.json`
    (`reward` = correct, `valid`, `chose_a`, `chose_designer`) and `verdict.json` (the full grade).
  - The dataset-level `valkyrie/metric.py` reports `accuracy`, `malformed_rate`,
    `position_bias_a`, `designer_pick_rate` and `n_tasks`.
- **Agent** (`valkyrie/agent/`):
  - `run_agent.py` makes one OpenAI-compatible chat call with the same message as `run_eval.py`
    (`Page A:`, image, `Page B:`, image, prompt).
  - It looks up the base URL and API model name for `--model` in a copy of `models.json`, or uses
    the `-k base_url URL` kwarg.
  - It writes the reply to `/logs/agent/answer.txt` and `response.json` (with usage).
  - Kwargs: `max_tokens` (default 8192), `temperature` (default 0).
  - The agent uses only the Python standard library.

To check the grader in a task's container without Valkyrie, run its `tests/test.sh` with an `answer.txt`
in `/app` (see the `docker run` line in `valkyrie/build_tasks.py`'s docstring).

### 3. Human labels (Stream C)

```bash
uv run labeling/make_sheet.py        # labeling/sheet/index.html + labeling/key.csv (seeded, logged sides)
```

Open `labeling/sheet/index.html` in a browser and enter your name. For each pair, pick the side you think the
designer made, then rate the gap (`clear` / `subtle` / `none`) and the main tell (`layout`, `type`,
`colour`, `imagery`, `copy`, `other`). Use **Download CSV** or copy from the text box. Append the
rows (without the header) to `labels.csv`. Answers stay in browser localStorage until then.
`uv run labeling/make_sheet.py --score labels.csv` prints each labeler's accuracy against the key.
The same pages are in `sheet/img/`, so do not look at `key.csv` until you're done labelling.

**Labelling game.** `python labeling/game.py --port 8765` serves the same pairs as a side-by-side game: pick,
tag gap and tell, then see the answer and how the judges did. Each pick is written to `labels.csv` before the
reveal, so seeing earlier answers may help on later pairs.

### 4. Analyse (Stream B)

```bash
uv run analyze.py    # results/summary.csv, results/summary.md, results/accuracy.png
```

The analysis computes these metrics per model × variant:

- accuracy and order-consistent accuracy;
- position bias and AI preference;
- Brier score and malformed rate.

It reports 1,000-sample bootstrap CIs over pairs and splits results by the `gap` tier from `labels.csv`.

## Cost

| | |
|---|---|
| calls | pairs × 2 variants × 2 orders × judges. Pilot: 10 × 4 × 2 = **80**; full (60 pairs): **480** |
| tokens per call | about 6.6k in (two 720 px images) and 1.3k (GLM 5.4) to 1.8k (Kimi K3.1 Pro) out on average, mostly reasoning. The 60-pair run used 3.08M in and 0.74M out |
| Valkyrie sandboxes | one small Modal container per task (1 CPU, 1 GB) for about 1 min each, plus a one-time image build per task |
| generator | one DeepSeek V4.1 Flash call per pair (text-only brief to HTML) |

Ask before any run over about 500 calls.

## Limitations

- **Small n.** 60 pairs, one per site (minimal.gallery style). CIs are wide.
  The sites are not a random sample of the web, and the designer pages are the kind of
  minimal, art-directed pages that differ most from generic AI output.
- **One generator, one brief format.** The AI pages come from one cheap text-only model with no visual
  feedback. A stronger generator, or one that sees screenshots, would close the gap.
- **Detectable non-design cues.** Even after QA, AI pages can differ in length, missing assets,
  placeholder imagery or copy handling. A judge may be spotting rendering artifacts
  rather than design quality. `labels.csv` `main_tell` measures how often humans relied on such cues.
- **Logos removed.** The original pages lose their logos, so they are not exactly what users see.
- **Images are downscaled** to 720 px wide and cut at 4,000 px, the same for every judge and for humans.
- **"Designer page = better" is an assumption** behind the `ship` key. Pairs that labelers rate `gap = none`
  are dropped from the headline numbers.
- **Three human labellers.** One is on the team and used the game, which shows the answer after each pick; the
  other two used the offline sheet with no feedback. None were blind to the project's hypothesis.
