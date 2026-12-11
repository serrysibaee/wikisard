"""P1 — load Arabic Wikipedia articles in the same format as ARTICLE in make_example_page.py."""
import re
from datasets import load_dataset

LATIN = re.compile(r"[A-Za-z]")
ARABIC = re.compile(r"[ء-ي]")


def is_heading(line: str) -> bool:
    # In this dataset a section title is a short line that ENDS WITH A SPACE: "التاريخ "
    s = line.strip()
    return line.endswith(" ") and 0 < len(s) < 50 and not s.endswith((".", "؟", "!", ":", "،"))


def good_paragraph(p: str) -> bool:
    letters = len(ARABIC.findall(p)) + len(LATIN.findall(p))
    return len(p) > 80 and letters and len(LATIN.findall(p)) / letters < 0.2   # mostly Arabic


def to_article(art: dict):
    sections, cur = [], {"heading": "مقدمة", "paragraphs": []}
    for line in art["text"].split("\n"):
        if is_heading(line):
            if cur["paragraphs"]:
                sections.append(cur)
            cur = {"heading": line.strip(), "paragraphs": []}
        elif not line.startswith(" ") and good_paragraph(line.strip()):  # " 1942 - ..." = list item: skip
            cur["paragraphs"].append(line.strip())
    if cur["paragraphs"]:
        sections.append(cur)
    n_paras = sum(len(s["paragraphs"]) for s in sections)
    if n_paras < 3:
        return None   # too short for a page
    return {"id": f"arwiki_{art['id']}", "title": art["title"], "url": art["url"],
            "note": "Arabic Wikipedia, CC BY-SA 4.0", "sections": sections}


def iter_articles(n: int, skip: int = 0):
    wiki = load_dataset("wikimedia/wikipedia", "20231101.ar", split="train", streaming=True)
    for art in wiki.skip(skip):
        a = to_article(art)
        if a:
            yield a
            n -= 1
            if n == 0:
                return


if __name__ == "__main__":
    for a in iter_articles(3, skip=500):
        print(a["title"], a["url"])
        for s in a["sections"][:4]:
            print("   ##", s["heading"], "|", len(s["paragraphs"]), "paragraphs |", s["paragraphs"][0][:60])
