# Do models know good design when they see it?

*Team 59 · Design track · Frontier AI Evals hackathon, Dec 5 2026.*

> **Status: results so far.** 60 kept pairs × 2 prompts × 2 orders × 2 judges = 480 model trials on Valkyrie,
> plus two human labellers (`designer1`, `designer2`) on all 60 pairs. More labellers can be added
> (`uv run analyze.py` regenerates every table).

**TL;DR.** Shown a designer's page and an AI recreation of the same content, Kimi K3.1 Pro picks out the designer's
page 89% of the time, slightly more often than our two human labellers (84% pooled). GLM 5.4 gets 73%. But asked
which page they would **ship**, both models are at chance (55% and 47%). Recognising designer work does not make
them prefer it.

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
- **Human labels.** Two labellers saw the same screenshot pairs side by side, with sides randomised by a fixed seed
  (`labeling/key.csv`). For each pair they picked the page they thought the designer made, rated the gap
  (`clear` / `subtle` / `none`) and named the main tell (`layout`, `type`, `colour`, `imagery`, `copy`, `other`).
  `designer1` used the labelling game, which reveals the answer after each pick; `designer2` used the offline sheet,
  which never shows answers. A pair counts as `none` (dropped) if most labellers said so, `clear` if all said
  clear, and `subtle` otherwise. No pair reached a `none` majority, so all 60 stay in.
- **Grading** is pure code. The key comes from how each pair was built, so no LLM judge is needed.
  A malformed answer counts as wrong.
- **Harness.** Each trial is a Valkyrie task (`design-perception/clean60`) run by a one-call vision agent
  (`design-judge`) at temperature 0, on Modal Model APIs.

## Results

All 60 pairs.

| | which did a designer make? (origin) | which would you ship? | picks AI page to ship |
|---|---|---|---|
| Humans (2 labellers, pooled) | 0.84 [0.78, 0.91] | – | – |
| – `designer1` | 0.88 (53 / 60) | – | – |
| – `designer2` | 0.80 (48 / 60) | – | – |
| Kimi K3.1 Pro | **0.89** [0.82, 0.96] | 0.55 [0.44, 0.67] | 0.45 [0.33, 0.57] |
| GLM 5.4 | 0.73 [0.64, 0.82] | 0.47 [0.35, 0.58] | 0.53 [0.42, 0.65] |

By gap tier (32 pairs both labellers called `clear`, 28 `subtle`):

| | origin, clear | origin, subtle | ship, clear | ship, subtle |
|---|---|---|---|---|
| Humans (pooled) | 0.83 | 0.86 | – | – |
| Kimi K3.1 Pro | 0.91 | 0.88 | 0.56 | 0.54 |
| GLM 5.4 | 0.80 | 0.66 | 0.50 | 0.43 |

95% bootstrap CIs over pairs (1,000 resamples). Chance is 0.50. Model rows pool both orders (2 trials per pair);
the human row pools both labellers (2 picks per pair). Full table (order consistency, position bias, Brier,
malformed rate) and chart: `results/valkyrie-60/`.

![accuracy](results/valkyrie-60/accuracy.png)

**Findings**

1. **Kimi is at least as good as our humans at spotting designer work.** 89% vs 84% pooled (88% and 80% per
   labeller), with 83% of pairs right in both orders. GLM 5.4 is clearly above chance (73%) but weaker, especially
   on subtle pairs (66%).
2. **Neither model prefers the designer page when asked to ship.** Ship accuracy is 55% (Kimi) and 47% (GLM); both CIs
   include 0.50, and that holds on clear pairs too (56% and 50%). There is no reliable pull toward the AI page either
   (AI preference 0.45 and 0.53). The pilot's "judges would ship the AI page" (10 pairs: 80% / 65%) did not survive
   more data.
3. **Different judges miss different pairs.** The two labellers agree on 43 of 60 picks, and both are wrong on only 1
   pair (one `designer1` rated `none`); at least one of them is right on 59 of 60. Kimi got every pair `designer1`
   missed right in both orders, and overlaps with `designer2`'s 12 misses on only 2.
4. **What humans look at.** Pooled over both labellers, the main tell was layout on 53 of 120 labels, imagery on
   27, colour on 26 and type on 12. The labellers agree on the gap rating for 30 of 60 pairs and on the tell for
   23, so "what gives it away" is less consistent than "which one is the designer's".
5. **Replicates across harnesses.** Stream B's local runner on the same 60 pairs got GLM 0.72 / 0.51 and Kimi
   0.92 / 0.56 (origin / ship), within a few points of the Valkyrie run (0.73 / 0.47 and 0.89 / 0.55).
6. **Not a name shortcut.** The earlier 29-pair captures hid the site name on the designer page only, which left a
   clue (the AI page said "Brand"). All pairs were re-captured with the real name on both pages. Kimi's origin
   accuracy barely moved (0.90 to 0.89) and GLM's rose (0.59 to 0.73).

**What the judges say.** Each trial's reasons were checked for keywords (all 60 pairs):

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
"hierarchy" whichever page it picks, so shipping becomes a readability call that the generic page wins about
half the time.

## Caveats

- **Two human labellers.** `designer1` is on the team, and the labelling game showed the
  answer after each pick, so later picks may have benefited from feedback. `designer2` used the offline sheet with
  no feedback and scored lower (80% vs 88%). Five of `designer2`'s rows have no gap rating; their picks still count.
  Treat 84% as a rough baseline.
- **The `ship` key assumes the designer page is better.** Both labellers called the gap `clear` on 32 of 60 pairs
  but were not asked which page to ship, so "chance on ship" could partly reflect real disagreement about
  which page is better.
- **n = 60 pairs, one per site**, from minimal, art-directed sites (minimal.gallery style), and one cheap
  text-only generator. Not a random sample of the web; a stronger or screenshot-aware generator would narrow the gap.
- **Empty replies.** 17 of 480 answers (12 GLM, 5 Kimi, all `origin`) came back empty because the model used
  the whole 8,192-token budget on reasoning, and one more Kimi answer did not parse. All count as wrong, so origin
  accuracy is slightly understated.
- **Position bias.** GLM prefers whichever page is shown as A (0.58 on origin). Running both orders cancels this
  out of the accuracy numbers.
- **Non-design cues.** Judges may still pick up length, missing imagery or copy differences that QA did not catch.
  See README → Limitations.

## Next

1. More blind labellers (a third designer is labelling now), ideally from outside the team and without answer feedback, and a "which would
   you ship?" human question to test the `ship` key.
2. A third judge (for example a Qwen VL model), and more reasoning budget to remove the empty replies.
3. Video: one example pair, the chart, and the headline (Kimi spots designer work 89%, humans 84%; would ship it: 55%).

## Reproduce

See `README.md`. Valkyrie runs on dataset `design-perception/clean60@1` (built from `stream-a-pairs` `3b53c23`):

- Full run: `fcf71acc-af5e-4e12-af19-fe3f7957b0b7` (GLM 5.4) and `189429fb-5d09-4b59-8da7-a060dc3fd8f7` (Kimi K3.1 Pro).
- Superseded 29-pair run on `design-perception/all@1` (old captures): `48c3d8ba-…` (GLM) and `69357012-…` (Kimi).
- Pilot on `design-perception/pilot@2`: `d51bb65a-…` and `6a060e80-…`.

Export the runs with `uv run valkyrie/export_run.py <run ids>`, then run `uv run analyze.py`.
