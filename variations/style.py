"""Load the style space (configs/style_space.yaml) and pick one style for a page."""

import random
from pathlib import Path

import yaml

SPACE_FILE = Path(__file__).resolve().parent.parent / "configs" / "style_space.yaml"


def load_space(path: Path = SPACE_FILE) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def parse_overrides(items) -> dict:
    """["chart_type=pie", "columns=3"] → {"chart_type": "pie", "columns": 3} (YAML types)."""
    out = {}
    for item in items or []:
        key, _, value = item.partition("=")
        out[key.strip()] = yaml.safe_load(value)
    return out


# Rules that stop impossible / unrealistic combinations. Each rule: (description, test, fix).
# The fix runs when the test is True. Overrides (--set) are applied after, so you can still
# force a "bad" combination on purpose to see what the validator says.
CONSTRAINTS = [
    ("A5 is too narrow for 3 columns", lambda s: s["page_size"] == "A5" and s["columns"] == 3,
     lambda s: s.update(columns=2)),
    # TODO(P2): add more, e.g. 3 columns need font_size_px <= 17
]


def sample_style(space: dict, rng: random.Random, random_style: bool = False, overrides: dict = None) -> dict:
    """Defaults for everything; with random_style, sample every variable whose status is 'done'.
    Overrides always win (that is how experiments fix one factor)."""
    style = {}
    for key, spec in space.items():
        if random_style and spec["status"] == "done":
            style[key] = rng.choice(spec["values"])
        else:
            style[key] = spec["default"]
    for _, test, fix in CONSTRAINTS:
        if test(style):
            fix(style)
    for key, value in (overrides or {}).items():
        if key not in space:
            raise KeyError(f"unknown style variable {key!r} (see configs/style_space.yaml)")
        if space[key]["status"] != "done":
            print(f"warning: {key!r} has status 'todo': the value is recorded but has no effect yet")
        style[key] = value
    return style
