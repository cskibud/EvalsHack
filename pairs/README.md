# Pairs: designer page vs AI recreation of the same content

Each folder is one matched pair. The designer page is a real site. The AI page was generated from that
site's content (text, images, section order) without seeing the screenshot, so the two pages differ in design
and as little else as possible. Only folders whose `meta.json` has `"kept": true` belong in the eval (60 pairs).

## Folder layout

| file | what |
|---|---|
| `original.png` | designer page, 1440 px wide, full page, capped at 8000 px tall |
| `ai.png` | AI page, captured the same way |
| `original.html` | designer page HTML as loaded (source of the brief) |
| `ai.html` | generator output |
| `brief.json` | content brief given to the generator: navigation, ordered text and image blocks, image URLs |
| `generator_prompt.txt` | exact prompt sent to the generator |
| `meta.json` | URL, page type, capture date, display name, screenshot heights, blank fractions, length ratio, generator model and usage, `kept`, `qa_notes` |

## How the pairs were made

1. **Sources.** 180 seed URLs (`seeds.csv`) from minimal.gallery: small studios, agencies, portfolios, shops,
   foundries. Famous brands were left out on purpose (see the recognition check below).
2. **Capture** (`scripts/capture.py`). Headless Chromium, 1440Ã—900 viewport, device scale 1. Wait for network idle
   (falling back to `load`), scroll slowly to the bottom so lazy and scroll-reveal content loads, hide
   cookie banners and pop-ups, then take a full-page screenshot capped at 8000 px. Pages that showed a bot
   check or had almost no text were rejected.
3. **Brief** (`scripts/extract_brief.py`). The page's visible text blocks, images (up to 12) and navigation, in
   order, capped at 6000 characters. The site's name is replaced by the placeholder "Brand".
4. **Generate** (`scripts/generate_ai.py`). DeepSeek V4.1 Flash (`deepseek-ai/DeepSeek-V4.1-Flash-1017`, Modal
   Model API), temperature 0.7, reasoning off. The prompt asks for one polished single-page HTML file with inline
   CSS that uses the text exactly, the listed images only, at 1440 px. It is a deliberately plain "make a
   website" prompt, which is what a generic AI page looks like.
5. **Render** (`scripts/render.py`). `ai.html` is captured exactly like the original. The placeholder
   "Brand" is replaced with the site's real display name, so **the same name appears on both pages**.
   An earlier version hid the name and logos on the designer side only; that left a shortcut (whichever page
   said "Brand" was the original), so it was dropped and every pair was re-captured.
6. **QA** (`scripts/qa.py`). A pair is kept when both screenshots exist, the designer page is not mostly blank
   (blank fraction â‰¤ 0.4), and the AI page's height is 0.7â€“1.3Ã— the designer page's. Manual overrides go in
   `qa_overrides.csv` (none so far). `scripts/pipeline.py` runs steps 2â€“6 end to end and skips single-screen
   designer pages (captured height < 1800 px), whose AI recreation is never the same length.

## Counts

| stage | pairs |
|---|---|
| seed URLs | 180 |
| captured | 173 (7 blocked by bot checks or failed to load) |
| skipped before generation: blank or single-screen designer page | 67 |
| generated, dropped for length mismatch | 40 |
| dropped by render check (`qa_overrides.csv`): broken images, image placeholders, duplicated copy, a parked domain | 6 |
| **kept** | **60** |

The render check (`scripts/check_render.py`, `render_check.csv`) loads both pages of every pair and flags
broken images, brief images the AI page skipped, and repeated text blocks. A pilot judge cited "broken image
placeholders" and "duplicated copy", which are rendering failures, not design, so those pairs were dropped.
It also caught a name bug: a brief that read "Brand Studio" rendered as "Diffusion Studio Studio". `render.py`
now folds the name back in properly, and the 11 affected AI pages were re-rendered.

Kept pairs by page type are mostly agency, portfolio and e-commerce sites; see `audit.csv`.

## Checks on the kept set

- **Surface audit** (`AUDIT.md`, `audit.csv`, from `scripts/audit.py`): screenshot heights, blank fractions,
  image counts and visible text on each side, so differences other than design can be spotted.
- **Recognition check** (`RECOGNITION.md`, `recognition.jsonl`, from `scripts/recognition_check.py`): each judge
  is asked, text only, whether it knows the site and what it looks like. Pairs a judge claims to know can be
  removed as a robustness check.
- **Figures** for the write-up and video are in `../figures/` (`scripts/figures.py`).

## Limitations

- One generator and one plain prompt. A stronger generator or a design-focused prompt would make a harder AI
  side, so results describe this kind of AI page, not every kind.
- The brief carries at most 12 images and 6000 characters, so AI pages have fewer images (median 12 `<img>` vs 33)
  and less text (median 0.71Ã— the designer page's visible text, which also counts hidden menus). Image count
  and text density are therefore possible tells; see `AUDIT.md`.
- Screenshots stop at 8000 px, and judges see downscaled images, so details far down long pages are lost.
- The designer side is a live site captured on 2026-12-05; sites change, so the screenshots, not the URLs,
  are the dataset.
- Sources are one gallery with one taste (minimal, editorial). The "designer" side is curated, not average
  human-made web pages.
- Some animated or scroll-driven designer pages lose effects in a static screenshot.

## Use and attribution

The designer screenshots and HTML are third-party websites, captured for non-commercial research on model
perception. Each `meta.json` keeps the source URL and capture date. Contact the team to have a site removed.
