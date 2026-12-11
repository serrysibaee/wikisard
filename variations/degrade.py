"""P4 — make the clean page look scanned.

Rule: if an operation MOVES pixels (rotation, perspective, crop), every box must be moved
with the same transform. Operations that only change colours (blur, noise, JPEG) keep boxes.
Always check with overlay_degraded.png.
"""

import io
import math
import random

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

PRESETS = {  # (min, max) ranges, sampled per page
    "none": {},
    "light": {"rotate": (-0.5, 0.5), "blur": (0.3, 0.6), "noise": (2, 5), "jpeg": (80, 92)},
    "medium": {"rotate": (-1.5, 1.5), "blur": (0.6, 1.1), "noise": (5, 10), "jpeg": (55, 75),
               "contrast": (0.8, 0.95)},
    "heavy": {"rotate": (-3.0, 3.0), "blur": (1.0, 1.8), "noise": (10, 18), "jpeg": (30, 50),
              "contrast": (0.65, 0.85)},
}


def degrade(img: Image.Image, level: str, rng: random.Random, fill: str = "#ffffff"):
    """Returns (new image, list of applied ops, function that moves a bbox)."""
    p = PRESETS[level]
    ops = []
    move_box = lambda b: b  # noqa: E731   (identity until a geometric op is applied)

    if "rotate" in p:  # geometric → boxes must follow
        angle = round(rng.uniform(*p["rotate"]), 2)
        img = img.rotate(angle, resample=Image.BICUBIC, expand=False, fillcolor=fill)
        move_box = rotate_box_fn(angle, img.width, img.height)
        ops.append({"op": "rotate", "deg_ccw": angle})
    if "contrast" in p:
        f = round(rng.uniform(*p["contrast"]), 2)
        img = ImageEnhance.Contrast(img).enhance(f)
        ops.append({"op": "contrast", "factor": f})
    if "blur" in p:
        r = round(rng.uniform(*p["blur"]), 2)
        img = img.filter(ImageFilter.GaussianBlur(r))
        ops.append({"op": "blur", "radius": r})
    if "noise" in p:
        sigma = round(rng.uniform(*p["noise"]), 1)
        arr = np.asarray(img).astype(np.float32)
        arr += np.random.default_rng(rng.randint(0, 2**31)).normal(0, sigma, arr.shape)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        ops.append({"op": "gaussian_noise", "sigma": sigma})
    if "jpeg" in p:
        q = rng.randint(*p["jpeg"])
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=q)
        img = Image.open(io.BytesIO(buf.getvalue())).convert("RGB")
        ops.append({"op": "jpeg", "quality": q})
    return img, ops, move_box


def rotate_box_fn(angle_deg: float, w: int, h: int):
    """PIL rotates counter-clockwise around the centre. Move the 4 corners the same way and
    take the box around them (the box gets a little bigger, as in real rotated scans)."""
    t = math.radians(angle_deg)
    cx, cy, c, s = w / 2, h / 2, math.cos(t), math.sin(t)

    def move_point(x, y):
        dx, dy = x - cx, y - cy
        return cx + dx * c + dy * s, cy - dx * s + dy * c

    def move_box(b):
        pts = [move_point(x, y) for x in (b[0], b[2]) for y in (b[1], b[3])]
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        x0, x1 = (min(max(0, round(v)), w) for v in (min(xs), max(xs)))
        y0, y1 = (min(max(0, round(v)), h) for v in (min(ys), max(ys)))
        return [x0, y0, x1, y1] if x1 > x0 and y1 > y0 else None  # None = rotated out of the image

    return move_box
