"""
WikiSARD — one example page, end to end.

Follows papers/01_WikiSARD.md, section 8 (steps 3–9) on ONE article:

    article text → table (verified) → chart (+ data) → HTML (Jinja2)
        → PDF (Playwright/Chromium) + block & word boxes (measured in the browser)
        → PNG (PyMuPDF) → QA → validation → [degradation] → page.json

Every style choice comes from configs/style_space.yaml. The code for each kind of
variation lives in variations/ (one file per team member, see docs/TEAM_PLAN.md).

Run:
    .venv/bin/python make_example_page.py                                   # all defaults
    .venv/bin/python make_example_page.py --set chart_type=pie --set columns=3
    .venv/bin/python make_example_page.py --random-style --seed 7 --out output/random_7
"""

import argparse
import json
import os
import random
import re
import unicodedata
from pathlib import Path

import jiwer
import pymupdf as fitz  # PyMuPDF
from jinja2 import Environment, FileSystemLoader
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

from variations import degrade as P4
from variations import layout as P2
from variations import tables_charts as P3
from variations import text as P1
from variations.style import load_space, parse_overrides, sample_style

ROOT = Path(__file__).resolve().parent
FONTS = ROOT / "fonts"
TEMPLATES = ROOT / "templates"

FONT_FILES = {
    # name: (regular, bold, substring we expect in the PDF font name)
    "Amiri": ("Amiri-Regular.ttf", "Amiri-Bold.ttf", "Amiri"),
    "ScheherazadeNew": ("ScheherazadeNew-Regular.ttf", "ScheherazadeNew-Bold.ttf", "ScheherazadeNew"),
    # Noto Naskh Arabic has no ( ) % - glyphs → pages with those fail the coverage check.
    "NotoNaskhArabic": ("NotoNaskhArabic-Regular.ttf", "NotoNaskhArabic-Bold.ttf", "NotoNaskhArabic"),
}

# ---------------------------------------------------------------------------
# Input article (made-up numbers, see guide section 1). P1 replaces this with Wikipedia.
# ---------------------------------------------------------------------------
ARTICLE = {
    "id": "arwiki_000123",
    "title": "مدينة المثال",
    "url": None,  # real articles: keep the Wikipedia URL for attribution (CC BY-SA)
    "note": "Made-up example text from the guide (section 1). Not real data.",
    "sections": [
        {"heading": "نظرة عامة", "paragraphs": [
            "تقع مدينة المثال على ساحل البحر، وتعد من أسرع مدن المنطقة نموًا بفضل موقعها "
            "على طرق التجارة البحرية. ويقصدها الزوار من داخل البلاد وخارجها.",
        ]},
        {"heading": "التاريخ", "paragraphs": [
            "نشأت المدينة قرية صغيرة للصيادين، ثم توسعت بعد بناء الميناء القديم. "
            "وقد مرت عليها حضارات كثيرة تركت آثارها في الأسواق والمساجد والبيوت القديمة.",
            "وفي القرن الماضي أصبحت المدينة مركزًا إداريًا للإقليم، فبنيت فيها المدارس "
            "والمستشفيات والطرق الحديثة، وازداد عدد الوافدين إليها من القرى المجاورة.",
        ]},
        {"heading": "السكان", "paragraphs": [
            "بلغ عدد سكان المدينة 120 ألف نسمة عام 2000، و150 ألفًا عام 2010، و190 ألفًا عام 2020. "
            "ويعيش معظمهم في الأحياء القريبة من الساحل.",
        ]},
        {"heading": "الاقتصاد", "paragraphs": [
            "يعتمد اقتصاد المدينة على الصيد والتجارة البحرية، إضافة إلى السياحة في فصل الصيف. "
            "ويعمل كثير من السكان في الميناء وفي الأسواق القريبة منه.",
        ]},
        {"heading": "التعليم والثقافة", "paragraphs": [
            "في المدينة جامعة واحدة وعدد من المعاهد الفنية، ومكتبة عامة تضم مخطوطات قديمة. "
            "وتقام فيها كل عام أمسيات شعرية ومعارض للكتاب يحضرها زوار من مدن أخرى.",
        ]},
    ],
}


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s)


# ---------------------------------------------------------------------------
# Blocks (= content of the page, in reading order)
# ---------------------------------------------------------------------------
def build_blocks(article, style, rng, out_dir: Path):
    T = lambda s, kind: P1.transform(s, style, rng, kind)  # noqa: E731
    num = lambda s: P1.apply_numerals(s, style["numerals"])  # noqa: E731
    blocks = []

    def add(**b):
        blocks.append(b)
        return b

    if style["running_header"]:
        add(type="page_header", text=num(f"ويكي سارد · {article['title']}"))
    add(type="title", text=T(article["title"], "title"))

    budget = P2.TEXT_AMOUNT[style["text_amount"]]
    used = 0
    for sec in article["sections"]:
        paras = sec["paragraphs"]
        if budget is not None:
            paras = paras[: max(0, budget - used)]
        used += len(paras)
        if not paras:
            continue
        add(type="heading", text=T(sec["heading"], "heading"))
        for p in paras:
            add(type="paragraph", text=T(p, "paragraph"), source=num(p))
            # Step 3–4: the first paragraph with facts gets a table + chart right after it.
            # The table comes from the SOURCE text (digits already in page style), not the printed one.
            table = None if any(b["type"] == "table" for b in blocks) else P3.make_table(num(p), num(article["title"]))
            if table:
                # "group" = blocks kept together in one column (caption + its table/chart)
                add(type="caption", text=num(f"جدول 1: {table['caption']}"), group="t1")
                add(type="table", html=P3.table_to_html(table), cells=table, group="t1")
                reg = FONTS / FONT_FILES[style["font"]][0]
                bg = P2.THEMES[style["color_theme"]]["bg"]
                chart = P3.make_chart(table, style, reg, bg, out_dir / "chart_0.png")
                add(type="chart", src="chart_0.png", group="f1", **chart)
                add(type="caption", text=num(f"شكل 1: {table['chart_caption']}"), group="f1")

    if style["page_number"]:
        add(type="page_footer", text=num(str(rng.randint(1, 350))))
    for i, b in enumerate(blocks):
        b["bid"] = i
    return blocks


def group_blocks(blocks):
    """[[b], [caption, table], ...]: blocks that must stay in one column together:
    a heading with the block after it, and consecutive blocks with the same "group"."""
    groups = []
    for b in blocks:
        if b["type"] in ("title", "page_header", "page_footer"):
            continue
        after_heading = groups and groups[-1][-1]["type"] == "heading" and b["type"] != "heading"
        same_group = groups and b.get("group") and groups[-1][-1].get("group") == b["group"]
        if after_heading or same_group:
            groups[-1].append(b)
        else:
            groups.append([b])
    return groups


def trim_to_fit(blocks):
    """Fit-to-page, one step: drop the last paragraph (and its heading if it becomes empty);
    when no paragraph is left, drop the chart with its caption. Returns what was dropped.
    TODO(P2): smarter fitting (smaller font, fewer table rows, ...)."""
    idx = [i for i, b in enumerate(blocks) if b["type"] == "paragraph"]
    if idx:
        i = idx[-1]
        del blocks[i]
        nxt = blocks[i]["type"] if i < len(blocks) else None
        if blocks[i - 1]["type"] == "heading" and nxt in (None, "heading", "page_footer"):
            del blocks[i - 1]
        dropped = "paragraph"
    else:
        chart = next((b for b in blocks if b["type"] == "chart"), None)
        if not chart:
            return None
        blocks[:] = [b for b in blocks if b.get("group") != chart["group"]]
        dropped = "chart"
    for k, b in enumerate(blocks):
        b["bid"] = k
    return dropped


# ---------------------------------------------------------------------------
# Step 5 + 6 — HTML → PDF, measuring block AND word boxes in the browser (print mode)
# ---------------------------------------------------------------------------
JS_BOXES = """() => [...document.querySelectorAll('[data-bid]')].map(el => {
    const r = el.getBoundingClientRect();
    return {bid: +el.dataset.bid, type: el.dataset.type, box_css: [r.left, r.top, r.right, r.bottom]};
})"""
JS_OVERFLOW = """() => { const m = document.querySelector('main');
    return m.scrollHeight > m.clientHeight + 1 || m.scrollWidth > m.clientWidth + 1; }"""
JS_WORDS = """() => {
    // Word boxes straight from the browser layout: text = exact source string, logical order.
    const out = [];
    for (const el of document.querySelectorAll('[data-bid]')) {
        const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        let node;
        while ((node = walker.nextNode())) {
            const re = /\\S+/g; let m;
            while ((m = re.exec(node.data))) {
                const r = document.createRange();
                r.setStart(node, m.index); r.setEnd(node, m.index + m[0].length);
                const rs = [...r.getClientRects()].filter(q => q.width > 0);
                if (!rs.length) continue;
                out.push({bid: +el.dataset.bid, text: m[0], box_css: [
                    Math.min(...rs.map(q => q.left)), Math.min(...rs.map(q => q.top)),
                    Math.max(...rs.map(q => q.right)), Math.max(...rs.map(q => q.bottom))]});
            }
        }
    }
    return out;
}"""


class Renderer:
    """One browser for many pages (starting Chromium is the slow part)."""

    def __enter__(self):
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch(args=["--allow-file-access-from-files"])
        return self

    def __exit__(self, *exc):
        self.browser.close()
        self._pw.stop()


def render_once(renderer, blocks, style, out_dir: Path):
    reg, bold, _ = FONT_FILES[style["font"]]
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=True)
    html = env.get_template("page.html.j2").render(
        blocks=blocks, groups=group_blocks(blocks),
        font_url=Path(os.path.relpath(FONTS / reg, out_dir)).as_posix(),  # relative: no local paths in the HTML
        font_bold_url=Path(os.path.relpath(FONTS / bold, out_dir)).as_posix(),
        **P2.template_vars(style),
    )
    html_path, pdf_path = out_dir / "page.html", out_dir / "page.pdf"
    html_path.write_text(html, encoding="utf-8")

    w, h = P2.page_px(style["page_size"])
    page = renderer.browser.new_page(viewport={"width": w, "height": h})
    page.emulate_media(media="print")              # measure the same layout we print
    page.goto(html_path.resolve().as_uri())
    page.evaluate("() => document.fonts.ready.then(() => true)")
    res = {"font_loaded": page.evaluate("() => document.fonts.check('16px DocFont')"),
           "overflow": page.evaluate(JS_OVERFLOW),
           "boxes": page.evaluate(JS_BOXES), "words": page.evaluate(JS_WORDS)}
    page.pdf(path=str(pdf_path), prefer_css_page_size=True, print_background=True)
    page.close()
    return res


# ---------------------------------------------------------------------------
# Step 7 — PDF words, only to CHECK the browser words (PDF splits Arabic words badly)
# ---------------------------------------------------------------------------
def pdf_words(doc, boxes, dpi):
    s = dpi / 72  # PDF points → image pixels
    words = []
    for x0, y0, x1, y1, w, *_ in doc[0].get_text("words", sort=False):
        bb = [round(x0 * s), round(y0 * s), round(x1 * s), round(y1 * s)]
        cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
        bid = next((b["bid"] for b in boxes
                    if b["bbox"][0] <= cx <= b["bbox"][2] and b["bbox"][1] <= cy <= b["bbox"][3]), None)
        words.append({"text": nfkc(w), "bbox": bb, "bid": bid})
    return words


# ---------------------------------------------------------------------------
# Step 9 — QA from known data (answers computed by code, never by an LLM)
# ---------------------------------------------------------------------------
def make_qa(blocks, title, style):
    A = lambda s: P1.apply_numerals(str(s), style["numerals"])  # noqa: E731
    qa = []
    table = next((b for b in blocks if b["type"] == "table"), None)
    chart = next((b for b in blocks if b["type"] == "chart"), None)
    if table:
        rows = table["cells"]["rows"]
        year, val = rows[len(rows) // 2]
        qa.append({"q": f"كم بلغ عدد السكان عام {year}؟", "a": f"{val} ألفًا",
                   "type": "lookup", "evidence": [table["bid"]]})
        best = max(rows, key=lambda r: int(r[1]))
        qa.append({"q": "أي عام شهد أكبر عدد سكان في الجدول؟", "a": best[0],
                   "type": "compare", "evidence": [table["bid"]]})
    if chart:
        d = chart["data"]
        qa.append({"q": f"بكم زاد عدد السكان بين عامي {d['x'][0]} و{d['x'][-1]}؟",
                   "a": f"{A(d['y'][-1] - d['y'][0])} ألفًا", "type": "arithmetic", "evidence": [chart["bid"]]})
        qa.append({"q": "ما متوسط عدد السكان في الأعوام الظاهرة في الشكل (بالألف)؟",
                   "a": A(round(sum(d["y"]) / len(d["y"]))), "type": "arithmetic", "evidence": [chart["bid"]]})

    for b in blocks:  # extractive: span from the source, located in the printed text
        m = b["type"] == "paragraph" and re.search(rf"تقع {re.escape(title)} (.+?)[.،]", b["source"])
        printed = m and P1.locate_in_printed(m.group(1), b["text"])
        if printed:
            qa.append({"q": f"أين تقع {title}؟", "a": m.group(1), "a_printed": printed,
                       "type": "text", "evidence": [b["bid"]]})
            break

    if table:
        tcap = blocks[table["bid"] - 1]  # the caption is right before its table
        qa.append({"q": "ما عنوان الجدول؟", "a": tcap["text"], "type": "layout", "evidence": [tcap["bid"]]})
        sec = max((b for b in blocks if b["type"] == "heading" and b["bid"] < table["bid"]), key=lambda b: b["bid"])
        qa.append({"q": "ما عنوان القسم الذي يحتوي على الجدول؟", "a": sec["text"],
                   "type": "layout", "evidence": [sec["bid"]]})
    else:
        heads = [b for b in blocks if b["type"] == "heading"]
        if heads:
            qa.append({"q": "ما عنوان أول قسم في الصفحة؟", "a": heads[0]["text"],
                       "type": "layout", "evidence": [heads[0]["bid"]]})
    foot = next((b for b in blocks if b["type"] == "page_footer"), None)
    if foot:
        qa.append({"q": "ما رقم هذه الصفحة؟", "a": foot["text"], "type": "layout", "evidence": [foot["bid"]]})
    return qa


# ---------------------------------------------------------------------------
# Step 8 — automatic validation
# ---------------------------------------------------------------------------
REQUIRED = ("text_ok", "font_ok", "box_ok", "table_ok", "chart_ok", "color_ok", "one_page", "no_overflow", "qa_ok")


def block_source_words(b):
    if b["type"] == "table":
        t = b["cells"]
        return [w for cell in t["header"] + [c for r in t["rows"] for c in r] for w in cell.split()]
    return b.get("text", "").split()


def validate(doc, blocks, boxes, words, qa, meta, style):
    checks = {}
    # 1a. browser words == source words, per block (ground truth is complete and exact)
    checks["gt_words_match_source"] = all(
        [w["text"] for w in words if w["bid"] == b["bid"]] == block_source_words(b) for b in blocks)

    # 1b. every character on the page has a glyph in the chosen font (regular + bold)
    reg, bold, expect = FONT_FILES[style["font"]]
    fonts_ = [fitz.Font(fontfile=str(FONTS / f)) for f in {reg, bold}]
    chars = {c for b in blocks for w in block_source_words(b) for c in w}
    checks["missing_glyphs"] = sorted(c for c in chars if not all(f.has_glyph(ord(c)) for f in fonts_))
    checks["coverage_ok"] = not checks["missing_glyphs"]
    checks["text_ok"] = checks["gt_words_match_source"] and checks["coverage_ok"]

    # 1c. WARNING only: text read back from the PDF vs source (sorted characters, no spaces).
    #     Amiri ≈ 0. Some fonts (Noto Naskh) render perfectly but extract badly from Chromium PDFs.
    pw = pdf_words(doc, boxes, style["dpi"])
    cers = {}
    for b in blocks:
        if b["type"] != "chart":
            ref = "".join(sorted(nfkc("".join(block_source_words(b)))))
            hyp = "".join(sorted("".join(w["text"] for w in pw if w["bid"] == b["bid"])))
            cers[b["bid"]] = round(jiwer.cer(ref, hyp), 4) if ref else 0.0
    checks["pdf_char_cer_per_block"] = cers
    checks["pdf_text_ok"] = all(c <= 0.01 for c in cers.values())

    # 2. font: every text span in the PDF uses the chosen font (no silent fallback)
    fonts = {s["font"] for blk in doc[0].get_text("dict")["blocks"] for line in blk.get("lines", [])
             for s in line["spans"] if s["text"].strip()}
    checks["pdf_fonts"] = sorted(fonts)
    checks["font_ok"] = meta["font_loaded"] and all(expect in f for f in fonts)

    # 3. boxes: inside the page, horizontally inside its block, centre inside its block.
    #    (Vertically, tall fonts like Amiri draw a few px above/below the line box.)
    W, H = meta["image_size"]
    by_bid = {b["bid"]: b["bbox"] for b in boxes}

    def word_ok(w):
        x0, y0, x1, y1 = w["bbox"]
        bx0, by0, bx1, by1 = by_bid[w["bid"]]
        cy = (y0 + y1) / 2
        return 0 <= x0 and x1 <= W and 0 <= y0 and y1 <= H and bx0 - 3 <= x0 and x1 <= bx1 + 3 and by0 <= cy <= by1

    checks["bad_word_boxes"] = sum(not word_ok(w) for w in words)
    checks["box_ok"] = checks["bad_word_boxes"] == 0

    # 4. table cells printed; chart drawn with no missing glyphs (tofu)
    checks["table_ok"] = True
    for t in (b for b in blocks if b["type"] == "table"):
        printed = {w["text"] for w in words if w["bid"] == t["bid"]}
        checks["table_ok"] &= all(c in printed for r in t["cells"]["rows"] for c in r)
    checks["chart_ok"] = not any(b.get("missing_glyph_warnings") for b in blocks if b["type"] == "chart")

    # 5. colours readable (WCAG: body text ≥ 4.5, headings ≥ 3)
    th = P2.THEMES[style["color_theme"]]
    checks["contrast"] = {"text": P2.contrast_ratio(th["text"], th["bg"]),
                          "heading": P2.contrast_ratio(th["heading"], th["bg"])}
    checks["color_ok"] = checks["contrast"]["text"] >= 4.5 and checks["contrast"]["heading"] >= 3

    # 6. one page, nothing hidden
    checks["one_page"] = len(doc) == 1
    checks["no_overflow"] = not meta["overflow"]

    # 7. QA: extractive / lookup / layout answers really appear on the page
    page_text = " ".join(w["text"] for w in words)
    checks["qa_ok"] = all(q.get("a_printed", q["a"]).split()[0] in page_text
                          for q in qa if q["type"] in ("text", "lookup", "layout"))

    checks["passed"] = all(checks[k] for k in REQUIRED)
    return checks


# ---------------------------------------------------------------------------
# Debug overlay: blocks (thick, by type) + words (thin)
# ---------------------------------------------------------------------------
COLORS = {"title": "purple", "heading": "red", "paragraph": "blue", "caption": "orange", "table": "green",
          "chart": "magenta", "page_header": "brown", "page_footer": "brown"}


def draw_overlay(png: Path, boxes, words, out: Path):
    im = Image.open(png).convert("RGB")
    d = ImageDraw.Draw(im)
    s = max(1, im.width // 1200)
    for w in words:
        if w["bbox"]:
            d.rectangle(w["bbox"], outline=(0, 170, 255), width=s)
    for b in boxes:
        if not b["bbox"]:
            continue
        d.rectangle(b["bbox"], outline=COLORS[b["type"]], width=3 * s)
        d.text((b["bbox"][0] + 4 * s, b["bbox"][1] - 14 * s), f"{b['bid']} {b['type']}",
               fill=COLORS[b["type"]], font_size=13 * s)
    im.save(out)


# ---------------------------------------------------------------------------
# One page
# ---------------------------------------------------------------------------
def generate(style: dict, out_dir: Path, seed: int, renderer: Renderer, article=ARTICLE) -> dict:
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    blocks = build_blocks(article, style, rng, out_dir)

    dropped = []
    while True:  # fit to page: render; while it overflows, drop the last paragraph (then the chart)
        res = render_once(renderer, blocks, style, out_dir)
        if not res["overflow"]:
            break
        what = trim_to_fit(blocks)
        if not what:
            break
        dropped.append(what)

    dpi = style["dpi"]
    doc = fitz.open(out_dir / "page.pdf")
    pix = doc[0].get_pixmap(dpi=dpi)
    pix.save(out_dir / "page.png")
    scale = dpi / 96  # CSS px → image pixels
    boxes = res["boxes"]
    for b in boxes + res["words"]:
        b["bbox"] = [round(v * scale) for v in b.pop("box_css")]
    words = [{"text": w["text"], "bbox": w["bbox"], "bid": w["bid"]} for w in res["words"]]
    meta = {"overflow": res["overflow"], "font_loaded": res["font_loaded"], "image_size": [pix.width, pix.height]}

    title = P1.apply_numerals(article["title"], style["numerals"])
    qa = make_qa(blocks, title, style)
    checks = validate(doc, blocks, boxes, words, qa, meta, style)
    draw_overlay(out_dir / "page.png", boxes, words, out_dir / "overlay.png")

    by_bid = {b["bid"]: b["bbox"] for b in boxes}
    gt_blocks = []
    for b in blocks:
        g = {"bid": b["bid"], "type": b["type"], "bbox": by_bid[b["bid"]]}
        if b["type"] == "table":
            g.update(html=b["html"], cells=b["cells"])
        elif b["type"] == "chart":
            g.update(chart_type=b["chart_type"], data=b["data"], image=b["src"])
        else:
            g["text"] = b["text"]
        gt_blocks.append(g)

    gt = {
        "id": f"{article['id']}_p1",
        "source": {"title": article["title"], "url": article["url"], "note": article["note"]},
        "seed": seed,
        "style": style,
        "measured": {"diacritic_ratio": P1.diacritic_ratio(" ".join(b.get("text", "") for b in blocks)),
                     "words": len(words), "trimmed_paragraphs": dropped.count("paragraph"),
                     "dropped_chart": "chart" in dropped},
        "image_size": meta["image_size"],
        "coords": f"image pixels at {dpi} DPI, [x0, y0, x1, y1], origin top-left",
        "blocks": gt_blocks,
        "reading_order": [b["bid"] for b in blocks],  # HTML order; RTL columns fill right → left
        "words": words,
        "qa": qa,
        "validation": checks,
    }

    if style["degrade"] != "none":  # P4: scanned look; boxes follow geometric changes
        bg = P2.THEMES[style["color_theme"]]["bg"]
        img, ops, move = P4.degrade(Image.open(out_dir / "page.png").convert("RGB"), style["degrade"], rng, bg)
        img.save(out_dir / "page_degraded.png")
        dblocks = [{"bid": b["bid"], "type": b["type"], "bbox": move(b["bbox"])} for b in boxes]
        dwords = [{**w, "bbox": move(w["bbox"])} for w in words]
        gt["degraded"] = {"image": "page_degraded.png", "ops": ops,
                          "blocks": [{"bid": b["bid"], "bbox": b["bbox"]} for b in dblocks],
                          "word_bboxes": [w["bbox"] for w in dwords]}
        draw_overlay(out_dir / "page_degraded.png", dblocks, dwords, out_dir / "overlay_degraded.png")

    (out_dir / "page.json").write_text(json.dumps(gt, ensure_ascii=False, indent=1), encoding="utf-8")
    return gt


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", action="append", metavar="KEY=VALUE", help="fix a style variable (repeatable)")
    ap.add_argument("--random-style", action="store_true", help="sample every 'done' variable")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="output/example_000")
    args = ap.parse_args()

    style = sample_style(load_space(), random.Random(args.seed), args.random_style, parse_overrides(args.set))
    out_dir = Path(args.out) if Path(args.out).is_absolute() else ROOT / args.out
    with Renderer() as r:
        gt = generate(style, out_dir, args.seed, r)

    v = gt["validation"]
    print("style:", style)
    print(f"blocks: {len(gt['blocks'])}  words: {len(gt['words'])}  qa: {len(gt['qa'])}  "
          f"image: {gt['image_size']}  trimmed paragraphs: {gt['measured']['trimmed_paragraphs']}")
    print("checks:", {k: v[k] for k in REQUIRED}, "| pdf_text_ok:", v["pdf_text_ok"])
    if v["missing_glyphs"]:
        print("missing glyphs:", v["missing_glyphs"])
    print("PASSED" if v["passed"] else "REJECTED", "→", out_dir)


if __name__ == "__main__":
    main()
