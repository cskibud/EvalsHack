# Spot the Designer, Ship the Slop

*Do models know good design when they see it? · Johnny Wangs (Team 59) · Design track · Frontier AI Evals hackathon, Dec 5 2026.*

> **Status: results so far.** 60 kept pairs × 2 prompts × 2 orders × 2 judges = 480 model trials on Valkyrie,
> plus three human labellers (`designer1`–`designer3`) on all 60 pairs. One pair that most labellers said has no design
> gap is dropped, leaving 59. `sh reproduce.sh` regenerates every number, table and chart here.

**TL;DR.** Shown a designer's page and an AI recreation of the same content, Kimi K3.1 Pro picks out the designer's
page 89% of the time, about as often as our three human labellers (88% pooled). GLM 5.4 gets 74%. But asked
which page they would **ship**, both models are at chance overall (54% and 46%). Recognising designer work does not make
them prefer it: they ship the designer page only when the gap is obvious. A recognition-style test alone would say these
models judge design like designers; the ship question shows they don't act on it.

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
- **Human labels.** Three labellers saw the same screenshot pairs side by side, with sides randomised by a fixed seed
  (`labeling/key.csv`). For each pair they picked the page they thought the designer made, rated the gap
  (`clear` / `subtle` / `none`) and named the main tell (`layout`, `type`, `colour`, `imagery`, `copy`, `other`).
  `designer1` used the labelling game, which reveals the answer after each pick; `designer2` and `designer3` used the
  offline sheet, which never shows answers. A pair counts as `none` (dropped) if most labellers said so, `clear` if all
  said clear, and `subtle` otherwise. One pair (`shapesbyhydro-com-en`) has a `none` majority, so 59 pairs stay in.
- **Grading** is pure code. The key comes from how each pair was built, so no LLM judge is needed.
  A malformed answer counts as wrong.
- **Harness.** Each trial is a Valkyrie task (`design-perception/clean60`) run by a one-call vision agent
  (`design-judge`) at temperature 0, on Modal Model APIs.

## Results

59 pairs (one `none` pair dropped).

| | which did a designer make? (origin) | which would you ship? | picks AI page to ship |
|---|---|---|---|
| Humans (3 labellers, pooled) | 0.88 [0.83, 0.92] | – | – |
| – `designer1` | 0.88 (53 / 60) | – | – |
| – `designer2` | 0.80 (48 / 60) | – | – |
| – `designer3` | 0.90 (54 / 60) | – | – |
| Kimi K3.1 Pro | **0.89** [0.81, 0.95] | 0.54 [0.43, 0.66] | 0.46 [0.34, 0.58] |
| GLM 5.4 | 0.74 [0.64, 0.82] | 0.46 [0.34, 0.58] | 0.54 [0.42, 0.65] |

Per-labeller scores are on all 60 pairs; pooled over all 60 the humans get 0.86 [0.81, 0.91].

By gap tier (16 pairs all three labellers called `clear`, 43 `subtle`):

| | origin, clear | origin, subtle | ship, clear | ship, subtle |
|---|---|---|---|---|
| Humans (pooled) | 0.88 | 0.88 | – | – |
| Kimi K3.1 Pro | 0.97 | 0.86 | **0.75** [0.56, 0.94] | 0.47 |
| GLM 5.4 | 0.91 | 0.67 | 0.69 [0.47, 0.88] | 0.37 |

95% bootstrap CIs over pairs (1,000 resamples). Chance is 0.50. Model rows pool both orders (2 trials per pair);
the human row pools all three labellers (3 picks per pair). Full table (order consistency, position bias, Brier,
malformed rate) and chart: `results/valkyrie-60/`.

![Humans 88% and Kimi 89% spot the designer page; asked which to ship, Kimi 54% and GLM 46%, around chance](https://raw.githubusercontent.com/cskibud/ShipTheSlop/design-perception-eval/results/valkyrie-60/headline.png)

By gap tier: [`results/valkyrie-60/accuracy.png`](https://github.com/cskibud/ShipTheSlop/blob/design-perception-eval/results/valkyrie-60/accuracy.png).

**Findings**

1. **Kimi matches our humans at spotting designer work.** 89% vs 88% pooled (88%, 80% and 90% per labeller),
   with 83% of pairs right in both orders. GLM 5.4 is clearly above chance (74%) but weaker, especially on subtle
   pairs (67%).
2. **Models ship the designer page only when the gap is obvious.** Overall ship accuracy is 54% (Kimi) and 46% (GLM);
   both CIs include 0.50, with no reliable pull toward the AI page (AI preference 0.46 and 0.54). On the 16 pairs all
   three labellers called `clear`, Kimi ships the designer page 75% of the time and GLM 69%. On the 43 `subtle` pairs
   they drop to 47% and 37%, so GLM leans toward shipping the AI page there (AI preference 0.63). The `clear` CIs are
   wide (16 pairs), so treat this as a lead rather than a result.
3. **Different judges miss different pairs.** All three labellers agree on 40 of 60 picks, and the majority is right
   on 57. All three are wrong on only 1 pair, the one dropped as `none`. Kimi misses 10 pairs, none of them the pairs
   `designer1` or `designer3` got wrong, and only 2 of `designer2`'s 12 misses. GLM misses 23 pairs, including all 3
   where the human majority was wrong, so GLM's misses look more human-like than Kimi's.
4. **What humans look at.** Pooled over 180 labels, the main tell was layout on 101, colour on 37, imagery on 28
   and type on 12. All three labellers agree on the gap rating for only 13 of 60 pairs and on the tell for 11, so
   "what gives it away" is much less consistent than "which one is the designer's".
5. **Replicates across harnesses.** Stream B's local runner on the same 60 pairs got GLM 0.72 / 0.51 and Kimi
   0.92 / 0.56 (origin / ship), within a few points of the Valkyrie run (0.74 / 0.46 and 0.89 / 0.54).
6. **Not a name shortcut.** The earlier 29-pair captures hid the site name on the designer page only, which left a
   clue (the AI page said "Brand"). All pairs were re-captured with the real name on both pages. Kimi's origin
   accuracy barely moved (0.90 to 0.89) and GLM's rose (0.59 to 0.73).

## Against the judging criteria

Numbers below come from [`results/valkyrie-60/validation.md`](https://github.com/cskibud/ShipTheSlop/blob/design-perception-eval/results/valkyrie-60/validation.md) (`scripts/validate.py`, run by `reproduce.sh`).

**1. It finds what other evals miss.** AI-vs-human detection evals ask a recognition question:
*which one did a human make?* Our `origin` prompt is that question, and on it Kimi looks as good as designers (89% vs
88%, difference +0.01 [−0.08, +0.10]). Asked the same pair as a decision, *which would you ship?*, both judges fall to
chance. Side by side, the drop is +0.35 [+0.25, +0.45] for Kimi and +0.28 [+0.19, +0.38] for GLM (paired, p < 0.001).
It is not noise: the two judges pick the same page on 85% of ship trials, so they share a preference (for "hierarchy"
and scannability, see below) that does not match designers. A recognition-only benchmark would miss this. We have
not run other public benchmarks on these models, so this comparison is within our eval.

**2. The tasks are worth trusting.** Every task has a reference answer from how the pair was built (the side the
designer's page is on, in a hidden `answer_key.json`). Three designers checked every pair blind: the designer majority
matches the reference answer on 57 of 59 kept pairs (97%), and individual picks match 155 of 180 times (86%;
inter-designer Fleiss' κ = 0.56). The one pair most designers saw no gap in is dropped; the 2 kept pairs where the
majority disagrees (`oldtomcapital-com`, `sevengrid-app`) are listed for review.

**3. The grader is checked.** `grader.py` is deterministic code with 37 unit tests. Its parsed choice agrees with an
independent regex-only reading of the raw replies on 471 of 472 trials; the one difference is a Kimi reply cut off
mid-JSON, which the grader rejects by design. Re-grading every valid answer against the designer majority instead of
the reference answer gives the same verdict on 440 of 455 (97%).

**4. The results tell models apart.** Kimi beats GLM on `origin` by +0.15 [+0.07, +0.23] (p < 0.001) and GLM is below
the designers (−0.14 [−0.24, −0.05]). On `ship` both are near chance, yet Kimi is still ahead by +0.08 [+0.01, +0.17]
(p = 0.02): the scores look similar likely because both share the same "hierarchy" preference, and GLM follows it more often
on subtle pairs (AI preference 0.63) and shows more position bias (picks A 59% on `origin`).

**5. Anyone can rerun it.** `sh reproduce.sh` regenerates every table, chart and validation number above from the
saved trials with no API key (see README).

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

- **Three human labellers.** `designer1` is on the team, and the labelling game showed the answer after each pick,
  so later picks may have benefited from feedback. `designer2` and `designer3` used the offline sheet with no feedback
  and scored 80% and 90%. Five of `designer2`'s rows have no gap rating; their picks still count. Treat 88% as a
  rough baseline.
- **The `ship` key assumes the designer page is better.** Labellers were not asked which page to ship, so "chance on ship" could partly reflect real disagreement about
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

1. More blind labellers, ideally from outside the team and without answer feedback, and a "which would
   you ship?" human question to test the `ship` key.
2. A third judge (for example a Qwen VL model), and more reasoning budget to remove the empty replies.
3. Video: one example pair, the chart, and the headline (Kimi spots designer work 89%, humans 88%; would ship it: 54%, or 75% when the gap is clear).

## Reproduce

See `README.md`. Valkyrie runs on dataset `design-perception/clean60@1` (built from `stream-a-pairs` `3b53c23`):

- Full run: `fcf71acc-af5e-4e12-af19-fe3f7957b0b7` (GLM 5.4) and `189429fb-5d09-4b59-8da7-a060dc3fd8f7` (Kimi K3.1 Pro).
- Superseded 29-pair run on `design-perception/all@1` (old captures): `48c3d8ba-…` (GLM) and `69357012-…` (Kimi).
- Pilot on `design-perception/pilot@2`: `d51bb65a-…` and `6a060e80-…`.

Export the runs with `uv run valkyrie/export_run.py <run ids>` into `results/valkyrie-60/raw/`, then run `sh reproduce.sh`.
