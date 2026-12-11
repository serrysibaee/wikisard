# WikiSARD: team plan (4 people)

Four people, four areas. Each person owns **one file** in `variations/`, so you can all work at the same time without merge conflicts.
Everything you can vary is listed in [VARIATIONS.md](VARIATIONS.md). The research background is in the [WikiSARD guide](https://serrysibaee.github.io/team-guides/?p=papers/01_WikiSARD).

| | Area | Your file | Your variables (`configs/style_space.yaml`) | Paper question |
|---|---|---|---|---|
| **P1** ____ | Text & Arabic typography | `variations/text.py`, `variations/wiki_source.py` | font, numerals, diacritics, tatweel, mixed English, text source | RQ2 |
| **P2** ____ | Layout, page elements, colour | `variations/layout.py`, `templates/` | page size, columns, margins, lists, footnotes, genres, themes | RQ1, RQ2 |
| **P3** ____ | Tables, charts, QA | `variations/tables_charts.py` | table styles, merged cells, chart types, RTL charts, QA types | RQ3 |
| **P4** ____ | Image degradation & evaluation | `variations/degrade.py`, `eval/` | dpi, degradation, perspective, augraphy, **OCR scores for everyone** | RQ1, RQ2 |
| **P5** ____ *(phase 2, optional)* | LaTeX renderer | `latex/`, `templates/latex/` | renderer, maths pages | RQ1 |

> Write your name next to your P-number above in your first pull request. P5 is phase 2 (§9): a fifth student, or P2 after the genre task.

---

## 1. Setup (everyone, day 1)

**Step 1 — Get access.** Accept the GitHub invitation (email, or https://github.com/serrysibaee/wikisard/invitations).

**Step 2 — Get the code and install.**
```bash
git clone https://github.com/serrysibaee/wikisard.git
cd wikisard
# Python 3.11 with uv (https://docs.astral.sh/uv/) — or: python3.11 -m venv .venv
uv venv .venv --python 3.11
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m playwright install chromium
```

**Step 3 — Make your first page.**
```bash
.venv/bin/python make_example_page.py --out output/my_first
```
You should see `PASSED`. Open these files in `output/my_first/`:
- `page.png`: the page
- `overlay.png`: the same page with every block (thick, coloured) and every word (thin, blue). **Always check this first.**
- `page.json`: the answer key. Find `style`, `blocks`, `words`, `qa` and `validation`.

**Step 4 — Play with the style.**
```bash
.venv/bin/python make_example_page.py --set columns=3 --set chart_type=pie --set color_theme=sepia --out output/try1
.venv/bin/python make_example_page.py --random-style --seed 5 --out output/try2
.venv/bin/python run_experiment.py --vary table_style       # → experiments/table_style/grid.jpg
```

**Step 5 — Read the code in this order** (about one hour):
1. `configs/style_space.yaml`: all variables
2. `make_example_page.py → generate()`: the pipeline, top to bottom
3. your own file in `variations/`
4. `make_example_page.py → validate()`: how we know a page is correct

**Done when:** you can explain in 3 sentences how a word box is measured (hint: `JS_WORDS`) and why we don't take words from the PDF (see the README).

---

## 2. How the code fits together

```
configs/style_space.yaml ──► variations/style.py ──► style = {font: Amiri, columns: 2, ...}
                                                        │
ARTICLE / wiki_source.py ──► build_blocks() ────────────┤  uses text.py (P1), tables_charts.py (P3)
                                                        ▼
                         templates/page.html.j2 ◄── layout.py (P2)
                                                        │  Chromium
                                                        ▼
                    page.pdf + block boxes + word boxes (measured in the browser)
                                                        │
                    page.png ──► degrade.py (P4) ──► page_degraded.png + moved boxes
                                                        │
                    make_qa() ──► validate() ──► page.json
```

**The golden rule:** the answer key (`page.json`) must always match what is printed. The browser measures what it printed, so if you only change text **before** rendering, or styles in **CSS**, the answer key stays correct. Danger zones:
- changing pixels **after** rendering (P4): boxes must be moved too
- inventing content (P3): every table cell must be found in the source text

---

## 3. Git workflow (everyone)

```bash
git checkout main && git pull                 # start from the latest main
git checkout -b p1-tatweel-fix                # one branch per task: p<N>-<short-name>
# ... edit, run, check overlay.png and validation ...
git add variations/text.py configs/style_space.yaml
git commit -m "P1: mixed numerals (per number)"
git push -u origin p1-tatweel-fix
```
Then open a **pull request** on GitHub and ask **one teammate** to review it. Merge after one approval.

Rules:
- Never push directly to `main`.
- Do **not** commit `output/` or experiment page folders. Only `experiments/<name>/summary.csv` and `grid.jpg` are committed (`.gitignore` handles the rest).
- Every PR says: what changed, the command you ran, and the pass rate (`run_experiment.py --random 20`).

---

## 4. Recipe: add a new variable (everyone uses this)

Worked example, done together in week 1: **`text_indent`** (first-line indent of paragraphs).

**① Add it to the style space** (`configs/style_space.yaml`, in your owner section):
```yaml
text_indent:     {values: [0, 1.5], default: 0, owner: P2, status: done}   # em
```

**② Implement it** in your file. Here it goes in `variations/layout.py → template_vars()`:
```python
        "text_indent": style["text_indent"],
```
and in `templates/page.html.j2`:
```css
  p  { margin: 0 0 4mm 0; text-align: {{ text_align }}; text-indent: {{ text_indent }}em; }
```

**③ Try it alone:**
```bash
.venv/bin/python make_example_page.py --set text_indent=1.5 --out output/indent
```
Open `overlay.png`: are the word boxes still on the words?

**④ Does the validator still pass?** Look at `validation` in `page.json`. If your variable can break something the validator can't see, **add a check** in `validate()` and to `REQUIRED`.

**⑤ Compare all values:**
```bash
.venv/bin/python run_experiment.py --vary text_indent --n 3 --others random
```
Look at `experiments/text_indent/grid.jpg` (green frame = passed, red = rejected).

**⑥ Check it didn't break other variables:**
```bash
.venv/bin/python run_experiment.py --random 20
```
The pass rate must not go down. Then open a PR: add a short note to `experiments/RESULTS.md` and set the status to ✅ in `docs/VARIATIONS.md`.

---

## 5. P1 — Text & Arabic typography

**Mission:** real Wikipedia text, and the Arabic-specific features that make this dataset different from English ones.
**Read first:** the SARD and QARI papers (guide §5), `variations/text.py`, `variations/wiki_source.py`.

### Task P1.1 — Fix the Noto font bug (warm-up, week 1)
`NotoNaskhArabic` has no `( ) % -` glyphs, so Chrome silently uses Times for them and every Noto page is **rejected** (try `run_experiment.py --random 20`: all failures are Noto). Fix it with an explicit fallback font that **is** recorded.

Step by step (tested: this takes `--random 30` from 20/30 to 30/30):
1. In `templates/page.html.j2`, add a fallback font **in both weights**. Without the bold one, Chrome fakes bold and embeds an unnamed "Type3" font. Then use it in the `body` rule. Edit the `body { … }` rule, **not** the `@font-face` lines:
   ```css
   @font-face { font-family: "DocFallback"; src: url("{{ fallback_url }}"); font-weight: normal; }
   @font-face { font-family: "DocFallback"; src: url("{{ fallback_bold_url }}"); font-weight: bold; }
   body {
     font-family: "DocFont", "DocFallback";
     ...
   ```
2. In `render_once()`, pass the two URLs the same way as `font_url`:
   ```python
   fallback_url=Path(os.path.relpath(FONTS / "Amiri-Regular.ttf", out_dir)).as_posix(),
   fallback_bold_url=Path(os.path.relpath(FONTS / "Amiri-Bold.ttf", out_dir)).as_posix(),
   ```
3. Charts need the same fallback. In `variations/tables_charts.py → make_chart()`, give matplotlib a **list** of fonts:
   ```python
   fallback = font_file.parent / "Amiri-Regular.ttf"
   for f in (font_file, fallback):
       font_manager.fontManager.addfont(str(f))
   plt.rcParams["font.family"] = [font_manager.FontProperties(fname=str(f)).get_name() for f in (font_file, fallback)]
   ```
4. In `validate()`: a character missing from the main font is OK **if the fallback has it**. A PDF font name is OK if it is the main font **or** Amiri. Record which characters used the fallback:
   ```python
   fb = fitz.Font(fontfile=str(FONTS / "Amiri-Regular.ttf"))
   checks["fallback_chars"] = [c for c in checks["missing_glyphs"] if fb.has_glyph(ord(c))]
   checks["coverage_ok"] = all(fb.has_glyph(ord(c)) for c in checks["missing_glyphs"])
   ...
   checks["font_ok"] = meta["font_loaded"] and all(expect in f or "Amiri" in f for f in fonts)
   ```
5. **Done when:** `run_experiment.py --random 30` gives 30/30, and Noto pages list their `fallback_chars` (e.g. `["(", ")"]`, plus Latin letters when `mixed_english` is on).
6. Think about it: is a page with two fonts still a "Noto page"? Record the fallback in `page.json → style` (e.g. `"font_fallback": "Amiri"`) so results can be filtered.

### Task P1.2 — Real Wikipedia text (week 2)
`variations/wiki_source.py` already turns Arabic Wikipedia into our article format (tested on real articles). Connect it to the generator:
1. In `make_example_page.py → main()`, choose the article from `style["text_source"]`:
   ```python
   from variations.wiki_source import iter_articles
   article = ARTICLE
   if style["text_source"] == "wikipedia":
       article = next(iter_articles(1, skip=args.seed * 10))   # a different article per seed
   gt = generate(style, out_dir, args.seed, r, article=article)
   ```
   In the YAML: `text_source: {values: [example, wikipedia], ..., status: done}`.
2. Improve the cleaning in `to_article()`. Drop sections like «المراجع», «وصلات خارجية», «انظر أيضًا». Drop paragraphs with broken characters. Keep the list lines (they start with a space) in a separate `"items"` field for P2's lists.
3. Read 30 generated pages by eye (guide step 2).
4. **Done when:** 100 Wikipedia pages pass at > 95%, and every `page.json` has the article URL in `source.url`.

> Speed tip: streaming is slow the first time. Save 1,000 cleaned articles to `data/articles.jsonl` once and read from that file.

### Task P1.3 — Diacritics: partial and full (week 3)
`apply_diacritics()` can already keep or remove marks. For `partial` and `full` you need **diacritized text**. Options:
- the Tashkeela corpus (classical Arabic, fully diacritized)
- an automatic diacritizer (ask the team lead which one our lab uses)

Steps:
1. Load diacritized paragraphs into the same article format (one more source in `wiki_source.py` or a new `diacritized_source.py`).
2. Add `partial` and `full` to the `diacritics` values. Record the measured `diacritic_ratio` (already in `page.json → measured`).
3. Check that all fonts have glyphs for every mark (the coverage check does this).
4. **Done when:** `run_experiment.py --vary diacritics --n 5` works, and the grid shows 0 / some / all marks.

### Task P1.4 — Mixed numerals and bold words (week 3–4)
- `numerals: mixed`: each number randomly in 123 or ١٢٣. Keep tables and QA consistent: decide per page **which** numbers change, and apply the same choice everywhere.
  ```python
  def mixed_numerals(s, rng, p=0.5):
      return re.sub(r"\d+", lambda m: m.group(0).translate(AR_DIGITS) if rng.random() < p else m.group(0), s)
  ```
- `bold_spans`: wrap 1–3 words per paragraph in `<b>`. Text in `page.json` stays the same, and you add a list of the bold word indices. The template must use `| safe` for this text: be careful to escape the rest (`markupsafe.escape`).

**P1 experiments to report:** `font`, `numerals`, `tatweel_ratio`, `mixed_english`, `diacritics` (P4 adds the OCR scores).

---

## 6. P2 — Layout, page elements, colour

**Mission:** make pages look like many kinds of real documents, not just one Wikipedia template.
**Read first:** DocLayNet paper (guide §5), `variations/layout.py`, `templates/page.html.j2`.

### Task P2.1 — `text_indent` (warm-up, week 1)
Do the worked example in section 4 and open the first PR of the team.

### Task P2.2 — More constraints (week 1)
Some combinations are unrealistic or always overflow. Add rules in `variations/style.py → CONSTRAINTS`:
```python
CONSTRAINTS = [
    ("A5 is too narrow for 3 columns", lambda s: s["page_size"] == "A5" and s["columns"] == 3,
     lambda s: s.update(columns=2)),
    ("3 columns need a small font", lambda s: s["columns"] == 3 and s["font_size_px"] > 17,
     lambda s: s.update(font_size_px=17)),
]
```
How to find them: run `run_experiment.py --random 50`, then open `summary.csv` in a spreadsheet and sort by `passed` and `trimmed`. Which styles fail or lose most text?

### Task P2.3 — New page elements: lists, then footnotes, then an infobox (weeks 2–3)
Each element is a new **block type**. Example for a list:
1. `build_blocks()`: add the block. Put the marker **in the text** (CSS markers are not text, so they would be missing from the answer key):
   ```python
   if style["lists"] and items:          # items: from P1's wiki_source ("items" field)
       markers = ["•"] * len(items) if rng.random() < 0.5 else [num(f"{i+1}.") for i in range(len(items))]
       lines = [f"{m} {it}" for m, it in zip(markers, items)]
       add(type="list", items=lines, text=" ".join(lines))
   ```
2. `templates/page.html.j2` (inside the `{% for b in g %}` loop):
   ```html
   {% elif b.type == "list" %}<ul class="list" data-bid="{{ b.bid }}" data-type="list">
     {% for it in b["items"] %}<li>{{ it }}</li>{% endfor %}</ul>
   ```
   and CSS: `ul.list { list-style: none; margin: 0 0 4mm 0; padding-right: 4mm; }`
3. `COLORS` in `make_example_page.py`: give `list` a colour for the overlay.
4. Check: `gt_words_match_source` must be `True` (the words inside `<li>` must equal `text`).

Then **footnotes** (a superscript number in the paragraph + a `footnote` block at the bottom of the page) and an **infobox** (a key/value box; talk to P3, because it is a small table).

### Task P2.4 — Genres (weeks 3–4)
One template per genre: `templates/genre_news.html.j2`, `genre_letter.html.j2`, … Copy `page.html.j2` and change the structure (news: big headline across all columns, date line, 3 columns; letter: sender and date at the top, one column, signature at the bottom). In `render_once()`:
```python
name = "page.html.j2" if style["genre"] == "article" else f"genre_{style['genre']}.html.j2"
html = env.get_template(name).render(...)
```
Every new element keeps `data-bid` / `data-type`, so nothing else changes.

### Task P2.5 — Smarter fit-to-page (week 4, stretch)
Now `trim_to_fit()` drops paragraphs, then the chart. Better: first try a smaller `font_size_px` (record the final size in `style`), then drop text.

**P2 experiments to report:** `columns`, `page_size`, `color_theme`, `text_amount`, then your new elements and genres.

---

## 7. P3 — Tables, charts, QA

**Mission:** many kinds of tables and charts, with an exact answer key, plus questions that test real understanding (RQ3).
**Read first:** PubTabNet/TEDS, ChartQA and DocVQA (guide §5), `variations/tables_charts.py`, `make_qa()`.

### Task P3.1 — More tables from real text (week 1–2)
`make_table()` only finds population sentences («120 ألف نسمة عام 2000»). Real articles have other facts: years + events, areas, percentages, rankings.
1. Add regex patterns, one per kind of fact, each with its own header and captions.
2. Or use an LLM, but **only to propose** a table. The verification decides:
   ```python
   PROMPT = """استخرج من الفقرة التالية جدولًا من الحقائق الرقمية بصيغة JSON:
   {"header": [...], "rows": [[...], ...]}
   استخدم الكلمات والأرقام كما وردت في الفقرة حرفيًا. لا تضف أي معلومة.
   الفقرة: """

   def llm_table(paragraph, call_llm):          # call_llm: any LLM client you are given
       try:
           t = json.loads(call_llm(PROMPT + paragraph))
       except json.JSONDecodeError:
           return None
       cells = t["header"] + [c for r in t["rows"] for c in r]
       if not all(isinstance(c, str) and c in paragraph for c in cells):
           return None                          # one invented cell → drop the whole table
       return t
   ```
3. **Done when:** on 200 Wikipedia pages (with P1), at least 30% have a table, and 0% have a cell that is not in the source.

### Task P3.2 — Merged cells (week 2–3)
Merge **repeated** values in a column (truthful: no invented labels). A cell becomes a dict when it spans rows. Covered cells are left out, as in HTML:
```python
def merge_repeats(rows, col=0):
    """[['2000','أ'],['2000','ب']] → [[{'text':'2000','rowspan':2},'أ'],['ب']]"""
    out, i = [], 0
    while i < len(rows):
        j = i
        while j + 1 < len(rows) and rows[j + 1][col] == rows[i][col]:
            j += 1
        span = j - i + 1
        for k in range(i, j + 1):
            r = list(rows[k])
            if k == i and span > 1:
                r[col] = {"text": r[col], "rowspan": span}
            elif k > i:
                del r[col]
            out.append(r)
        i = j + 1
    return out
```
Then update `table_to_html()` (write `rowspan="…"`), `block_source_words()` and `table_ok` (use `c["text"]` for dict cells). Tables with spans can't be drawn as a chart, so skip the chart for them.

### Task P3.3 — RTL charts (week 3)
Do models expect Arabic charts to run right → left? Add `chart_x_rtl` to `make_chart()` (bar, line):
```python
if style["chart_x_rtl"] and kind in ("bar", "line"):
    ax.invert_xaxis()                      # first year on the right
    ax.yaxis.tick_right(); ax.yaxis.set_label_position("right")
    ax.spines["left"].set_visible(False); ax.spines["right"].set_visible(True)
```
More chart types next: grouped bars (2 series: the data JSON needs `"series": [{"name": ..., "y": [...]}]`), stacked bars, donut.

### Task P3.4 — Better QA (week 3–4)
Answers always come from code. New question types in `make_qa()`, inside `if table:`:
```python
# trend
up = all(int(a[1]) < int(b[1]) for a, b in zip(rows, rows[1:]))
qa.append({"q": "هل زاد عدد السكان في كل عام من أعوام الجدول؟", "a": "نعم" if up else "لا",
           "type": "trend", "evidence": [table["bid"]]})

# unanswerable: a year that appears NOWHERE on the page (text, table, captions)
page_text = " ".join(b.get("text", "") for b in blocks) + " " + " ".join(c for r in rows for c in r)
missing = next((A(y) for y in range(1990, 2030, 5) if A(y) not in page_text), None)
if missing:
    qa.append({"q": f"كم بلغ عدد السكان عام {missing}؟", "a": "لا توجد إجابة في الصفحة",
               "type": "unanswerable", "evidence": []})
```
(`A()` writes the year in the page's digits, so the question matches the page style.)
Aim for 3–8 questions per page with balanced types (guide step 9).

### Task P3.5 — SVG charts drawn by the browser (main task, weeks 2–3)
Why: matplotlib charts are pictures. The browser can't measure anything inside them, and Arabic in matplotlib is fragile (see README, lesson 2). An **inline SVG** chart is drawn by the browser: Arabic is shaped correctly, the labels use the page font, and every bar and every label gets a measured box. That gives a much richer answer key (chart OCR, "point to the bar for 2010").

Starter code is ready and tested: `svg_bar_chart()` in `variations/tables_charts.py`. Every element has a `data-role` (`bar`, `x_tick`, `y_tick`, `value_label`, `x_title`, `y_title`) and a `data-index`, and `rtl=True` puts the first category and the y axis on the right (this also solves P3.3 for SVG).

Step by step:
1. **See it alone.** Save the SVG inside a small HTML file and open it in Chrome:
   ```python
   from variations.tables_charts import svg_bar_chart
   data = {"x": ["2000", "2010", "2020"], "y": [120, 150, 190], "x_label": "السنة", "y_label": "عدد السكان (ألف)"}
   html = f'<html lang="ar" dir="rtl"><body style="width:120mm">{svg_bar_chart(data, str, rtl=True)}</body></html>'
   open("output/svg_test.html", "w", encoding="utf-8").write(html)
   ```
2. **Use it in `build_blocks()`.** When `style["chart_renderer"] == "svg"` (and `chart_type == "bar"` for now), add the chart block with the SVG instead of a PNG. Move the `data = {...}` lines out of `make_chart()` into a small `chart_data(table)` function, so both renderers use the same data:
   ```python
   if style["chart_renderer"] == "svg" and style["chart_type"] == "bar":
       data = P3.chart_data(table)
       svg = P3.svg_bar_chart(data, num, P3.PALETTES[style["chart_palette"]][0], rtl=style["chart_x_rtl"])
       add(type="chart", svg=svg, chart_type="bar", data=data, group="f1")
   ```
3. **Template:** draw it inline (in the `{% for b in g %}` loop, before the `img` chart line), and give its text the page font and colour:
   ```html
   {% elif b.type == "chart" and b.svg %}<div data-bid="{{ b.bid }}" data-type="chart">{{ b.svg | safe }}</div>
   ```
   ```css
   svg.chart text { font-family: "DocFont"; fill: {{ theme.text }}; }
   ```
4. **Answer key.** `JS_WORDS` now finds the chart's texts too (tested: measuring works inside SVG). So `block_source_words()` must return them for an SVG chart, in SVG order:
   ```python
   import html, re
   def svg_words(svg):
       return [w for t in re.findall(r"<text[^>]*>(.*?)</text>", svg) for w in html.unescape(t).split()]
   # in block_source_words():  if b["type"] == "chart" and b.get("svg"): return svg_words(b["svg"])
   ```
   Also save every element with its role. Add this to `render_once()` and store the result in the chart block of `page.json` as `"elements": [{role, index, text, bbox}, ...]`:
   ```javascript
   () => [...document.querySelectorAll('svg [data-role]')].map(el => {
       const r = el.getBoundingClientRect();
       return {role: el.dataset.role, index: el.dataset.index ? +el.dataset.index : null,
               text: el.textContent, box_css: [r.left, r.top, r.right, r.bottom]};
   })
   ```
5. **Check it** in `validate()`: the number of `bar` elements equals `len(data["y"])`, and each `value_label` text equals `num(y[i])`.
6. **Compare:** `run_experiment.py --vary chart_renderer --set chart_type=bar --n 5`. Open the overlays: every label should have its own box.
7. **Then** `hbar`, `line` (`<polyline>` + `<circle data-role="point">`) and `pie` (`<path>` arcs).

**P3 experiments to report:** `table_style`, `chart_type`, `chart_value_labels`, `chart_x_rtl`, `chart_renderer`, `merged_cells`.

---

## 8. P4 — Image degradation & evaluation

**Mission:** make pages look like real scans and photos (RQ1), and build the evaluation that turns **everyone's** experiments into numbers (RQ2).
**Read first:** the KITAB-Bench and QARI papers (guide §5), `variations/degrade.py`, the guide's metrics section (CER/WER).

### Task P4.1 — Understand the degradation (week 1)
```bash
.venv/bin/python run_experiment.py --vary degrade --n 3
.venv/bin/python make_example_page.py --set degrade=heavy --seed 4 --out output/heavy
```
Open `overlay_degraded.png`: the boxes must sit on the rotated words. Read `rotate_box_fn()` and explain the maths to the team (5 minutes).

### Task P4.2 — OCR evaluation script (weeks 1–2): **the most important task**
Install Tesseract (macOS: `brew install tesseract tesseract-lang`; Ubuntu: `sudo apt install tesseract-ocr tesseract-ocr-ara`), then `uv pip install --python .venv/bin/python pytesseract pandas`.

Create `eval/ocr_eval.py`:
```python
"""Run OCR on every page of an experiment; CER/WER raw + normalized → eval.csv"""
import json, re, sys
from pathlib import Path
import jiwer, pandas as pd, pytesseract
from PIL import Image

AR_IND = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

def normalize(s):
    s = re.sub("[ً-ْٰـ]", "", s)          # diacritics + tatweel
    s = re.sub("[أإآ]", "ا", s).replace("ى", "ي").replace("ة", "ه")
    s = s.translate(AR_IND)                                    # ١٢٣ → 123
    return " ".join(s.split())

def main(exp_dir):
    rows = []
    for js in sorted(Path(exp_dir).glob("*/s*/page.json")):
        gt = json.loads(js.read_text(encoding="utf-8"))
        ref = " ".join(w["text"] for w in gt["words"])         # reading order
        for kind in ("page.png", "page_degraded.png"):
            if not (js.parent / kind).exists():
                continue
            hyp = " ".join(pytesseract.image_to_string(Image.open(js.parent / kind), lang="ara").split())
            rows.append({"value": js.parent.parent.name, "seed": gt["seed"], "image": kind,
                         "cer": jiwer.cer(ref, hyp), "wer": jiwer.wer(ref, hyp),
                         "cer_norm": jiwer.cer(normalize(ref), normalize(hyp)),
                         "wer_norm": jiwer.wer(normalize(ref), normalize(hyp))})
    df = pd.DataFrame(rows)
    df.to_csv(Path(exp_dir) / "eval.csv", index=False)
    print(df.groupby(["value", "image"])[["cer", "wer", "cer_norm", "wer_norm"]].mean().round(3))

if __name__ == "__main__":
    main(sys.argv[1])
```
Run: `.venv/bin/python eval/ocr_eval.py experiments/degrade`.
**Done when:** you get one table per experiment, with CER going up from `none` to `heavy`. Then run it on **every teammate's experiment** (`font`, `numerals`, `columns`, `table_style`, …): that is the first draft of the paper's RQ2 table.

> Caution: Tesseract reads columns in its own order. For multi-column pages also report a **bag-of-words** score (compare sorted words), so reading-order errors and reading errors are not mixed up.

### Task P4.3 — Phone-photo perspective (week 2–3)
A perspective warp moves pixels, so boxes must move with the same matrix. Tested starter code (add to `degrade.py`, and call it when `style["phone_photo"]` is true):
```python
import numpy as np

def homography(src, dst):
    """3x3 H with H @ [x, y, 1] ∝ [x', y', 1], from 4 point pairs."""
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
    b = [c for p in dst for c in p]
    return np.append(np.linalg.solve(np.array(A, float), np.array(b, float)), 1).reshape(3, 3)

def perspective(img, rng, strength=0.04, fill="#ffffff"):
    w, h = img.size
    d = lambda n: rng.uniform(0, strength) * n
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    dst = [(d(w), d(h)), (w - d(w), d(h)), (w - d(w), h - d(h)), (d(w), h - d(h))]
    H = homography(src, dst)                    # page → photo: moves the boxes
    Hinv = np.linalg.inv(H)                     # photo → page: what PIL needs
    out = img.transform((w, h), Image.PERSPECTIVE, tuple((Hinv / Hinv[2, 2]).flatten()[:8]),
                        Image.BICUBIC, fillcolor=fill)

    def move_box(b):
        pts = np.array([[x, y, 1] for x in (b[0], b[2]) for y in (b[1], b[3])], float) @ H.T
        xs, ys = pts[:, 0] / pts[:, 2], pts[:, 1] / pts[:, 2]
        return [round(xs.min()), round(ys.min()), round(xs.max()), round(ys.max())]

    return out, {"op": "perspective", "corners": [[round(x), round(y)] for x, y in dst]}, move_box
```
When rotation **and** perspective are both used, combine the two box functions: `move = lambda b: move2(move1(b))`, and handle `None` (a box that left the image).

### Task P4.4 — Augraphy (week 3)
`uv pip install --python .venv/bin/python augraphy`. Start with **colour-only** effects (ink bleed, dirty drum, bleed-through, low ink, noise texture): they keep every box in place. Geometric effects (folding, page border, geometric) move pixels. Skip them, or move the boxes. Check the augraphy docs for each effect's parameters, and record the effect names and parameters in `ops`.

### Task P4.5 — Dataset statistics (week 4)
A script that reads all `page.json` files and makes the guide's step-10 plots: pages per font, layout and theme, words per page, % with tables/charts, pass rate per variable. These become the dataset-card figures.

**P4 experiments to report:** `degrade`, `dpi`, `phone_photo`, plus the OCR table for everyone's experiments.

---

## 9. Phase 2 — LaTeX renderer (P5, or P2 after genres)

**Why:** today every page comes from Chrome. A model trained only on those may learn "Chrome pages", not documents. LaTeX pages look different (line breaking, justification, footnotes, headers). Real Arabic theses, textbooks and journals are often made with it, and it can do **Arabic + maths**. The key experiment: **train on browser pages, test on LaTeX pages** (and the reverse). See [VARIATIONS.md §11](VARIATIONS.md#11-rendering-engines-html-svg-latex).

**Start only when** the HTML pipeline passes > 95% on Wikipedia pages (end of week 4). Otherwise we debug two pipelines at once.

> ⚠️ The code below is a **plan with an untested starting point**: no TeX installation was available when it was written. Test each step, and fix this section when something is wrong.

**The hard part is the answer key.** There is no browser to measure words, and text extracted from the PDF is unreliable for Arabic (README, lesson 1). Our approach: wrap **every word** in a macro that saves the position before and after it (`zref-savepos`). We wrote the words ourselves, so the text is exact, and Python reads the positions back from the `.aux` file.

### Step 1 — Install and print Arabic
Install TeX Live (macOS: MacTeX or TinyTeX; Ubuntu: `sudo apt install texlive-luatex texlive-lang-arabic texlive-latex-extra`), then check `lualatex --version`. Make `latex/hello.tex`:
```latex
\documentclass[12pt]{article}
\usepackage[a4paper,margin=18mm]{geometry}
\usepackage[bidi=basic]{babel}
\babelprovide[import, main]{arabic}
\babelfont{rm}[Path=../fonts/, Extension=.ttf, UprightFont=*-Regular, BoldFont=*-Bold,
               Renderer=HarfBuzz]{Amiri}
\begin{document}
\section*{نظرة عامة}
تقع مدينة المثال على ساحل البحر. بلغ عدد سكانها 120 ألف نسمة عام 2000.
\end{document}
```
`cd latex && lualatex hello.tex`. Check by eye: joined letters, right-to-left, digits not changed by babel, the same font as our pages.

### Step 2 — Save a position before and after every word
```latex
\usepackage{zref-savepos}
\newcounter{wid}
% \W{word}: save the position at the start (s<n>) and end (e<n>) of the word
\newcommand\W[1]{\stepcounter{wid}\zsavepos{s\thewid}#1\zsavepos{e\thewid}}
```
Python writes the `.tex` from our blocks (`templates/latex/page.tex.j2`, filled with Jinja2 like the HTML template). Every word becomes `\W{word}`, in the same order as `block_source_words()`:
```python
TEX_SPECIAL = {c: "\\" + c for c in "%$&#_{}"} | {"~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "\\": r"\textbackslash{}"}

def tex_escape(s):
    return "".join(TEX_SPECIAL.get(c, c) for c in s)

def tex_words(text):
    return " ".join(r"\W{" + tex_escape(w) + "}" for w in text.split())
```
Use `\section*{...}` with words inside, and test that `\W` works there. If not, make it robust with `\DeclareRobustCommand`.

### Step 3 — Read the positions in Python
After **one** `lualatex` run, the `.aux` file has lines like `\zref@newlabel{s12}{\posx{...}\posy{...}...}`, in scaled points (sp), with the origin at the **bottom-left** of the page:
```python
import re

def read_positions(aux_text):
    pos = {}
    for label, props in re.findall(r"\\zref@newlabel\{([se]\d+)\}\{(.*)\}", aux_text):
        x = re.search(r"\\posx\{(-?\d+)\}", props)
        y = re.search(r"\\posy\{(-?\d+)\}", props)
        if x and y:
            pos[label] = (int(x.group(1)), int(y.group(1)))
    return pos

def word_box(n, pos, page_h_px, dpi, font_px):
    """TeX point = 1/72.27 inch; 65536 sp = 1 pt. RTL: the start is the RIGHT edge."""
    px = lambda sp: sp / 65536 / 72.27 * dpi
    (xs, ys), (xe, _) = pos[f"s{n}"], pos[f"e{n}"]
    base = page_h_px - px(ys)                                  # baseline, origin top-left
    return [round(min(px(xs), px(xe))), round(base - 0.8 * font_px),   # 0.8 / 0.35: replace with the
            round(max(px(xs), px(xe))), round(base + 0.35 * font_px)]  # font's real ascent/descent
```
Block boxes = the box around a block's words (or more `\zsavepos` marks at the corners of tables and figures).

### Step 4 — Same answer key, same validator
Write the **same `page.json` format** (`style.renderer = "latex"`). Render the PDF to PNG with PyMuPDF as now. Reuse `validate()`: words == source, every box inside the page, one page (PDF page count), PDF font names (`font_ok`). Open `overlay.png`: do the boxes sit on the words? Get the vertical sizes right using the font's ascent and descent (`fitz.Font(...).ascender / .descender`).

### Step 5 — Experiment
1. `run_experiment.py --vary renderer`, plus P4's OCR evaluation: is Tesseract better on one engine?
2. Then, with the training team: train on browser pages only and test on LaTeX pages, and the reverse. That is the RQ1 evidence for engine diversity.
3. Stretch: `genre: math_textbook`. Arabic text with equations, where the equations get their own block type and LaTeX source as the answer key.

**Done when:** 20 LaTeX pages pass validation, their overlays line up, and `run_experiment.py --vary renderer` runs.

**Pitfalls:**
- TeX special characters in Wikipedia text (`%`, `&`, `_`): always `tex_escape()`.
- Do not let babel map digits to another script on its own (we control digits with `numerals`).
- RTL `tabular` tables need care: start with text-only pages.
- Arabic hyphenation: keep it off, so a word is never split across lines.

---

## 10. Week plan (5 weeks + phase 2)

| Week | Everyone | P1 | P2 | P3 | P4 |
|---|---|---|---|---|---|
| 1 | Setup (§1), read code, first PR | P1.1 Noto fix | P2.1 indent, P2.2 constraints | P3.1 table patterns | P4.1, start P4.2 |
| 2 | Run your experiments | P1.2 Wikipedia | P2.3 lists | P3.1 LLM tables, **P3.5 SVG bar chart** | P4.2 OCR eval done |
| 3 | Mid-review: show grids | P1.3 diacritics | P2.3 footnotes, infobox | P3.5 SVG line/pie, P3.3 RTL charts | P4.3 perspective, P4.4 augraphy |
| 4 | Integrate: `--random 200` must pass > 95% | P1.4 | P2.4 genres | P3.2 merged cells, P3.4 QA | OCR on all experiments, P4.5 stats |
| 5 | Results in `experiments/RESULTS.md`, clean up docs | | | | First RQ2 table |
| 6–8 | **Phase 2** | | SVG diagrams (`diagrams`) | SVG charts done for all types | Cross-engine OCR: browser vs LaTeX |

**Phase 2, LaTeX (§9):** P5, or P2 after genres, weeks 5–7. It starts only after week 4's > 95% pass rate.

**Weekly meeting (30 min):** each person shows one `grid.jpg` and one number (pass rate or CER), says what broke, and says what's next.

---

## 11. Reporting results: `experiments/RESULTS.md`

Add one section per experiment:
```markdown
### table_style  (P3, 2026-12-20)
Command: run_experiment.py --vary table_style --n 5 --others random
Pass rate: grid 5/5 · horizontal 5/5 · minimal 5/5 · zebra 5/5
OCR (Tesseract, cer_norm): grid 0.21 · horizontal 0.19 · minimal 0.18 · zebra 0.20
What we learned: borders do not hurt plain OCR; test table models (TEDS) next.
```

---

## 12. Rules that keep the dataset correct

1. **The answer key is what was printed.** Change text before rendering, or style in CSS. Never edit `page.json` by hand.
2. **Never invent content.** Table cells come from the source text. QA answers come from code. An LLM may only propose content, and the verification decides.
3. **If pixels move, boxes move.** Check `overlay_degraded.png`.
4. **Every variable is recorded and checked.** If the validator can't see your bug, add a check.
5. **Pass rate below 95%? Fix the generator, don't just filter** (guide step 8).
6. **Licenses:** only open fonts (`fonts/LICENSES.md`), and keep the Wikipedia URL of every article (CC BY-SA).
7. **Split train/test by article**, never by page.
