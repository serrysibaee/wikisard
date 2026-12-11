"""P3 — tables and charts.

Rule: the table / chart DATA is the ground truth. Styles change only how it looks.
Table styles are CSS classes in templates/page.html.j2 (.t-grid, .t-zebra, ...);
the HTML stored in page.json stays plain (no classes), which is what TEDS compares.
"""

import math
import re
import warnings
from html import escape
from pathlib import Path

import arabic_reshaper
import matplotlib
from bidi.algorithm import get_display

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from variations.text import apply_numerals  # noqa: E402

# ---- tables ------------------------------------------------------------------------
POP_RE = re.compile(r"(\d+)\s+ألف\S*(?:\s+نسمة)?\s+عام\s+(\d{4})")  # \d also matches ٠-٩


def make_table(paragraph: str, title: str):
    """Table of (year, population) facts found in the paragraph, or None.
    Every cell must be in the text. Also returns the captions for the table and its chart.
    TODO(P3): more patterns (percentages, areas, dates), or an LLM + this same verification."""
    rows = [[year, num] for num, year in POP_RE.findall(paragraph)]
    if len(rows) < 2:
        return None
    if not all(cell in paragraph for row in rows for cell in row):
        return None  # a cell not found in the source → drop the table
    return {"header": ["السنة", "عدد السكان (ألف)"], "rows": rows,
            "caption": f"تطور عدد سكان {title}", "chart_caption": f"عدد سكان {title} (ألف نسمة)"}


def table_to_html(t) -> str:
    """Plain HTML for the answer key. TODO(P3): rowspan/colspan for merged cells, 2 header rows."""
    head = "".join(f"<th>{h}</th>" for h in t["header"])
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in t["rows"])
    return f"<table><tr>{head}</tr>{body}</table>"


# ---- charts ------------------------------------------------------------------------
# matplotlib < 3.11 draws letters one by one (no joining, left-to-right), so Arabic must be
# reshaped + reordered first. matplotlib >= 3.11 shapes Arabic itself; reshaping there
# REVERSES the text again and needs presentation-form glyphs many fonts lack (→ tofu).
MPL_SHAPES_ARABIC = tuple(int(v) for v in matplotlib.__version__.split(".")[:2]) >= (3, 11)


def ar(s: str) -> str:
    """For matplotlib labels only. Ground truth always keeps the original string."""
    return s if MPL_SHAPES_ARABIC else get_display(arabic_reshaper.reshape(s))


PALETTES = {
    "blue": ["#3b6ea5", "#7aa6d6", "#1f4e79", "#a9c6e8"],
    "green": ["#3f7d4e", "#7fb88d", "#24502f", "#b5d9bd"],
    "gray": ["#555555", "#8c8c8c", "#2b2b2b", "#bdbdbd"],
    "warm": ["#c0504d", "#f39c4a", "#8e3b2f", "#f4c27a"],
}


def make_chart(table, style: dict, font_file: Path, bg: str, out_png: Path):
    """Draw the table as a chart. Returns the chart ground truth + any missing-glyph warnings."""
    font_manager.fontManager.addfont(str(font_file))
    plt.rcParams["font.family"] = font_manager.FontProperties(fname=str(font_file)).get_name()
    num = lambda v: apply_numerals(str(v), style["numerals"])  # noqa: E731

    x = [r[0] for r in table["rows"]]           # strings as printed
    y = [int(r[1]) for r in table["rows"]]      # int("١٢٠") == 120 too
    data = {"x_label": table["header"][0], "y_label": table["header"][1], "x": x, "y": y}
    colors = PALETTES[style["chart_palette"]]
    kind = style["chart_type"]

    with warnings.catch_warnings(record=True) as log:  # catch "Glyph ... missing" = tofu
        warnings.simplefilter("always")
        fig, ax = plt.subplots(figsize=(4, 2.8), dpi=300, facecolor=bg)
        ax.set_facecolor(bg)
        pos = range(len(x))
        if kind == "pie":
            total = sum(y)
            ax.pie(y, labels=[ar(v) for v in x], colors=colors[: len(y)], startangle=90, counterclock=False,
                   autopct=(lambda p: num(round(p * total / 100))) if style["chart_value_labels"] else None,
                   wedgeprops={"edgecolor": bg})
            ax.set_title(ar(data["y_label"]), fontsize=10)
        else:
            if kind == "bar":
                ax.bar(pos, y, color=colors[0], width=0.6)
            elif kind == "hbar":
                ax.barh(pos, y, color=colors[0], height=0.6)
            else:  # line
                ax.plot(pos, y, color=colors[0], marker="o", linewidth=2)
            val_axis = ax.xaxis if kind == "hbar" else ax.yaxis
            (ax.set_yticks if kind == "hbar" else ax.set_xticks)(pos, [ar(v) for v in x])
            val_axis.set_major_formatter(FuncFormatter(lambda v, _: num(f"{v:.0f}")))
            if style["chart_value_labels"]:
                for i, v in enumerate(y):
                    if kind == "hbar":
                        ax.text(v, i, " " + num(v), va="center", ha="left", fontsize=9)
                    else:
                        ax.text(i, v, num(v), ha="center", va="bottom", fontsize=9)
            if style["chart_grid"]:
                ax.grid(axis="x" if kind == "hbar" else "y", alpha=0.4)
                ax.set_axisbelow(True)
            (ax.set_ylabel if kind == "hbar" else ax.set_xlabel)(ar(data["x_label"]))
            (ax.set_xlabel if kind == "hbar" else ax.set_ylabel)(ar(data["y_label"]))
            (ax.set_xlim if kind == "hbar" else ax.set_ylim)(0, max(y) * 1.18)
            ax.spines[["top", "right"]].set_visible(False)
        fig.savefig(out_png, bbox_inches="tight", facecolor=bg)
        plt.close(fig)
    missing = sorted({str(w.message) for w in log if "missing from font" in str(w.message)})
    return {"chart_type": kind, "data": data, "missing_glyph_warnings": missing}


# ---- SVG charts (task P3.5) -----------------------------------------------------------
# Tested starter, NOT connected to the pipeline yet. Drawn by the browser: Arabic is shaped
# correctly, and every bar and every text (data-role="x_tick", "value_label", ...) gets a
# measured box. See docs/TEAM_PLAN.md, task P3.5, for how to connect it.
def nice_step(x: float) -> int:
    """A round tick step near x: 54 → 50, 7 → 5, 230 → 200."""
    p = 10 ** int(math.log10(x))
    m = x / p
    return max(1, int((1 if m < 2 else 2 if m < 5 else 5) * p))


def svg_bar_chart(data: dict, num, color="#3b6ea5", w=420, h=280, rtl=False) -> str:
    """Bar chart as inline SVG. Every mark and text has data-role, so the browser measures its box.
    data = {"x": [...], "y": [...], "x_label": ..., "y_label": ...};  num(v) writes v in page digits.
    rtl=True: first category on the right, y axis on the right."""
    side, other = 50, 15                                   # room for the y axis / the other side
    left, right = (other, side) if rtl else (side, other)
    top, bottom = 20, 55
    pw, ph = w - left - right, h - top - bottom
    ymax, n = max(data["y"]) * 1.15, len(data["x"])
    slot = pw / n
    sy = lambda v: top + ph - v / ymax * ph               # value → y pixel  # noqa: E731
    ax_x = left + pw if rtl else left                      # where the y axis is
    tick_x, anchor = (ax_x + 6, "start") if rtl else (ax_x - 6, "end")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" class="chart">',
           f'<line x1="{left}" y1="{top + ph}" x2="{left + pw}" y2="{top + ph}" stroke="#333"/>']
    for t in range(0, int(ymax) + 1, nice_step(ymax / 4)):
        out.append(f'<text data-role="y_tick" x="{tick_x}" y="{sy(t) + 4:.1f}" text-anchor="{anchor}" '
                   f'font-size="11">{num(t)}</text>')
    for i, (x, y) in enumerate(zip(data["x"], data["y"])):
        cx = left + slot * ((n - 1 - i if rtl else i) + 0.5)
        out.append(f'<rect data-role="bar" data-index="{i}" x="{cx - slot * 0.3:.1f}" y="{sy(y):.1f}" '
                   f'width="{slot * 0.6:.1f}" height="{top + ph - sy(y):.1f}" fill="{color}"/>')
        out.append(f'<text data-role="value_label" data-index="{i}" x="{cx:.1f}" y="{sy(y) - 4:.1f}" '
                   f'text-anchor="middle" font-size="11">{num(y)}</text>')
        out.append(f'<text data-role="x_tick" data-index="{i}" x="{cx:.1f}" y="{top + ph + 16}" '
                   f'text-anchor="middle" font-size="11">{escape(x)}</text>')
    out.append(f'<text data-role="x_title" x="{left + pw / 2}" y="{h - 8}" text-anchor="middle" '
               f'font-size="12">{escape(data["x_label"])}</text>')
    ty = w - 14 if rtl else 14
    out.append(f'<text data-role="y_title" transform="translate({ty} {top + ph / 2}) rotate(-90)" '
               f'text-anchor="middle" font-size="12">{escape(data["y_label"])}</text>')
    out.append("</svg>")
    return "".join(out)
