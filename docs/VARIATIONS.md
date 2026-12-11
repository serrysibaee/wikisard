# WikiSARD: everything we can vary on a page

This file lists **every variable** we can change when we generate a page, what it is good for, and whether it is already in the code.
The team plan ([TEAM_PLAN.md](TEAM_PLAN.md)) says who builds what.

**Legend:**
- ✅ in the code (`status: done` in `configs/style_space.yaml`, sampled by `--random-style`)
- 🔲 to do (listed in the YAML with `status: todo` or not yet listed)
- **P1** text · **P2** layout and page · **P3** tables and charts · **P4** image and evaluation · **P5** LaTeX engine (phase 2)

---

## 0. Why we vary things (read this first)

The paper asks (guide section 2):
- **RQ1:** Does training on WikiSARD help on *real* documents?
- **RQ2:** Which style factors hurt current models most?
- **RQ3:** Where do models fail on Arabic tables and charts?
- **RQ4:** How much data is needed?

Every variable below is a **factor** we can turn on and off, then measure model errors.
To be useful in the paper, every variable must follow three rules:

1. **Recorded**: its value is saved in `page.json → style`, so results can be broken down by it.
2. **Checked**: the validator can tell when it broke something (`page.json → validation`).
3. **One at a time**: we can change it alone (`run_experiment.py --vary <name>`).

Try any variable now:
```bash
.venv/bin/python make_example_page.py --set chart_type=pie --set columns=3 --out output/try
.venv/bin/python run_experiment.py --vary table_style        # all values, side by side → grid.jpg
```

---

## 1. Typography (P1)

| Variable (YAML key) | Values | How it is made | Watch out | Status |
|---|---|---|---|---|
| `font` | Amiri, ScheherazadeNew, NotoNaskhArabic, + more OFL fonts | `@font-face` in the template | Check glyph coverage (`missing_glyphs`). Use static font files, not variable ones | ✅ |
| `font_size_px` | 15–20 | CSS `font-size` | Big fonts + many columns overflow (the generator trims text) | ✅ |
| `line_height` | 1.4–2.0 | CSS `line-height` | Tall fonts (Amiri) need ≥ 1.4 | ✅ |
| `text_align` | justify, right | CSS `text-align` | Justify stretches spaces, not letters | ✅ |
| `bold_spans` | bold words inside paragraphs | wrap words in `<b>`; save which words are bold | The answer text stays the same; record bold as an extra word attribute | 🔲 |
| `heading_font` | same, other | a second `@font-face` for `h1, h2` | Font check must accept 2 fonts | 🔲 |
| letter spacing | | CSS `letter-spacing` | **Breaks Arabic joining in browsers. Do not use** | ✗ |
| more fonts | Lateef, Reem Kufi, Noto Kufi Arabic, Cairo, Tajawal, Markazi Text … | add to `fonts/` + `LICENSES.md` | Only OFL / open fonts. Never Microsoft or commercial fonts | 🔲 |

## 2. Arabic-specific text (P1): strong material for RQ2 and RQ3

| Variable | Values | How it is made | Watch out | Status |
|---|---|---|---|---|
| `numerals` | western (123), arabic (١٢٣), + mixed | `str.translate` on all text | Tables, charts, QA answers must use the same digits | ✅ (mixed 🔲) |
| `punctuation` | arabic (، ؛ ؟), latin (, ; ?) | replace characters | | ✅ |
| `tatweel_ratio` | 0, 0.05, 0.15 | insert `ـ` inside words: «كـتاب» | Never inside لا. The answer key keeps the `ـ`, so evaluation should be scored with and without removing it | ✅ |
| `mixed_english` | false, true | add English term in brackets: «الميناء (port)» | Needs a font with Latin letters. Bidi (RTL + LTR) is a known OCR weak point | ✅ |
| `diacritics` | keep, none, + partial, full | strip / keep marks | partial and full need **diacritized text** (Wikipedia has almost none) | ✅ (partial, full 🔲) |
| Quran quotes | ﴿ … ﴾ | special brackets + quoted text | Copy text exactly from a trusted source | 🔲 |
| poetry | two half-verses (شطران) side by side | a 2-cell flex row per verse | Reading order: right half first | 🔲 |
| dates | Hijri + Gregorian: «١٤٤٥ هـ / 2024 م» | templates | Mixed digit systems in one line | 🔲 |
| decimals, % | ٣٫٥ vs 3.5, ٪ vs % | number formatting | Arabic decimal separator is `٫` (U+066B) | 🔲 |

## 3. Text source and amount (P1, P2)

| Variable | Values | How it is made | Watch out | Status |
|---|---|---|---|---|
| `text_source` | example, wikipedia | `wikimedia/wikipedia` `20231101.ar` (guide step 2) | Keep the article URL (CC BY-SA attribution) | 🔲 |
| `text_amount` | short (2 paragraphs), medium (4), long (all) | cut paragraphs before rendering | Fit-to-page also trims when the page overflows | ✅ |
| topic / domain | history, science, sport, biography, geography … | Wikipedia categories | Balance topics. Split train/test **by article** | 🔲 |
| number density | few / many numbers | choose articles with many digits | Needed for tables, charts, QA | 🔲 |
| other sources | news, books | only with a compatible license | Check the license before using | 🔲 |

## 4. Page layout (P2)

| Variable | Values | How it is made | Watch out | Status |
|---|---|---|---|---|
| `page_size` | A4, A5, Letter | `@page size` + viewport | Image size changes with the page | ✅ |
| `margin_mm` | 12, 18, 25 | body padding | | ✅ |
| `columns` | 1, 2, 3 | CSS `column-count` | Columns fill **right → left**. A5 + 3 columns is blocked by a constraint | ✅ |
| `column_gap_mm` | 5, 8, 12 | CSS `column-gap` | | ✅ |
| unequal columns / sidebar | main column + narrow side column | CSS grid instead of columns | Reading order: main, then side? Decide and document | 🔲 |
| full-width element | table or chart across all columns | `column-span: all` | Reading order changes | 🔲 |
| `genre` | article, news, textbook, letter, report, invoice … | one template per genre | Each genre needs its own block types | 🔲 |
| orientation | portrait, landscape | swap page width and height | | 🔲 |

## 5. Page elements (P2)

Each new element = a new **block type** with `data-bid` / `data-type`, so its box is measured automatically.

| Variable | What | Status |
|---|---|---|
| `running_header` | small line at the top: «ويكي سارد · مدينة المثال» | ✅ |
| `page_number` | page number at the bottom (also a QA question) | ✅ |
| `lists` | bullet lists or lists numbered with أ، ب، ج / ١، ٢ | 🔲 |
| `footnotes` | a marker in the text + a footnote at the bottom | 🔲 |
| `infobox` | Wikipedia-style box: key / value rows | 🔲 |
| `blockquote` | indented quote with a border | 🔲 |
| `photos` | image + caption (Wikimedia Commons: check each license) | 🔲 |
| table of contents, references, drop caps, form fields, stamps, signatures | | 🔲 |

## 6. Colour and background (P2)

| Variable | Values | Watch out | Status |
|---|---|---|---|
| `color_theme` | plain, sepia, blue, gray_bg | Contrast is checked (`color_ok`): body text ≥ 4.5, headings ≥ 3 (WCAG) | ✅ |
| paper texture | light paper images as background | Keep contrast. Texture can confuse OCR (that's the point) | 🔲 |
| watermark | faint text or logo behind the page | Must **not** be in the answer text, but record it | 🔲 |
| coloured text, highlights | words in colour, marker highlight | | 🔲 |

## 7. Tables (P3), mostly for RQ3

| Variable | Values | How it is made | Watch out | Status |
|---|---|---|---|---|
| `table_style` | grid, horizontal, minimal (no lines), zebra | CSS class `.t-<style>` | Answer-key HTML stays plain (TEDS compares structure, not CSS) | ✅ |
| `merged_cells` | rowspan / colspan | cells with span info + HTML | `table_ok` check must understand spans | 🔲 |
| `multi_header` | 2 header rows | `<tr>` with colspan in the header | | 🔲 |
| header column | first column on the right is a header | `<th>` in each row | | 🔲 |
| size | 2–6 columns, 2–12 rows | need more facts per article | Every cell must still be found in the text | 🔲 |
| content | units in cells, empty cells, long text cells | | | 🔲 |
| table source | regex patterns, LLM extraction + verification | guide step 3 | **LLM must never invent numbers**. Verify every cell | 🔲 |

## 8. Charts (P3), mostly for RQ3

| Variable | Values | Watch out | Status |
|---|---|---|---|
| `chart_type` | bar, hbar, line, pie | + grouped, stacked, scatter, area, donut | ✅ (others 🔲) |
| `chart_value_labels` | true, false | Without labels the model must read the axis (harder) | ✅ |
| `chart_grid` | false, true | | ✅ |
| `chart_palette` | blue, green, gray, warm | | ✅ |
| `chart_x_rtl` | x axis right → left | Open question: do models expect RTL charts? | 🔲 |
| `chart_renderer` | matplotlib, svg (in the browser) | SVG text is real text, so the browser shapes the Arabic and measures **every label and bar**. Starter code is ready: `svg_bar_chart()` (see §11) | 🔲 **main task P3.5** |
| several series, legend position | | Data JSON needs a list of series | 🔲 |
| `diagrams` | flowcharts, timelines, simple maps, stamps (inline SVG) | Ground truth format must be designed first (nodes, arrows, text) | 🔲 |

> matplotlib ≥ 3.11 shapes Arabic itself. Do **not** use `arabic_reshaper` + `get_display` there (see `variations/tables_charts.py → ar()`). `chart_ok` fails if any glyph is missing.

## 9. Image degradation (P4), the key to RQ1 (real scans)

| Variable | Values | Boxes | Status |
|---|---|---|---|
| `dpi` | 300, 200, 150 | scaled automatically | ✅ |
| `degrade` | none, light, medium, heavy: rotation, contrast, blur, noise, JPEG | rotation **moves** boxes → `page.json → degraded` has moved boxes | ✅ |
| `augraphy` | ink bleed, folds, dirty rollers, bleed-through … | colour-only effects keep boxes; geometric ones must move them | 🔲 |
| `phone_photo` | perspective, shadow, uneven light | perspective moves boxes (homography) | 🔲 |
| binarization, crop, low ink | | crop moves boxes | 🔲 |

**Rule:** if an operation moves pixels, every box must move with it. Always open `overlay_degraded.png`.

## 10. Questions and answers (P3, with help from P1)

| Variable | Values | Status |
|---|---|---|
| question types | lookup, compare, arithmetic, text (extractive), layout | ✅ |
| more types | min, trend («هل زاد أم نقص؟»), percentage, multi-step (table + text) | 🔲 |
| unanswerable | the answer is not on the page → «لا توجد إجابة في الصفحة» | 🔲 |
| question language | Arabic, English | 🔲 |
| answer location | table, chart, footnote, header, infobox | 🔲 |
| paraphrase | an LLM rewrites the **question only**. The answer always comes from code | 🔲 |

---

## 11. Rendering engines: HTML, SVG, LaTeX

Today every page is made by **one engine**: HTML/CSS printed by Chromium. A model trained only on these pages may learn "Chrome pages", not documents. Two more ways to draw pages:

| | HTML + CSS (now) | SVG (inside the HTML page) | LaTeX (second engine) |
|---|---|---|---|
| Good for | body text, columns, tables, page layout | charts, diagrams, timelines, stamps, form fields, rotated text | academic look, footnotes, **maths equations**, different line breaking and justification |
| Arabic shaping | browser | browser | LuaLaTeX + HarfBuzz (or XeLaTeX) |
| Answer key | browser measures every word | browser measures every text and mark (`data-role`), **tested** | must be built: a position marker before and after every word (`zref-savepos`) |
| Can it do a whole page? | yes | no (no line wrapping, no columns) | yes |
| Variable | — | `chart_renderer: svg`, `diagrams` | `renderer: latex`, `genre: math_textbook` |
| Who / when | — | P3 weeks 2–3 (charts), P2 week 4+ (diagrams) | P5 (or P2 after genres), weeks 5–7, **after** the HTML pass rate is > 95% |
| Status | ✅ | 🔲 starter code ready (`variations/tables_charts.py → svg_bar_chart`) | 🔲 plan + untested starter in TEAM_PLAN §9 |

**Why SVG charts are better than matplotlib pictures:**
1. No matplotlib Arabic problems (reversed text, missing glyphs), and labels use the page font.
2. A much richer answer key. Every axis label, tick, value label and bar has its own box. That allows new tasks: "point to the bar for 2010" (grounding) and chart OCR.

**Why LaTeX is worth a second engine:**
1. Real Arabic theses, textbooks and journals are often made with LaTeX. Its pages look different from browser pages (line breaking, spacing, footnotes, headers).
2. Arabic + equations (school maths and physics) is a new, hard case.
3. A clean experiment for the paper: **train on browser pages, test on LaTeX pages** (and the reverse). Does engine diversity help on real documents (RQ1)?

**Rule for both:** the output is the **same `page.json` format**, so the validator, experiments and evaluation work without changes.

---

## 12. Which variables answer which research question

| RQ | Variables to vary |
|---|---|
| RQ1 (real documents) | `degrade`, `dpi`, `augraphy`, `phone_photo`, `genre`, page elements, **`renderer` (browser vs LaTeX)** |
| RQ2 (style factors) | `font`, `font_size_px`, `columns`, `diacritics`, `numerals`, `tatweel_ratio`, `mixed_english`, `color_theme` |
| RQ3 (tables, charts) | `table_style`, `merged_cells`, `multi_header`, `chart_type`, `chart_value_labels`, `chart_x_rtl`, `chart_renderer`, `numerals` |
| RQ4 (data size, mix) | number of pages, `--random-style` diversity, mix with SARD |
