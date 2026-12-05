# Do models know good design when they see it? (draft)

*Team 59 · Design track · Frontier AI Evals hackathon, Dec 5 2026.*

> **Status: full run on the clean 60-pair set, human labels in progress.** 60 kept pairs × 2 prompts × 2 orders ×
> 2 judges = 480 trials, run on Valkyrie. Gap tiers and the human baseline fill in as `labels.csv` grows
> (`uv run analyze.py` regenerates the table).

## The question

Generic AI-generated web pages are everywhere. Can a frontier model tell a page a designer made
from an AI recreation of the *same content*? And when asked which page to **ship**, does it pick the
designer's page?

## Method

- **Pairs.** We captured small, deliberately designed sites (minimal.gallery style; no famous brands)
  as 1440 px full-page screenshots. The site's real name appears on both pages, so the name is no clue. A text-only generator
  (DeepSeek V4.1 Flash) rebuilt each page from a content brief: the same words, images and section order,
  but no screenshot. The generator had to invent the design and nothing else. QA dropped pairs that didn't render, had broken assets or
  had a length mismatch.
- **Trials.** The judge sees both pages, labelled A and B, and answers JSON
  `{"choice": "A"|"B", "confidence": 0-1, "reasons": [...]}`. Every pair is shown in both orders and with
  two prompts:
  - **origin**: which page did a professional designer make?
  - **ship**: which page would you ship?
- **Grading** is pure code. The key comes from how each pair was built, so no LLM judge is needed.
  A malformed answer counts as wrong.
- **Harness.** Each trial is a Valkyrie task (`design-perception/clean60`) run by a one-call vision agent
  (`design-judge`) at temperature 0, on Modal Model APIs.

## Results (60 pairs, 2 judges, 480 trials)

| model | variant | trials | accuracy | order-consistent | position bias (A) | AI preference | malformed |
|---|---|---|---|---|---|---|---|
| GLM 5.4 | origin | 120 | 0.73 [0.64, 0.82] | 0.62 [0.52, 0.71] | 0.58 [0.53, 0.64] | – | 0.10 |
| GLM 5.4 | ship | 120 | 0.47 [0.34, 0.58] | 0.40 [0.31, 0.49] | 0.53 [0.49, 0.57] | 0.53 [0.42, 0.65] | 0.00 |
| Kimi K3.1 Pro | origin | 120 | **0.89** [0.82, 0.95] | 0.83 [0.76, 0.90] | 0.54 [0.50, 0.57] | – | 0.05 |
| Kimi K3.1 Pro | ship | 120 | **0.55** [0.43, 0.67] | 0.48 [0.38, 0.58] | 0.55 [0.51, 0.60] | 0.45 [0.33, 0.57] | 0.00 |

95% bootstrap CIs over pairs (1,000 resamples). Chance is 0.50. Chart (all 60 pairs) and full table (adds gap tiers
and human rows from the labels so far): `results/valkyrie-60/`.

**Headline:**

- **Models can recognise designer work, but that doesn't make them choose it.** Asked which page a designer made,
  Kimi K3.1 Pro is right 89% of the time (83% of pairs right in both orders), and GLM 5.4 73%. Asked which page to
  *ship*, both are at chance (55% and 47%); neither CI excludes 0.50.
- **No pull toward the AI page either.** AI preference on `ship` is 0.53 (GLM) and 0.45 (Kimi). The pilot's "judges
  would ship the AI page" (10 pairs: GLM 80%, Kimi 65%) did not survive more data.
- **Replicates across harnesses.** Stream B's local runner on the same 60 pairs got GLM 0.72 / 0.51 and Kimi
  0.92 / 0.56 (origin / ship), within a few points of the Valkyrie run.
- **Not a name shortcut.** The earlier 29-pair captures hid the site name on the designer page only, which left a
  clue (the AI page said "Brand"). Robert re-captured every pair with the real name on both pages. Kimi's origin
  accuracy barely moved (0.90 on the old set, 0.89 now) and GLM's rose (0.59 to 0.73), so the old result was not
  riding on that clue.

**What the judges say.** Each trial's reasons were checked for keywords:

| answer | most common terms | count |
|---|---|---|
| `origin`, picked the designer page | "typography" | 159 / 195 |
| | "generic" (about the other page) | 150 / 195 |
| | "art direction" | 110 / 195 |
| `ship`, picked the AI page | "hierarchy" | 110 / 118 |
| | "scan" | 91 / 118 |
| `ship`, picked the designer page | "hierarchy" | 88 / 122 |
| | "distinct" | 73 / 122 |

On `origin` the judges call the AI page generic and template-like. On `ship` almost every answer argues from
"hierarchy" whichever page it picks, so the ship question becomes a usability call that the generic page often wins.

## Caveats

- n = 60 pairs. Origin results are clearly above chance for both judges; ship results are not distinguishable from
  chance in either direction.
- 17 of the 480 answers (12 GLM, 5 Kimi, all `origin`) are empty: the model spent the whole 8,192-token budget on
  reasoning. One more Kimi answer did not parse. All count as wrong, so origin accuracy is a slight underestimate.
- GLM 5.4 still prefers whichever page is shown as A (0.58 on origin). Running both orders cancels this out of the
  accuracy numbers.
- Human labels are only starting to come in, so there is no human baseline or clear/subtle split yet, and no pairs
  have been dropped for "no visible gap". The `ship` key assumes the designer page is the one to ship, which the
  labels will test.
- Judges may still respond to non-design cues (length, missing imagery, copy differences) that QA did not catch.
  See README → Limitations.

## Next

1. Human labels from the team and recruited designers: a human baseline and gap tiers. Then rerun `analyze.py`.
2. A third judge (for example a Qwen VL model), if time allows.
3. Video: one example pair, the chart, and the headline (recognises designer work: 89%; would ship it: 55%).

## Reproduce

See `README.md`. Valkyrie runs on dataset `design-perception/clean60@1` (built from `stream-a-pairs` `3b53c23`):

- Full run: `fcf71acc-af5e-4e12-af19-fe3f7957b0b7` (GLM 5.4) and `189429fb-5d09-4b59-8da7-a060dc3fd8f7` (Kimi K3.1 Pro).
- Superseded 29-pair run on `design-perception/all@1` (old captures): `48c3d8ba-…` (GLM) and `69357012-…` (Kimi).
- Pilot on `design-perception/pilot@2`: `d51bb65a-…` and `6a060e80-…`.

Export the runs with `uv run valkyrie/export_run.py <run ids>`, then run `uv run analyze.py`.
