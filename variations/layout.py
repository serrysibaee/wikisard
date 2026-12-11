"""P2 — page layout, page elements and colour.

Values here go into templates/page.html.j2 (CSS). New page elements (lists, footnotes,
infobox, ...) are new block types: add them in build_blocks (make_example_page.py) and
in the template, each with data-bid / data-type so their boxes are measured.
"""

PAGE_SIZES_MM = {"A4": (210, 297), "A5": (148, 210), "Letter": (215.9, 279.4)}

# How many paragraphs of the article to use before fitting to the page.
TEXT_AMOUNT = {"short": 2, "medium": 4, "long": None}  # None = all

THEMES = {
    #           text       background  headings   rules      table header  zebra rows
    "plain":   dict(text="#111111", bg="#ffffff", heading="#111111", rule="#333333", th_bg="#e8e8e8", zebra="#f3f3f3"),
    "sepia":   dict(text="#3b2f22", bg="#f6efdf", heading="#5a3e1b", rule="#8a6d45", th_bg="#e6d8b8", zebra="#efe5cc"),
    "blue":    dict(text="#1a1a1a", bg="#ffffff", heading="#1f4e79", rule="#1f4e79", th_bg="#d6e4f0", zebra="#eef4fa"),
    "gray_bg": dict(text="#202020", bg="#ececec", heading="#000000", rule="#555555", th_bg="#d0d0d0", zebra="#e2e2e2"),
}


def page_px(page_size: str):
    """CSS pixels (96 per inch) for the browser viewport."""
    w_mm, h_mm = PAGE_SIZES_MM[page_size]
    return round(w_mm / 25.4 * 96), round(h_mm / 25.4 * 96)


def _luminance(hex_color: str) -> float:
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(fg: str, bg: str) -> float:
    """WCAG contrast ratio, 1 (none) … 21 (black on white). Body text should be ≥ 4.5."""
    a, b = sorted([_luminance(fg), _luminance(bg)], reverse=True)
    return round((a + 0.05) / (b + 0.05), 2)


def template_vars(style: dict) -> dict:
    """Everything the HTML template needs from the layout part of the style."""
    w_mm, h_mm = PAGE_SIZES_MM[style["page_size"]]
    return {
        "page_w_mm": w_mm, "page_h_mm": h_mm,
        "margin_mm": style["margin_mm"],
        "columns": style["columns"], "column_gap_mm": style["column_gap_mm"],
        "font_size": style["font_size_px"], "line_height": style["line_height"],
        "text_align": style["text_align"],
        "theme": THEMES[style["color_theme"]],
        "table_style": style["table_style"],
    }
