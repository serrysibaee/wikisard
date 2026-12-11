"""
WikiSARD — one example page, end to end.

Follows papers/01_WikiSARD.md, section 8 (steps 3–9) on ONE article:

    article text → table (verified) → chart (+ data) → HTML (Jinja2)
        → PDF (Playwright/Chromium) + block boxes
        → PNG 300 DPI (PyMuPDF) → word boxes → QA → validation → page.json

The article is the made-up "مدينة المثال" example from section 1 of the guide,
so this runs offline. Replace ARTICLE with a real Wikipedia article (step 2) later.

Run:
    .venv/bin/python make_example_page.py                     # Amiri, 18px, 2 columns, western digits
    .venv/bin/python make_example_page.py --numerals arabic   # ١٢٣ digits
    .venv/bin/python make_example_page.py --random-style --seed 7
"""

import argparse
import json
import os
import random
import re
import unicodedata
import warnings
from pathlib import Path

import arabic_reshaper
import pymupdf as fitz  # PyMuPDF
import jiwer
import matplotlib
from bidi.algorithm import get_display
from jinja2 import Environment, FileSystemLoader
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parent
FONTS = ROOT / "fonts"
TEMPLATES = ROOT / "templates"

# ---------------------------------------------------------------------------
# Style space (later: configs/style_space.yaml)
# ---------------------------------------------------------------------------
FONT_FILES = {
    # name: (regular, bold, substring we expect in the PDF font name)
    "Amiri": ("Amiri-Regular.ttf", "Amiri-Bold.ttf", "Amiri"),
    "ScheherazadeNew": ("ScheherazadeNew-Regular.ttf", "ScheherazadeNew-Bold.ttf", "ScheherazadeNew"),
    # Noto Naskh Arabic has no ( ) % - glyphs → pages with those fail the coverage check.
    "NotoNaskhArabic": ("NotoNaskhArabic-Regular.ttf", "NotoNaskhArabic-Bold.ttf", "NotoNaskhArabic"),
}
SIZES_PX = [16, 17, 18, 19, 20]
COLUMNS = [1, 2]

CSS_TO_IMG = 300 / 96  # CSS px      → 300-DPI pixels
PT_TO_IMG = 300 / 72   # PDF points  → 300-DPI pixels
A4_HEIGHT_MM, BODY_PAD_MM, HEADER_MM = 297, 18 + 16, 22

# ---------------------------------------------------------------------------
# Input article (made-up numbers, see guide section 1)
# ---------------------------------------------------------------------------
ARTICLE = {
    "id": "arwiki_000123",
    "title": "مدينة المثال",
    "url": None,  # real articles: keep the Wikipedia URL for attribution (CC BY-SA)
    "note": "Made-up example text from the guide (section 1). Not real data.",
    "sections": [
        {"heading": "نظرة عامة", "paragraphs": [
            "تقع مدينة المثال على ساحل البحر. بلغ عدد سكانها 120 ألف نسمة عام 2000، "
            "و150 ألفًا عام 2010، و190 ألفًا عام 2020. وتعد من أسرع مدن المنطقة نموًا "
            "بفضل موقعها على طرق التجارة البحرية.",
        ]},
        {"heading": "التاريخ", "paragraphs": [
            "نشأت المدينة قرية صغيرة للصيادين، ثم توسعت بعد بناء الميناء القديم. "
            "وقد مرت عليها حضارات كثيرة تركت آثارها في الأسواق والمساجد والبيوت القديمة.",
            "وفي القرن الماضي أصبحت المدينة مركزًا إداريًا للإقليم، فبنيت فيها المدارس "
            "والمستشفيات والطرق الحديثة، وازداد عدد الوافدين إليها من القرى المجاورة.",
        ]},
        {"heading": "السكان", "paragraphs": [], "has_numbers": True},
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

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def apply_numerals(s: str, numerals: str) -> str:
    return s.translate(AR_DIGITS) if numerals == "arabic" else s


# matplotlib < 3.11 draws letters one by one (no joining, left-to-right), so Arabic must be
# reshaped + reordered first. matplotlib >= 3.11 shapes Arabic itself; reshaping there
# REVERSES the text again and needs presentation-form glyphs many fonts lack (→ tofu).
MPL_SHAPES_ARABIC = tuple(int(v) for v in matplotlib.__version__.split(".")[:2]) >= (3, 11)


def ar(s: str) -> str:
    """For matplotlib labels only. Ground truth always keeps the original string."""
    return s if MPL_SHAPES_ARABIC else get_display(arabic_reshaper.reshape(s))


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s)


# ---------------------------------------------------------------------------
# Step 3 — table from the text, every cell verified against the source
# ---------------------------------------------------------------------------
POP_RE = re.compile(r"(\d+)\s+ألف\S*(?:\s+نسمة)?\s+عام\s+(\d{4})")  # \d also matches ٠-٩


def make_table(paragraph: str):
    rows = [[year, num] for num, year in POP_RE.findall(paragraph)]
    if len(rows) < 2:
        return None
    for row in rows:  # verification: every cell string must be in the source
        for cell in row:
            assert cell in paragraph, f"cell {cell!r} not in source → drop table"
    return {"header": ["السنة", "عدد السكان (ألف)"], "rows": rows}


def table_to_html(t) -> str:
    head = "".join(f"<th>{h}</th>" for h in t["header"])
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in t["rows"])
    return f"<table><tr>{head}</tr>{body}</table>"


# ---------------------------------------------------------------------------
# Step 4 — chart image + exact data (original Arabic strings, not reshaped)
# ---------------------------------------------------------------------------
def make_chart(table, font_name, numerals, out_png: Path):
    regular = FONTS / FONT_FILES[font_name][0]
    font_manager.fontManager.addfont(str(regular))
    family = font_manager.FontProperties(fname=str(regular)).get_name()
    plt.rcParams["font.family"] = family

    x = [r[0] for r in table["rows"]]                      # strings as printed
    y = [int(r[1]) for r in table["rows"]]                 # int("١٢٠") == 120 too
    data = {"x_label": table["header"][0], "y_label": table["header"][1], "x": x, "y": y}

    with warnings.catch_warnings(record=True) as log:  # catch "Glyph ... missing" = tofu
        warnings.simplefilter("always")
        fig, ax = plt.subplots(figsize=(4, 2.8), dpi=300)
        bars = ax.bar(range(len(x)), y, color="#3b6ea5", width=0.6)
        ax.set_xticks(range(len(x)), [ar(v) for v in x])
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: apply_numerals(f"{v:.0f}", numerals)))
        for b, v in zip(bars, y):  # value labels on top of bars
            ax.text(b.get_x() + b.get_width() / 2, v, apply_numerals(str(v), numerals),
                    ha="center", va="bottom", fontsize=9)
        ax.set_xlabel(ar(data["x_label"]))
        ax.set_ylabel(ar(data["y_label"]))
        ax.set_ylim(0, max(y) * 1.15)
        ax.spines[["top", "right"]].set_visible(False)
        fig.savefig(out_png, bbox_inches="tight")
        plt.close(fig)
    missing = sorted({str(w.message) for w in log if "missing from font" in str(w.message)})
    return {"chart_type": "bar", "data": data, "missing_glyph_warnings": missing}


# ---------------------------------------------------------------------------
# Blocks (= content of the page, in reading order)
# ---------------------------------------------------------------------------
def build_blocks(article, numerals, font_name, out_dir: Path):
    A = lambda s: apply_numerals(s, numerals)  # noqa: E731
    blocks = []

    def add(**b):
        b["bid"] = len(blocks)
        blocks.append(b)
        return b

    add(type="title", text=A(article["title"]))
    all_paras = [A(p) for s in article["sections"] for p in s["paragraphs"]]
    for sec in article["sections"]:
        add(type="heading", text=A(sec["heading"]))
        for p in sec["paragraphs"]:
            add(type="paragraph", text=A(p))
        if sec.get("has_numbers"):
            src = next(p for p in all_paras if POP_RE.search(p))
            table = make_table(src)
            if table:
                # "group" = blocks kept together in one column (caption + its table/chart)
                add(type="caption", text=A(f"جدول 1: تطور عدد سكان {article['title']}"), group="t1")
                add(type="table", html=table_to_html(table), cells=table, group="t1")
                chart = make_chart(table, font_name, numerals, out_dir / "chart_0.png")
                add(type="chart", src="chart_0.png", group="f1", **chart)
                add(type="caption", text=A(f"شكل 1: عدد سكان {article['title']} (ألف نسمة)"), group="f1")
    return blocks


# ---------------------------------------------------------------------------
# Step 5 + 6 — HTML → PDF (+ block boxes measured in print mode) → PNG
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


def group_blocks(blocks):
    """[[b], [caption, table], ...]: consecutive blocks with the same "group" stay together."""
    groups = []
    for b in blocks:
        if b["type"] == "title":
            continue
        if groups and b.get("group") and groups[-1][-1].get("group") == b["group"]:
            groups[-1].append(b)
        else:
            groups.append([b])
    return groups


def render(blocks, style, out_dir: Path):
    reg, bold, _ = FONT_FILES[style["font"]]
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=True)
    html = env.get_template("page.html.j2").render(
        blocks=blocks,
        groups=group_blocks(blocks),
        font_url=Path(os.path.relpath(FONTS / reg, out_dir)).as_posix(),  # relative: no local paths in the HTML
        font_bold_url=Path(os.path.relpath(FONTS / bold, out_dir)).as_posix(),
        font_size=style["size_px"],
        columns=style["columns"],
        main_height_mm=A4_HEIGHT_MM - BODY_PAD_MM - HEADER_MM,
    )
    html_path, pdf_path = out_dir / "page.html", out_dir / "page.pdf"
    html_path.write_text(html, encoding="utf-8")

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--allow-file-access-from-files"])
        page = browser.new_page(viewport={"width": 794, "height": 1123})  # A4 at 96 px/inch
        page.emulate_media(media="print")              # measure the same layout we print
        page.goto(html_path.resolve().as_uri())
        page.evaluate("() => document.fonts.ready.then(() => true)")
        font_ok = page.evaluate("() => document.fonts.check('16px DocFont')")
        overflow = page.evaluate(JS_OVERFLOW)
        boxes = page.evaluate(JS_BOXES)
        dom_words = page.evaluate(JS_WORDS)
        page.pdf(path=str(pdf_path), prefer_css_page_size=True, print_background=True)
        browser.close()

    doc = fitz.open(pdf_path)
    pix = doc[0].get_pixmap(dpi=300)
    pix.save(out_dir / "page.png")
    for b in boxes + dom_words:
        b["bbox"] = [round(v * CSS_TO_IMG) for v in b.pop("box_css")]
    words = [{"text": w["text"], "bbox": w["bbox"], "bid": w["bid"]} for w in dom_words]
    return doc, boxes, words, {"overflow": overflow, "font_loaded": font_ok,
                        "image_size": [pix.width, pix.height]}


# ---------------------------------------------------------------------------
# Step 7 — word ground truth
#   Main source: the browser (JS_WORDS above) → exact text, exact block link.
#   PDF words (below) are only used to CHECK it: PDF text extraction splits Arabic
#   words at marks / digits (e.g. "ألفًا" → "أل" + "ًفا"), so it is a poor ground truth.
# ---------------------------------------------------------------------------
def pdf_words(doc, boxes):
    words = []
    for x0, y0, x1, y1, w, *_ in doc[0].get_text("words", sort=False):
        bb = [round(x0 * PT_TO_IMG), round(y0 * PT_TO_IMG), round(x1 * PT_TO_IMG), round(y1 * PT_TO_IMG)]
        cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
        bid = next((b["bid"] for b in boxes
                    if b["bbox"][0] <= cx <= b["bbox"][2] and b["bbox"][1] <= cy <= b["bbox"][3]), None)
        words.append({"text": nfkc(w), "bbox": bb, "bid": bid})
    return words


# ---------------------------------------------------------------------------
# Step 9 — QA from known data (answers computed by code, never by an LLM)
# ---------------------------------------------------------------------------
def make_qa(blocks, title, numerals):
    A = lambda s: apply_numerals(str(s), numerals)  # noqa: E731
    qa = []
    table = next(b for b in blocks if b["type"] == "table")
    chart = next(b for b in blocks if b["type"] == "chart")
    tcap = next(b for b in blocks if b["type"] == "caption")
    rows = table["cells"]["rows"]

    year, val = rows[len(rows) // 2]
    qa.append({"q": f"كم بلغ عدد سكان المدينة عام {year}؟", "a": f"{val} ألفًا",
               "type": "lookup", "evidence": [table["bid"]]})

    best = max(rows, key=lambda r: int(r[1]))
    qa.append({"q": "أي عام شهد أكبر عدد سكان في الجدول؟", "a": best[0],
               "type": "compare", "evidence": [table["bid"]]})

    d = chart["data"]
    diff = d["y"][-1] - d["y"][0]
    qa.append({"q": f"بكم زاد عدد السكان بين عامي {d['x'][0]} و{d['x'][-1]}؟", "a": f"{A(diff)} ألفًا",
               "type": "arithmetic", "evidence": [chart["bid"]]})
    qa.append({"q": "ما متوسط عدد السكان في الأعوام الظاهرة في الشكل (بالألف)؟",
               "a": A(round(sum(d["y"]) / len(d["y"]))), "type": "arithmetic", "evidence": [chart["bid"]]})

    for b in blocks:  # extractive: span from a paragraph
        m = b["type"] == "paragraph" and re.search(rf"تقع {re.escape(title)} (.+?)[.،]", b["text"])
        if m:
            qa.append({"q": f"أين تقع {title}؟", "a": m.group(1), "type": "text", "evidence": [b["bid"]]})
            break

    qa.append({"q": "ما عنوان الجدول؟", "a": tcap["text"], "type": "layout", "evidence": [tcap["bid"]]})
    sec = max((b for b in blocks if b["type"] == "heading" and b["bid"] < table["bid"]), key=lambda b: b["bid"])
    qa.append({"q": "ما عنوان القسم الذي يحتوي على الجدول؟", "a": sec["text"],
               "type": "layout", "evidence": [sec["bid"]]})
    return qa


# ---------------------------------------------------------------------------
# Step 8 — automatic validation
# ---------------------------------------------------------------------------
def block_source_words(b):
    if b["type"] == "table":
        t = b["cells"]
        return [w for cell in t["header"] + [c for r in t["rows"] for c in r] for w in cell.split()]
    return b.get("text", "").split()


def validate(doc, blocks, boxes, words, qa, meta, font_name):
    checks = {}
    # 1a. DOM words == source words, per block (ground truth is complete and exact)
    checks["gt_words_match_source"] = all(
        [w["text"] for w in words if w["bid"] == b["bid"]] == block_source_words(b) for b in blocks)

    # 1b. every character on the page has a glyph in the chosen font (regular + bold)
    reg, bold, _ = FONT_FILES[font_name]
    fonts_ = [fitz.Font(fontfile=str(FONTS / f)) for f in {reg, bold}]
    chars = {c for b in blocks for w in block_source_words(b) for c in w}
    checks["missing_glyphs"] = sorted(c for c in chars if not all(f.has_glyph(ord(c)) for f in fonts_))
    checks["coverage_ok"] = not checks["missing_glyphs"]

    # 1c. WARNING only: text read back from the PDF vs source (sorted characters, no
    #     spaces, because PDF word splits and RTL order differ). Amiri ≈ 0. Some fonts
    #     (e.g. Noto Naskh) render perfectly but extract badly from Chromium PDFs,
    #     so this measures "is the PDF text layer usable", not "is the image right".
    pw = pdf_words(doc, boxes)
    cers = {}
    for b in blocks:
        if b["type"] == "chart":
            continue
        ref = "".join(sorted(nfkc("".join(block_source_words(b)))))
        hyp = "".join(sorted("".join(w["text"] for w in pw if w["bid"] == b["bid"])))
        cers[b["bid"]] = round(jiwer.cer(ref, hyp), 4) if ref else 0.0
    checks["pdf_char_cer_per_block"] = cers
    checks["pdf_text_ok"] = all(c <= 0.01 for c in cers.values())
    checks["text_ok"] = checks["gt_words_match_source"] and checks["coverage_ok"]
    checks["pdf_words_outside_blocks"] = sum(w["bid"] is None for w in pw)

    # 2. font: every text span uses the chosen font (no silent fallback)
    fonts = {s["font"] for blk in doc[0].get_text("dict")["blocks"] for line in blk.get("lines", [])
             for s in line["spans"] if s["text"].strip()}
    expect = FONT_FILES[font_name][2]
    checks["pdf_fonts"] = sorted(fonts)
    checks["font_ok"] = meta["font_loaded"] and all(expect in f for f in fonts)

    # 3. boxes: every word is inside the page, its centre is inside its own block,
    #    and it sits horizontally inside that block. (Vertically, tall fonts like Amiri
    #    draw a few px above/below the line box, so we only test the centre there.)
    W, H = meta["image_size"]
    by_bid = {b["bid"]: b["bbox"] for b in boxes}

    def word_ok(w):
        x0, y0, x1, y1 = w["bbox"]
        bx0, by0, bx1, by1 = by_bid[w["bid"]]
        cy = (y0 + y1) / 2
        in_page = 0 <= x0 and x1 <= W and 0 <= y0 and y1 <= H
        return in_page and bx0 - 3 <= x0 and x1 <= bx1 + 3 and by0 <= cy <= by1

    checks["bad_word_boxes"] = sum(not word_ok(w) for w in words)
    checks["box_ok"] = checks["bad_word_boxes"] == 0 and checks["pdf_words_outside_blocks"] == 0

    # 4. table: every source cell is printed in the table block
    t = next(b for b in blocks if b["type"] == "table")
    printed = {w["text"] for w in words if w["bid"] == t["bid"]}
    checks["table_ok"] = all(c in printed for r in t["cells"]["rows"] for c in r)

    # 4b. chart: matplotlib drew every glyph (no tofu boxes in the image)
    checks["chart_ok"] = not any(b.get("missing_glyph_warnings") for b in blocks if b["type"] == "chart")

    # 5. one page, nothing hidden
    checks["one_page"] = len(doc) == 1
    checks["no_overflow"] = not meta["overflow"]

    # 6. QA: extractive / lookup answers really appear on the page
    page_text = " ".join(w["text"] for w in words)
    checks["qa_ok"] = all(q["a"].split()[0] in page_text for q in qa if q["type"] in ("text", "lookup", "layout"))

    checks["passed"] = all(checks[k] for k in ("text_ok", "font_ok", "box_ok", "table_ok", "chart_ok", "one_page", "no_overflow", "qa_ok"))
    return checks


# ---------------------------------------------------------------------------
# Debug overlay: blocks (thick, by type) + words (thin)
# ---------------------------------------------------------------------------
COLORS = {"title": "purple", "heading": "red", "paragraph": "blue", "caption": "orange",
          "table": "green", "chart": "magenta"}


def draw_overlay(png: Path, boxes, words, out: Path):
    im = Image.open(png).convert("RGB")
    d = ImageDraw.Draw(im)
    for w in words:
        d.rectangle(w["bbox"], outline=(0, 170, 255), width=2)
    for b in boxes:
        d.rectangle(b["bbox"], outline=COLORS[b["type"]], width=6)
        d.text((b["bbox"][0] + 8, b["bbox"][1] - 28), f"{b['bid']} {b['type']}", fill=COLORS[b["type"]],
               font_size=26)
    im.save(out)


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", choices=FONT_FILES, default="Amiri")
    ap.add_argument("--size", type=int, default=18)
    ap.add_argument("--columns", type=int, choices=COLUMNS, default=2)
    ap.add_argument("--numerals", choices=["western", "arabic"], default="western")
    ap.add_argument("--random-style", action="store_true", help="sample the style instead")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="output/example_000")
    args = ap.parse_args()

    if args.random_style:
        rng = random.Random(args.seed)
        args.font, args.size = rng.choice(list(FONT_FILES)), rng.choice(SIZES_PX)
        args.columns, args.numerals = rng.choice(COLUMNS), rng.choice(["western", "arabic"])
    style = {"font": args.font, "size_px": args.size, "layout": f"{args.columns}col", "columns": args.columns,
             "diacritics": False, "numerals": args.numerals}

    out_dir = ROOT / args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    blocks = build_blocks(ARTICLE, args.numerals, args.font, out_dir)
    doc, boxes, words, meta = render(blocks, style, out_dir)
    title = apply_numerals(ARTICLE["title"], args.numerals)
    qa = make_qa(blocks, title, args.numerals)
    checks = validate(doc, blocks, boxes, words, qa, meta, args.font)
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

    style.pop("columns")
    gt = {
        "id": f"{ARTICLE['id']}_p1",
        "source": {"title": ARTICLE["title"], "url": ARTICLE["url"], "note": ARTICLE["note"]},
        "style": style,
        "image_size": meta["image_size"],
        "coords": "image pixels at 300 DPI, [x0, y0, x1, y1], origin top-left",
        "blocks": gt_blocks,
        "reading_order": [b["bid"] for b in blocks],  # HTML order; RTL columns fill right → left
        "words": words,
        "qa": qa,
        "validation": checks,
    }
    (out_dir / "page.json").write_text(json.dumps(gt, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"style: {style}")
    print(f"blocks: {len(blocks)}  words: {len(words)}  qa: {len(qa)}  image: {meta['image_size']}")
    print("validation:", {k: v for k, v in checks.items() if k not in ("pdf_char_cer_per_block", "pdf_fonts")})
    print("pdf fonts:", checks["pdf_fonts"])
    print(f"→ {out_dir}/  (page.png, page.pdf, page.json, overlay.png)")


if __name__ == "__main__":
    main()
