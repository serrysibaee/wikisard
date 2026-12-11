"""P1 — text & typography variations.

Every function takes a string and returns the string that will be PRINTED.
The printed string is the ground truth, so nothing here can make the answer key wrong.
The risk is different: a change can make the text unnatural or break QA answers.
Keep each function small and test it on its own (see docs/TEAM_PLAN.md, P1).
"""

import random
import re

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
MARKS = "ً-ْٰ"            # tanween, harakat, shadda, sukun, dagger alef
MARKS_RE = re.compile(f"[{MARKS}]")
TATWEEL = "ـ"
ARABIC_LETTER = re.compile(r"[ء-ي]")
# Letters that join to the NEXT letter (a tatweel can follow them). Not: ا د ذ ر ز و ة ء أ إ آ ؤ ى
JOINS_NEXT = set("بتثجحخسشصضطظعغفقكلمنهيئ")


# ---- numerals ----------------------------------------------------------------
def apply_numerals(s: str, numerals: str) -> str:
    """western: 123 · arabic: ١٢٣.  TODO(P1): 'mixed' = choose per number."""
    return s.translate(AR_DIGITS) if numerals == "arabic" else s


# ---- punctuation -------------------------------------------------------------
LATIN_PUNCT = str.maketrans({"،": ",", "؛": ";", "؟": "?"})


def apply_punctuation(s: str, punctuation: str) -> str:
    return s.translate(LATIN_PUNCT) if punctuation == "latin" else s


# ---- diacritics (tashkeel) ---------------------------------------------------
def apply_diacritics(s: str, mode: str, rng: random.Random, keep_ratio: float = 0.3) -> str:
    """keep: text as in the source · none: remove all marks ·
    partial: keep each mark with probability keep_ratio · full: keep all.
    partial/full only make sense on text that ALREADY has marks. Wikipedia text has almost
    none, so they need a diacritized source (TODO(P1), see docs/TEAM_PLAN.md)."""
    if mode == "none":
        return MARKS_RE.sub("", s)
    if mode == "partial":
        return MARKS_RE.sub(lambda m: m.group(0) if rng.random() < keep_ratio else "", s)
    return s


def diacritic_ratio(s: str) -> float:
    """Marks per Arabic letter (≈ 0 for plain text, ≈ 0.8–1.0 for fully diacritized text)."""
    letters = len(ARABIC_LETTER.findall(s))
    return round(len(MARKS_RE.findall(s)) / letters, 3) if letters else 0.0


# ---- tatweel / kashida ---------------------------------------------------------
def add_tatweel(s: str, ratio: float, rng: random.Random) -> str:
    """Stretch about `ratio` of the words: «كتاب» → «كـتاب». Never inside لا (lam-alef ligature)."""
    if ratio <= 0:
        return s

    def stretch(word: str) -> str:
        if len(word) < 3 or rng.random() >= ratio:
            return word
        spots = [i for i in range(len(word) - 1)
                 if word[i] in JOINS_NEXT and ARABIC_LETTER.match(word[i + 1])
                 and not (word[i] == "ل" and word[i + 1] in "اأإآ")]
        if not spots:
            return word
        i = rng.choice(spots)
        return word[: i + 1] + TATWEEL * rng.choice([1, 2, 3]) + word[i + 1:]

    return " ".join(stretch(w) for w in s.split(" "))


# ---- mixed Arabic / English ------------------------------------------------------
# A tiny glossary for the example article. TODO(P1): a bigger list, or use Wikipedia
# interlanguage links / the English title of linked articles.
GLOSSARY = {"الميناء": "port", "السياحة": "tourism", "جامعة": "university",
            "مخطوطات": "manuscripts", "الصيد": "fishing", "التجارة": "trade"}


def add_english_terms(s: str, rng: random.Random, max_terms: int = 2) -> str:
    """Add the English word in brackets after a known Arabic term: «الميناء (port)»."""
    terms = [t for t in GLOSSARY if re.search(rf"(?<!\S){t}(?=[\s.،,]|$)", s)]
    for t in rng.sample(terms, min(max_terms, len(terms))):
        s = re.sub(rf"(?<!\S){t}(?=[\s.،,]|$)", f"{t} ({GLOSSARY[t]})", s, count=1)
    return s


# ---- one entry point used by the pipeline ------------------------------------------
def transform(s: str, style: dict, rng: random.Random, kind: str) -> str:
    """kind: title | heading | paragraph | caption | cell. Order matters (digits first)."""
    s = apply_numerals(s, style["numerals"])
    if kind == "paragraph":
        if style["mixed_english"]:
            s = add_english_terms(s, rng)
        s = apply_punctuation(s, style["punctuation"])
        s = apply_diacritics(s, style["diacritics"], rng)
        s = add_tatweel(s, style["tatweel_ratio"], rng)
    elif kind in ("heading", "title"):
        s = apply_diacritics(s, style["diacritics"], rng)
    return s


def locate_in_printed(span: str, printed: str):
    """Find `span` inside printed text even if tatweel / marks were added. Used for QA answers."""
    pattern = "".join(re.escape(c) + f"[{TATWEEL}{MARKS}]*" for c in span)
    m = re.search(pattern, printed)
    return m.group(0) if m else None
