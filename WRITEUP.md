# Do models know good design when they see it? (draft)

*Team 59 · Design track · Frontier AI Evals hackathon, Dec 5 2026.*

> **Status: pilot only.** The numbers below come from the 10-pair pilot, run on Valkyrie with 2 judges
> (80 trials). The full run (about 30 pairs) and human labels are still to come. Regenerate the table with
> `uv run analyze.py` and replace this section once `results/summary.md` covers every pair.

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

## Pilot results (10 pairs, 2 judges)

| model | variant | trials | accuracy | order-consistent | position bias (A) | AI preference | malformed |
|---|---|---|---|---|---|---|---|
| GLM 5.4 | origin | 20 | 0.45 [0.25, 0.65] | 0.20 [0.00, 0.40] | 0.71 [0.47, 0.93] | – | 0.15 |
| GLM 5.4 | ship | 20 | **0.20** [0.05, 0.35] | 0.00 | 0.60 [0.40, 0.80] | **0.80** [0.65, 0.95] | 0.00 |
| Kimi K3.1 Pro | origin | 20 | **0.85** [0.65, 1.00] | 0.80 [0.60, 1.00] | 0.53 [0.50, 0.59] | – | 0.05 |
| Kimi K3.1 Pro | ship | 20 | 0.35 [0.10, 0.60] | 0.30 [0.12, 0.50] | 0.55 [0.50, 0.65] | 0.65 [0.35, 0.90] | 0.00 |

95% bootstrap CIs over pairs (1,000 resamples). Chance is 0.50. The chart is in `results/accuracy.png`.

**Headline (provisional):**

- Asked which page a designer made, Kimi K3.1 Pro is right 85% of the time.
- Asked which page to *ship*, both judges prefer the **AI recreation**: GLM 5.4 picks it 80% of the time
  and Kimi 65%. Both judges therefore "know" which page is the designed one but would ship the generic one.
- GLM 5.4 cannot tell the pages apart on origin (45%, within chance). It also shows a strong pull toward page A (71%).

The judges' reasons point the same way. In 27 of the `ship` answers that pick the AI page, the reasons
praise its "hierarchy", sometimes alongside "clean". In the `origin` answers that pick the designer page,
the reasons credit it with "art direction" (17), "custom" elements (12) or "bespoke" work (9).

## Caveats

- n = 10 pairs. Every CI is wide, and the GLM origin result is consistent with chance.
- The 4 malformed answers (3 GLM, 1 Kimi) are all replies that used the full 8,192-token budget on
  reasoning and returned no content. They count as wrong.
- No human labels yet. Without `labels.csv` there is no clear/subtle split and no human baseline, and no pairs
  are dropped for "no visible gap". `ship` assumes the designer page is the better one to ship, which
  the labels will test.
- Judges may be responding to non-design cues (length, missing imagery, copy differences) that QA
  did not catch. See README → Limitations.

## Next

1. Full run: all kept pairs × 2 variants × 2 orders × 2 judges (about 240 calls).
2. Human labels from the team and recruited designers: a human baseline and gap tiers.
3. Write the final version of this document from `results/summary.md`, then record the video
   (one example pair, the chart, the headline).

## Reproduce

See `README.md`. The pilot Valkyrie runs are `d51bb65a-8e92-4bf6-95d3-7d9576049ab3` (GLM 5.4) and
`6a060e80-ac45-4ffc-8e8b-9e9bc82f125f` (Kimi K3.1 Pro). Export them with `uv run valkyrie/export_run.py <run ids>`.
