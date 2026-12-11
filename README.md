# WikiSARD — example page generator

Working example for the [WikiSARD guide](https://serrysibaee.github.io/team-guides/?p=papers/01_WikiSARD). One script runs steps 3–9 of the guide on one article and writes one page with full ground truth:

```
article → table (cells verified) → bar chart + data → HTML (Jinja2) → PDF (Chromium) → PNG 300 DPI
                                                                    ↘ block boxes + word boxes → QA → validation → page.json
```

The article is the made-up «مدينة المثال» text from section 1 of the guide, so the script runs offline. The next step is to replace `ARTICLE` with real Wikipedia articles (guide step 2).

## Run

```bash
cd wikisard
uv venv .venv --python 3.11            # or: python3.11 -m venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m playwright install chromium

.venv/bin/python make_example_page.py                                    # Amiri, 18px, 2 columns, 123
.venv/bin/python make_example_page.py --font ScheherazadeNew --numerals arabic --out output/example_001
.venv/bin/python make_example_page.py --random-style --seed 7 --out output/random_7
```

## What is in `output/`

| Folder | Style | Validation |
|--------|-------|-----------|
| `example_000` | Amiri, 18px, 2 columns, Western digits | ✅ passed |
| `example_001` | Scheherazade New, 18px, 2 columns, Arabic-Indic digits (١٢٣) | ✅ passed |
| `example_002` | Noto Naskh Arabic, 17px, **1 column** | ❌ **rejected on purpose**: font has no `( )` glyphs (Times fallback), and the text overflows one column |

Each folder has:
- `page.png`: the image (2479 × 3508 px, A4 at 300 DPI)
- `page.pdf`: the printed page
- `page.json`: the answer key: `style`, `blocks` (type, bbox, text / table HTML + cells / chart data), `reading_order`, `words` (text, bbox, block id), `qa`, `validation`
- `overlay.png`: debug view (blocks in colour by type, words in light blue). Always look at this first
- `page.html`, `chart_0.png`: the intermediate files

All boxes are `[x0, y0, x1, y1]` in pixels of the 300-DPI image, with the origin at the top left.

## Files

| File | What |
|------|------|
| `make_example_page.py` | The whole pipeline. Functions are labelled with the guide's step numbers |
| `templates/page.html.j2` | A4 RTL template: full-width title, then 1–3 columns. Every block has `data-bid` / `data-type` |
| `fonts/` | OFL fonts + `LICENSES.md` |

## Lessons learned while building this (read before scaling up)

These differ from, or add to, the guide:

1. **Take word ground truth from the browser, not from the PDF.** PyMuPDF's `get_text("words")` splits Arabic words at marks and digits: `ألفًا` → `أل` + `ًفا`, `و150` → `و` + `150`. The script measures every word in the DOM instead (`Range.getClientRects`), so each word's text is exactly the source string, in logical order, already linked to its block. The PDF is used only to **check** the result.
2. **matplotlib ≥ 3.11 shapes Arabic by itself.** The guide's `arabic_reshaper` + `get_display` trick (step 4) is only for older matplotlib. On 3.11 it reverses the text again (`ددع ناكسلا`), and with fonts that have no presentation-form glyphs (Scheherazade New) it draws boxes. `ar()` in the script checks the version. The `chart_ok` check fails if matplotlib reports any missing glyph.
3. **Check glyph coverage before trusting a font.** Noto Naskh Arabic has no `( ) % -`, so Chrome silently uses Times for them. `coverage_ok` tests every character of the page against the font, and `font_ok` tests the font names in the PDF.
4. **Use static font files, not variable fonts.** Chromium embeds variable fonts (`NotoNaskhArabic[wght].ttf`) as Type3 fonts with no name, which breaks the font check and text extraction.
5. **PDF text quality depends on the font.** Amiri and Scheherazade extract with character error 0. Noto Naskh renders perfectly but extracts badly. `pdf_text_ok` is therefore a warning and is not part of `passed`.
6. **Keep a caption with its table or chart.** Without this, CSS columns put the chart in one column and its caption in the other. Blocks with the same `group` are wrapped in one `break-inside: avoid` box.
7. **Detect overflow on the column container.** When the text is too long, multi-column layouts overflow **sideways** (extra columns), not downwards. Check `scrollWidth` as well as `scrollHeight`.
