# WikiSARD: synthetic Arabic document pages with exact ground truth

Code for the WikiSARD paper idea (see the [WikiSARD guide](https://serrysibaee.github.io/team-guides/?p=papers/01_WikiSARD)). We generate realistic Arabic pages (text, tables, charts) with code, so we know the **exact** answer for everything on the page: every word and its box, every table cell, every chart value, and question-answer pairs. Then we use them to test and train OCR / vision-language models.

```
article → table (cells verified) → chart + data → HTML (Jinja2) → PDF (Chromium) → PNG → [scan-like degradation]
                                                                ↘ block + word boxes → QA → validation → page.json
```

**Team:** start with [docs/TEAM_PLAN.md](docs/TEAM_PLAN.md) (setup, who does what, step-by-step tasks with code).
**All the things we can vary:** [docs/VARIATIONS.md](docs/VARIATIONS.md).
**Rendering engines (HTML now; SVG charts and LaTeX next):** [docs/VARIATIONS.md §11](docs/VARIATIONS.md#11-rendering-engines-html-svg-latex).

## Quick start

```bash
uv venv .venv --python 3.11            # or: python3.11 -m venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m playwright install chromium

.venv/bin/python make_example_page.py                                        # defaults → output/example_000
.venv/bin/python make_example_page.py --set chart_type=pie --set columns=3 --out output/try
.venv/bin/python make_example_page.py --random-style --seed 7 --out output/random_7
.venv/bin/python run_experiment.py --vary table_style                         # compare all values → grid.jpg
.venv/bin/python run_experiment.py --random 30                                # pass rate on random styles
```

Every style variable, its values and its owner are in `configs/style_space.yaml`. `--set key=value` fixes one variable; `--random-style` samples all variables marked `done`.

## Files

| Path | What |
|------|------|
| `make_example_page.py` | The pipeline: blocks → render → measure → QA → validate → `page.json`. `generate()` makes one page |
| `run_experiment.py` | Vary one variable (or everything at random) over many pages → `summary.csv` + `grid.jpg` |
| `configs/style_space.yaml` | All variables: values, default, owner (P1–P4), status (done / todo) |
| `variations/text.py` | **P1** numerals, punctuation, diacritics, tatweel, English terms |
| `variations/wiki_source.py` | **P1** Arabic Wikipedia → article format (tested on real articles) |
| `variations/layout.py` | **P2** page sizes, colour themes, contrast, template values |
| `variations/tables_charts.py` | **P3** table extraction + verification, chart drawing |
| `variations/degrade.py` | **P4** scan-like degradation that moves boxes with the pixels |
| `variations/style.py` | Load the style space, sample a style, constraints |
| `templates/page.html.j2` | A4/A5/Letter RTL page; every block has `data-bid` / `data-type` |
| `fonts/` | Open (OFL) Arabic fonts + `LICENSES.md` |
| `output/` | Example pages (see below) |
| `experiments/` | Experiment results: only `summary.csv`, `grid.jpg` and `RESULTS.md` are committed |

## Example pages in `output/`

| Folder | Style | Validation |
|--------|-------|-----------|
| `example_000` | defaults: Amiri, A4, 2 columns, grid table, bar chart | ✅ passed |
| `example_001` | Scheherazade New, ١٢٣ digits, sepia theme, zebra table, line chart, header + page number | ✅ passed |
| `example_002` | Noto Naskh Arabic, 1 column | ❌ **rejected on purpose**: the font has no `( )` glyphs (fixing it is task P1.1) |
| `example_003` | A5, 1 column, blue theme, horizontal bar chart, tatweel, English terms, **medium degradation**, 200 DPI | ✅ passed |

Each folder has `page.png` (the image), `page.pdf`, `page.json` (the answer key), and `overlay.png` (blocks and words drawn on the page: **always look at this first**). Degraded pages also have `page_degraded.png` and `overlay_degraded.png`. Boxes are `[x0, y0, x1, y1]` in image pixels, with the origin at the top left.

`page.json` contains `style` (every variable), `blocks` (type, box, text / table HTML + cells / chart data), `reading_order`, `words` (text, box, block id), `qa`, `validation` and, for degraded pages, `degraded` (operations + moved boxes).

## The validator

Every page is checked automatically (`page.json → validation`). A page is kept only if all of these pass:

| Check | Catches |
|---|---|
| `text_ok` | Answer-key words ≠ source text, or characters the font can't draw |
| `font_ok` | The browser silently used another font |
| `box_ok` | Word boxes outside their block or the page |
| `table_ok` / `chart_ok` | Table cells not printed / chart drawn with missing glyphs (empty boxes) |
| `color_ok` | Text too low-contrast to read (WCAG) |
| `one_page` / `no_overflow` | Content cut off. The generator first trims paragraphs, then the chart |
| `qa_ok` | A QA answer that is not on the page |

`pdf_text_ok` is only a warning: some fonts render perfectly but extract badly from the PDF.

## Lessons learned (read before changing things)

1. **Word ground truth comes from the browser, not from the PDF.** PDF text extraction splits Arabic words at marks and digits (`ألفًا` → `أل` + `ًفا`). We measure each word in the DOM (`Range.getClientRects`), so its text is exactly the source string, in logical order, linked to its block.
2. **matplotlib ≥ 3.11 shapes Arabic itself.** The old `arabic_reshaper` + `get_display` trick reverses the text again on 3.11 and shows empty boxes with fonts that lack presentation forms. `ar()` checks the version.
3. **Check glyph coverage before trusting a font.** Noto Naskh Arabic has no `( ) % -`, so Chrome silently uses Times.
4. **Use static font files.** Chromium embeds variable fonts as unnamed Type3 fonts.
5. **Keep captions with their table or chart, and headings with the next block.** Otherwise CSS columns separate them.
6. **Multi-column overflow goes sideways** (extra columns). Check `scrollWidth`, not only `scrollHeight`.
7. **If pixels move, boxes move.** Rotation and perspective must transform every box. Check `overlay_degraded.png`.
8. **In the HF Wikipedia dump**, section titles are short lines ending with a space, and list items start with a space.

## License

Code: to be decided by the team lead. Fonts: SIL OFL (see `fonts/`). Generated text from Wikipedia is CC BY-SA 4.0, so keep the article URL in every `page.json`.
