# Do models know good design when they see it?

*Team 59 · Design track · Frontier AI Evals hackathon, Dec 5 2026.*

> **Status: results so far.** 60 kept pairs × 2 prompts × 2 orders × 2 judges = 480 model trials on Valkyrie,
> plus one blind human labeller on all 60 pairs. More labellers can be added (`uv run analyze.py` regenerates
> every table).

**TL;DR.** Shown a designer's page and an AI recreation of the same content, Kimi K3.1 Pro picks out the designer's
page 88% of the time, about as often as our human labeller (89%). GLM 5.4 gets 72%. But asked which page they would
**ship**, both models are at chance (53% and 45%). Recognising designer work does not make them prefer it.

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
- **Human labels.** A labeller saw the same screenshot pairs side by side, sides randomised with a fixed seed, and
  for each picked the page they thought the designer made, rated the gap (`clear` / `subtle` / `none`) and named
  the main tell (`layout`, `type`, `colour`, `imagery`, `copy`, `other`). Pairs rated `none` (4 of 60) are dropped
  from the headline numbers, since there is nothing to see; the gap rating also splits the results into tiers.
- **Grading** is pure code. The key comes from how each pair was built, so no LLM judge is needed.
  A malformed answer counts as wrong.
- **Harness.** Each trial is a Valkyrie task (`design-perception/clean60`) run by a one-call vision agent
  (`design-judge`) at temperature 0, on Modal Model APIs.

## Results

Headline numbers use the 56 pairs the labeller saw a gap in (4 rated `none` are dropped).

| | which did a designer make? (origin) | which would you ship? | picks AI page to ship |
|---|---|---|---|
| Human labeller | **0.89** [0.80, 0.96] | – | – |
| Kimi K3.1 Pro | **0.88** [0.80, 0.94] | 0.53 [0.41, 0.65] | 0.47 [0.36, 0.61] |
| GLM 5.4 | 0.72 [0.62, 0.82] | 0.45 [0.34, 0.57] | 0.55 [0.44, 0.68] |

By gap tier (pairs: 44 clear, 12 subtle):

| | origin, clear | origin, subtle | ship, clear | ship, subtle |
|---|---|---|---|---|
| Human labeller | 0.86 | 1.00 | – | – |
| Kimi K3.1 Pro | 0.90 | 0.83 | 0.52 | 0.54 |
| GLM 5.4 | 0.76 | 0.58 | 0.47 | 0.38 |

95% bootstrap CIs over pairs (1,000 resamples). Chance is 0.50. Model rows pool both orders (2 trials per pair).
Full table (order consistency, position bias, Brier, malformed rate) and chart: `results/valkyrie-60/`.

![accuracy](results/valkyrie-60/accuracy.png)

**Findings**

1. **Kimi matches a human at spotting designer work.** 88% vs 89% on origin, and 82% of pairs right in both
   orders. GLM 5.4 is clearly above chance (72%) but weaker, especially on subtle pairs (58%).
2. **Neither model prefers the designer page when asked to ship.** Ship accuracy is 53% (Kimi) and 45% (GLM); both CIs
   include 0.50. There is no reliable pull toward the AI page either (AI preference 0.47 and 0.55). The
   pilot's "judges would ship the AI page" (10 pairs: 80% / 65%) did not survive more data.
3. **Models and the human miss different pairs.** The labeller got 7 pairs wrong, 6 of them rated `clear`. Kimi got
   all 7 right in both orders. Kimi's own misses are on pairs the labeller got right.
4. **What the human looked at.** The main tell was layout on 31 of 60 pairs, colour on 15, imagery on 7, type on 6
   and copy on 1. The labeller was right on every type and imagery pair, and missed 5 of 31 layout pairs.
5. **Replicates across harnesses.** Stream B's local runner on the same 60 pairs got GLM 0.72 / 0.51 and Kimi
   0.92 / 0.56 (origin / ship, all 60 pairs), within a few points of the Valkyrie run (0.73 / 0.47 and 0.89 / 0.55).
6. **Not a name shortcut.** The earlier 29-pair captures hid the site name on the designer page only, which left a
   clue (the AI page said "Brand"). All pairs were re-captured with the real name on both pages. Kimi's origin
   accuracy barely moved (0.90 to 0.89 on all pairs) and GLM's rose (0.59 to 0.73).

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

- **One human labeller.** They are on the team, not blind to the hypothesis, and the labelling game revealed the
  answer after each pair, so later picks may have benefited from feedback. Treat 89% as a rough baseline.
- **The `ship` key assumes the designer page is better.** The labeller rated the gap `clear` on 44 of 60 pairs
  but was not asked which page to ship, so "chance on ship" could partly reflect real disagreement about
  which page is better.
- **n = 60 pairs, one per site**, from minimal, art-directed sites (minimal.gallery style), and one cheap
  text-only generator. Not a random sample of the web; a stronger or screenshot-aware generator would narrow the gap.
- **Empty replies.** 17 of 480 answers (12 GLM, 5 Kimi, all `origin`) came back empty because the model used
  the whole 8,192-token budget on reasoning, and one more Kimi answer did not parse. All count as wrong, so origin
  accuracy is slightly understated.
- **Position bias.** GLM prefers whichever page is shown as A (0.59 on origin). Running both orders cancels this
  out of the accuracy numbers.
- **Non-design cues.** Judges may still pick up length, missing imagery or copy differences that QA did not catch.
  See README → Limitations.

## Next

1. More blind labellers, ideally designers outside the team who don't see answers until the end, and a "which would
   you ship?" human question to test the `ship` key.
2. A third judge (for example a Qwen VL model), and more reasoning budget to remove the empty replies.
3. Video: one example pair, the chart, and the headline (Kimi spots designer work 88%, human 89%; would ship it: 53%).

## Reproduce

See `README.md`. Valkyrie runs on dataset `design-perception/clean60@1` (built from `stream-a-pairs` `3b53c23`):

- Full run: `fcf71acc-af5e-4e12-af19-fe3f7957b0b7` (GLM 5.4) and `189429fb-5d09-4b59-8da7-a060dc3fd8f7` (Kimi K3.1 Pro).
- Superseded 29-pair run on `design-perception/all@1` (old captures): `48c3d8ba-…` (GLM) and `69357012-…` (Kimi).
- Pilot on `design-perception/pilot@2`: `d51bb65a-…` and `6a060e80-…`.

Export the runs with `uv run valkyrie/export_run.py <run ids>`, then run `uv run analyze.py`.
