# Do models know good design when they see it? (draft)

*Team 59 · Design track · Frontier AI Evals hackathon, Dec 5 2026.*

> **Status: full run, before human labels.** 29 kept pairs × 2 prompts × 2 orders × 2 judges =
> 232 trials, run on Valkyrie. Gap tiers and the human baseline will be added once `labels.csv` is filled in
> (`uv run analyze.py` regenerates the table).

## The question

Generic AI-generated web pages are everywhere. Can a frontier model tell a page a designer made
from an AI recreation of the *same content*? And when asked which page to **ship**, does it pick the
designer's page?

## Method

- **Pairs.** We captured small, deliberately designed sites (minimal.gallery style; no famous brands)
  as 1440 px full-page screenshots, with the brand name replaced and logos hidden. A text-only generator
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
- **Harness.** Each trial is a Valkyrie task (`design-perception/pilot`) run by a one-call vision agent
  (`design-judge`) at temperature 0, on Modal Model APIs.

## Results (29 pairs, 2 judges, 232 trials)

| model | variant | trials | accuracy | order-consistent | position bias (A) | AI preference | malformed |
|---|---|---|---|---|---|---|---|
| GLM 5.4 | origin | 58 | 0.59 [0.45, 0.72] | 0.41 [0.26, 0.56] | 0.65 [0.57, 0.75] | – | 0.05 |
| GLM 5.4 | ship | 58 | 0.36 [0.22, 0.52] | 0.24 [0.11, 0.35] | 0.59 [0.50, 0.67] | 0.64 [0.48, 0.78] | 0.00 |
| Kimi K3.1 Pro | origin | 58 | **0.90** [0.79, 0.98] | 0.86 [0.76, 0.95] | 0.53 [0.50, 0.57] | – | 0.02 |
| Kimi K3.1 Pro | ship | 58 | **0.47** [0.31, 0.62] | 0.34 [0.21, 0.47] | 0.62 [0.55, 0.71] | 0.53 [0.36, 0.69] | 0.00 |

95% bootstrap CIs over pairs (1,000 resamples). Chance is 0.50. The chart is in `results/accuracy.png`.

**Headline:**

- **Models can recognise designer work, but that doesn't make them choose it.** Asked which page a designer made,
  Kimi K3.1 Pro is right 90% of the time, and 86% of pairs are right in both orders. Asked which page to *ship*, the
  same model is at chance (47%). It picks the AI page about as often as the designer's.
- GLM 5.4 is weaker on origin (59%; the CI touches chance). On `ship` it leans toward the AI page
  (64% AI preference; the CI is 0.48–0.78, so this is suggestive, not significant). It also prefers whichever
  page is shown as A (65% on origin).
- The pilot (10 pairs) suggested a stronger pull toward the AI page (GLM 80%, Kimi 65%). With 29 pairs, that shrinks to
  a lean for GLM and nothing for Kimi.

**What the judges say.** Each trial's reasons were checked for keywords:

| answer | most common terms | count |
|---|---|---|
| `origin`, picked the designer page | "art direction" | 46 / 86 |
| | "custom" | 31 / 86 |
| `ship`, picked the AI page | "hierarchy" | 65 / 68 |
| | "readability" | 44 / 68 |

On `ship`, the judges reward the AI page for being generic and easy to scan, which is exactly what makes it
recognisable as non-designer work on `origin`.

## Caveats

- n = 29 pairs from about 20 seed sites. The CIs are wide, and only Kimi's origin result and GLM's ship accuracy are
  clearly away from chance.
- 4 of the 232 answers (3 GLM, 1 Kimi) are empty: the model spent the whole 8,192-token budget on
  reasoning. They count as wrong.
- No human labels yet. Without them there is no clear/subtle split and no human baseline, and no pairs are
  dropped for "no visible gap". The `ship` key assumes the designer page is the one to ship, which the labels will test.
- Judges may be responding to non-design cues (length, missing imagery, copy differences) that QA
  did not catch. See README → Limitations.

## Next

1. Human labels from the team and recruited designers: a human baseline and gap tiers. Then rerun `analyze.py`.
2. A third judge (for example a Qwen VL model), if time allows.
3. Video: one example pair, the chart, and the headline (recognises designer work: 90%; would ship it: 47%).

## Reproduce

See `README.md`. Valkyrie runs on dataset `design-perception/all@1`:

- Full run: `48c3d8ba-a1c4-4df5-bbb1-d1a068c4066e` (GLM 5.4) and `69357012-7416-426a-85fc-839a620b6f24` (Kimi K3.1 Pro).
- Pilot on `design-perception/pilot@2`: `d51bb65a-…` and `6a060e80-…`.

Export the runs with `uv run valkyrie/export_run.py <run ids>`, then run `uv run analyze.py`.
