"""
Vary ONE style variable, keep the rest fixed, and compare.

    .venv/bin/python run_experiment.py --vary chart_type
    .venv/bin/python run_experiment.py --vary degrade --n 3 --set font=ScheherazadeNew
    .venv/bin/python run_experiment.py --vary columns --values 1,3 --others random --n 5
    .venv/bin/python run_experiment.py --random 30          # 30 fully random pages: pass rate

Writes experiments/<name>/
    <value>/s<seed>/       one folder per page (page.png, page.json, overlay.png, ...)
    summary.csv            one row per page: style value, checks, counts
    grid.jpg               thumbnails: one row per value (wraps after 10), one per seed
"""

import argparse
import csv
import random
import time
from pathlib import Path

from PIL import Image, ImageDraw

from make_example_page import REQUIRED, ROOT, Renderer, generate
from variations.style import load_space, parse_overrides, sample_style

THUMB_W = 240
PER_ROW = 10


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vary", help="style variable to change (see configs/style_space.yaml)")
    ap.add_argument("--values", help="comma-separated values (default: all values in the style space)")
    ap.add_argument("--random", type=int, metavar="N", help="instead: N pages with fully random styles")
    ap.add_argument("--n", type=int, default=2, help="pages (seeds) per value")
    ap.add_argument("--others", choices=["default", "random"], default="default",
                    help="other variables: defaults (clean comparison) or random (more diversity)")
    ap.add_argument("--set", action="append", metavar="KEY=VALUE", help="fix other variables")
    ap.add_argument("--name", help="experiment folder name (default: the variable name)")
    args = ap.parse_args()

    space = load_space()
    fixed = parse_overrides(args.set)
    if args.random:
        name, var, values, n = args.name or f"random_{args.random}", None, ["random"], args.random
    else:
        if args.vary not in space:
            ap.error(f"unknown variable {args.vary!r}")
        var, n, name = args.vary, args.n, args.name or args.vary
        values = ([parse_overrides([f"v={v}"])["v"] for v in args.values.split(",")]  # "1,3" → [1, 3]
                  if args.values else space[var]["values"])
    out_root = ROOT / "experiments" / name
    out_root.mkdir(parents=True, exist_ok=True)

    rows, thumbs = [], {}
    t0 = time.time()
    with Renderer() as r:
        for value in values:
            for seed in range(n):
                rng = random.Random(seed)
                overrides = dict(fixed) if var is None else {**fixed, var: value}
                style = sample_style(space, rng, args.random is not None or args.others == "random", overrides)
                out = out_root / str(value) / f"s{seed}"
                gt = generate(style, out, seed, r)
                v = gt["validation"]
                row = {"value": value, "seed": seed, "passed": v["passed"],
                       **{k: v[k] for k in REQUIRED}, "pdf_text_ok": v["pdf_text_ok"],
                       "missing_glyphs": "".join(v["missing_glyphs"]),
                       "words": gt["measured"]["words"], "trimmed": gt["measured"]["trimmed_paragraphs"], "dropped_chart": gt["measured"]["dropped_chart"],
                       "image_w": gt["image_size"][0], "image_h": gt["image_size"][1],
                       **{f"style.{k}": style[k] for k in style if space[k]["status"] == "done"}}
                rows.append(row)
                img = out / ("page_degraded.png" if "degraded" in gt else "page.png")
                thumbs.setdefault(str(value), []).append((img, v["passed"]))
                print(f"{value!s:>12} s{seed}: {'PASSED' if v['passed'] else 'REJECTED'}"
                      + ("" if v["passed"] else "  (" + ", ".join(k for k in REQUIRED if not v[k]) + ")"))

    with open(out_root / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    make_grid(thumbs, out_root / "grid.jpg")

    print(f"\n{len(rows)} pages in {time.time() - t0:.0f}s → {out_root.relative_to(ROOT)}/summary.csv, grid.jpg")
    for value in values:
        vr = [x for x in rows if x["value"] == value]
        print(f"  {value!s:>12}: pass {sum(x['passed'] for x in vr)}/{len(vr)}")


def make_grid(thumbs, path: Path):
    """Thumbnails, one block of rows per value (at most PER_ROW per row). Red frame = rejected page."""
    lines = []  # (label, [(image, ok), ...])
    for value, items in thumbs.items():
        for i in range(0, len(items), PER_ROW):
            lines.append((value if i == 0 else "", [(Image.open(p).convert("RGB"), ok) for p, ok in items[i:i + PER_ROW]]))
    th = max(int(im.height * THUMB_W / im.width) for _, row in lines for im, _ in row)
    cols = max(len(row) for _, row in lines)
    label_w, pad = 140, 8
    grid = Image.new("RGB", (label_w + cols * (THUMB_W + pad), len(lines) * (th + pad)), "white")
    d = ImageDraw.Draw(grid)
    for r, (label, row) in enumerate(lines):
        y = r * (th + pad)
        d.text((8, y + th // 2), label, fill="black", font_size=20)
        for c, (im, ok) in enumerate(row):
            x = label_w + c * (THUMB_W + pad)
            grid.paste(im.resize((THUMB_W, int(im.height * THUMB_W / im.width))), (x, y))
            d.rectangle([x, y, x + THUMB_W - 1, y + th - 1], outline="green" if ok else "red", width=4)
    grid.save(path, quality=85)


if __name__ == "__main__":
    main()
