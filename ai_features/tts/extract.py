"""
extract.py
Turns a book PDF into ordered segments (heading / paragraph / list_item)
for text-to-speech, without page numbers. Images are ignored.
Displayed equations become a short "Equation 5, see the book." segment.
Symbols inside sentences are written as words, and subscripts are separated.

Usage:
    python -m ai_features.tts.extract book.pdf segments.json
"""
import json
import re
import sys
from collections import Counter

import pdfplumber

MARGIN = 0.10                   # top/bottom 10% of a page: headers and footers
HEADING_RATIO = 1.15            # font this much bigger than body text = heading
REMOVE_REPEATED_HEADERS = True  # drop titles repeated in the margins

# arabic digits, or a well-formed roman numeral (i, iv, XII ...)
ROMAN = r"(?=[ivxlcdm])m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})"
PAGE_NO = re.compile(rf"\W*(?:\d+|{ROMAN})\W*", re.IGNORECASE)
# table of contents: ". . . . 3" at the end of a line
LEADERS = re.compile(rf"(?:\.\s*){{4,}}(?:\d+|{ROMAN})?\s*$", re.IGNORECASE)
BULLET = re.compile(r"^[\u2022\u25e6\u25aa\u25cf]\s*")

# display equations
EQ_NUMBER = re.compile(r"\((\d{1,3}(?:\.\d{1,3})?)\)\s*$")  # (5) or (4.2) at the end
WORD = re.compile(r"[A-Za-z]{4,}")                       # a real word
PHRASE = re.compile(r"[A-Za-z]{2,} [A-Za-z]{2,}")         # two words in a row: prose
MATH = re.compile(r"[=+\u2212\u2245\u2248\u2264\u2265\u2211\u222b\u0394\u03b8\[\]{}|]")
RELATION = re.compile(r"[=\u2245\u2248\u2264\u2265]")

# symbols written as words; \u00b5m must come before \u00b5
SPOKEN = {
    "\u00b5m": "micrometers", "\u03bcm": "micrometers", "\u00b5": "mu", "\u03bc": "mu",
    "\u0394": "delta", "\u2206": "delta", "\u03b4": "delta", "\u03b8": "theta", "\u03b1": "alpha",
    "\u03b2": "beta", "\u03b3": "gamma", "\u03b5": "epsilon", "\u03b7": "eta", "\u03bb": "lambda",
    "\u03c0": "pi", "\u03c1": "rho", "\u03c3": "sigma", "\u03a3": "sigma", "\u03c4": "tau",
    "\u03c6": "phi", "\u03c9": "omega", "\u00b1": "plus or minus", "\u00d7": "times",
    "\u00f7": "divided by", "\u2264": "less than or equal to",
    "\u2265": "greater than or equal to", "\u2248": "approximately equals",
    "\u2245": "approximately equals", "\u2260": "not equal to", "\u2192": "to",
    "\u00b0": "degrees", "=": "equals",
}


# short subscripted symbols that are also ordinary words are never split
COMMON_WORDS = {"am", "an", "as", "at", "be", "by", "do", "he", "if", "in", "is", "it",
                "me", "my", "no", "of", "on", "or", "so", "to", "up", "us", "we"}
CITATION = re.compile(r"\[(\d{1,3}(?:\s*[,\u2013-]\s*\d{1,3})*)\]")  # [9] [1, 2] [3-5]


LEAD_IN = {"in", "by", "see", "from", "of", "and", "to", "with", "the", "as"}
SECTION_NUMBER = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(?=[A-Z])")  # "3.1 Principle"


def speak_citation(match) -> str:
    numbers = re.sub(r"\s*[\u2013-]\s*", " to ", match.group(1))
    label = "references" if re.search(r",|to", numbers) else "reference"
    # a comma gives a short pause, except in phrases like "in [11]"
    words = match.string[:match.start()].split()
    pause = (words and words[-1][-1] not in ",.;:?!(["
             and words[-1].lower() not in LEAD_IN)
    return f"{', ' if pause else ''}{label} {numbers}"


def split_variables(text: str, variables: dict) -> str:
    """Splits 'yj' where the PDF printed it like a normal word."""
    def replace(match):
        word = match.group(0)
        if word.lower() in COMMON_WORDS:
            return word
        return variables.get(word, word)
    return re.sub(r"\b[A-Za-z0-9]{2,4}\b", replace, text) if variables else text


# written in full, so their period is not read as the end of a sentence
ABBREVIATED = {"Figs": "Figures", "Fig": "Figure", "Eqs": "Equations", "Eq": "Equation"}
ABBREVIATION = re.compile(r"\b(Figs|Fig|Eqs|Eq)\.\s*")


def speak_symbols(text: str) -> str:
    text = ABBREVIATION.sub(lambda m: ABBREVIATED[m.group(1)] + " ", text)
    text = CITATION.sub(speak_citation, text)
    for joined, letters in (("\ufb00", "ff"), ("\ufb01", "fi"), ("\ufb02", "fl"),
                            ("\ufb03", "ffi"), ("\ufb04", "ffl")):
        text = text.replace(joined, letters)
    for symbol, word in SPOKEN.items():
        text = text.replace(symbol, f" {word} ")
    text = " ".join(text.split())
    return re.sub(r" ([,.;:?!)\]])", r"\1", text)  # no space before punctuation


def spell(letters: str) -> str:
    """YY -> "Y Y", so it is not read as a word; longer words like cam stay."""
    if len(letters) <= 2 or all(c.isupper() or c.isdigit() for c in letters):
        return " ".join(letters)
    return letters


def split_subscripts(line: dict, size: float, variables: dict) -> str:
    """'xcam' with a small, lowered 'cam' becomes 'x cam'.
    Also records each variable ('yj' -> 'y j') in `variables`."""
    chars = sorted((c for c in line["chars"] if c["text"].strip()), key=lambda c: c["x0"])
    # matrix[5] is the glyph's true baseline (PDF y grows upwards)
    normal = [c["matrix"][5] for c in chars if c["size"] >= size * 0.85]
    baseline = Counter(round(y, 1) for y in normal).most_common(1)[0][0]
    text, run, prev, prev_sub, found = "", "", None, False, False

    def close_run(text: str, run: str) -> str:
        base = re.search(r"(?:^|[^A-Za-z])([A-Za-z]) $", text)  # a one-letter symbol
        if base and run.isalnum():
            variables[base.group(1) + run] = f"{base.group(1)} {spell(run)}"
        return text + spell(run)

    for c in chars:
        is_sub = c["size"] < size * 0.85 and baseline - c["matrix"][5] > 0.3
        gap = prev is not None and c["x0"] - prev["x1"] > size * 0.1
        if run and (not is_sub or gap):  # the subscript ended
            text, run = close_run(text, run), ""
        if prev and (gap or (is_sub and not prev_sub and prev["text"].isalpha())
                     or (prev_sub and not is_sub and c["text"].isalnum())):
            text += " "
        if is_sub:
            run, found = run + c["text"], True
        else:
            text += c["text"]
        prev, prev_sub = c, is_sub
    if run:
        text = close_run(text, run)
    # lines without subscripts keep pdfplumber's own spacing
    return text if found else line["text"]


def fix_unmapped(page):
    """Glyphs the font does not name show up as "(cid:n)"."""
    for c in page.chars:
        # this book's MTMI math font: cid 2 is the capital delta
        if c["text"] == "(cid:2)" and c["fontname"].endswith("MTMI"):
            c["text"] = "\u0394"
    # the rest (big equation brackets etc.) are removed
    return page.filter(lambda o: not o.get("text", "").startswith("(cid:"))


def attach_subscripts(text_lines: list[dict]) -> list[dict]:
    """pdfplumber may put subscripts on their own line: put them back."""
    merged = []
    for line in text_lines:
        prev = merged[-1] if merged else None
        if (prev and line["top"] < prev["bottom"]  # they overlap vertically
                and max(c["size"] for c in line["chars"])
                < max(c["size"] for c in prev["chars"]) * 0.85):
            prev["chars"] = prev["chars"] + line["chars"]
        else:
            merged.append(line)
    return merged


def read_lines(pdf, variables: dict) -> list[dict]:
    lines = []
    for page_no, page in enumerate(pdf.pages, start=1):
        block, prev_bottom = 0, None
        text_lines = fix_unmapped(page).extract_text_lines(
            x_tolerance_ratio=0.1,    # finds the narrow spaces of justified text
            expand_ligatures=False)   # otherwise rebuilt lines repeat them
        for line in attach_subscripts(text_lines):
            chars = [c for c in line["chars"] if c["text"].strip()]
            if not chars:
                continue
            size = round(max(c["size"] for c in chars), 1)
            # a vertical gap starts a new block
            if prev_bottom is not None and line["top"] - prev_bottom > size * 0.8:
                block += 1
            prev_bottom = line["bottom"]
            lines.append({
                "text": " ".join(split_subscripts(line, size, variables).split()),
                "size": size,
                "bold": all("bold" in c["fontname"].lower() for c in chars),
                "page": page_no, "block": (page_no, block), "x1": line["x1"],
                "top": line["top"], "bottom": line["bottom"],
                "margin": (line["bottom"] < page.height * MARGIN
                           or line["top"] > page.height * (1 - MARGIN)),
            })
    return lines


def header_key(text: str) -> str:
    # "12 Preface" and "Preface 13" count as the same running header
    words = [w for w in text.split() if not PAGE_NO.fullmatch(w)]
    return " ".join(words).lower()


def drop_page_furniture(lines: list[dict]) -> list[dict]:
    repeats = Counter(header_key(l["text"]) for l in lines if l["margin"])
    kept = []
    for line in lines:
        if line["margin"]:
            if PAGE_NO.fullmatch(line["text"]):
                continue
            if REMOVE_REPEATED_HEADERS and repeats[header_key(line["text"])] >= 3:
                continue
        text = LEADERS.sub("", line["text"]).strip()
        if text:
            kept.append({**line, "text": text})
    return kept


def looks_like_math(text: str) -> bool:
    body = EQ_NUMBER.sub("", text).strip()
    # "p = xcam + pcmd (9)": symbols names look like words, but are not prose
    if EQ_NUMBER.search(text) and RELATION.search(body) and not PHRASE.search(body):
        return True
    if WORD.search(body) or (body.endswith((".", ":")) and not RELATION.search(body)):
        return False
    return len(body) <= 12 or bool(MATH.search(body))


def replace_equations(lines: list[dict]) -> list[dict]:
    result, group = [], []

    def flush():
        numbers = [m.group(1) for l in group if (m := EQ_NUMBER.search(l["text"]))]
        if numbers or any(RELATION.search(l["text"]) for l in group):
            for label in ([f"Equation {n}" for n in numbers] or ["Equation"]):
                result.append({**group[0], "text": f"{label}, see the book.",
                               "kind": "equation"})
        else:
            result.extend(group)  # short lines that were not an equation
        group.clear()

    # lines that carry an equation number
    anchors = [l for l in lines if EQ_NUMBER.search(l["text"])
               and not PHRASE.search(l["text"])]

    def beside_equation(line):
        # same height as a numbered equation, e.g. its "P =" left side
        return (not PHRASE.search(line["text"])
                and not line["text"].endswith((".", ":"))
                and any(a["page"] == line["page"]
                        and line["bottom"] > a["top"] - 2.5 * a["size"]
                        and line["top"] < a["bottom"] + 2.5 * a["size"]
                        for a in anchors))

    for line in lines:
        if group and line["page"] != group[0]["page"]:
            flush()
        if looks_like_math(line["text"]) or beside_equation(line):
            group.append(line)
        else:
            if group:
                flush()
            result.append(line)
    if group:
        flush()
    return result


def line_type(line: dict, body_size: float) -> str:
    if "kind" in line:
        return line["kind"]
    if BULLET.match(line["text"]):
        return "list_item"
    short_bold = (line["bold"] and len(line["text"].split()) <= 12
                  and not line["text"].endswith("."))
    if line["size"] >= body_size * HEADING_RATIO or short_bold:
        return "heading"
    return "paragraph"


def join(first: str, second: str) -> str:
    # repair words hyphenated across two lines: "defor-" + "mation"
    if first.endswith("-") and second[:1].islower():
        return first[:-1] + second
    return f"{first} {second}"


def build_segments(lines: list[dict], variables: dict) -> list[dict]:
    if not lines:
        return []
    # body size = the font size used by most characters
    sizes = Counter()
    for l in lines:
        sizes[l["size"]] += len(l["text"])
    body_size = sizes.most_common(1)[0][0]
    right_edge = Counter()  # furthest right text position on each page
    for l in lines:
        right_edge[l["page"]] = max(right_edge[l["page"]], l["x1"])

    segments, prev = [], None
    for line in lines:
        kind = line_type(line, body_size)
        text = BULLET.sub("", line["text"])
        if not text:
            continue
        last = segments[-1] if segments else None
        # a line that stops well before the right edge ends its segment
        prev_short = prev and prev["x1"] < right_edge[prev["page"]] * 0.8
        same_block = prev and prev["block"] == line["block"]
        # a sentence that continues on the next page
        crosses_page = (prev and prev["page"] != line["page"]
                        and not prev["text"].endswith((".", "?", "!", ":"))
                        and text[:1].islower())
        continues = last and (
            (kind == "paragraph" and last["type"] in ("paragraph", "list_item")
             and (crosses_page or (same_block and not (prev_short and text[:1].isupper()))))
            # heading lines are joined only if they look the same
            or (kind == "heading" and last["type"] == "heading" and same_block
                and abs(prev["size"] - line["size"]) < 0.5
                and prev["bold"] == line["bold"]))
        if continues:
            last["text"] = join(last["text"], text)
        else:
            segments.append({"n": len(segments) + 1, "page": line["page"],
                             "type": kind, "text": text})
        prev = line
    for segment in segments:  # done last: equation detection needs the symbols
        text = split_variables(segment["text"], variables)
        if segment["type"] == "heading":  # pause after the section number
            text = SECTION_NUMBER.sub(r"\1. ", text)
        text = speak_symbols(text)
        segment["text"] = re.sub(r" +,", ",", text)  # "zero , reference"
    return segments


def extract(pdf_path: str) -> list[dict]:
    with pdfplumber.open(pdf_path) as pdf:
        variables: dict[str, str] = {}  # symbols seen with a subscript
        lines = drop_page_furniture(read_lines(pdf, variables))
        return build_segments(replace_equations(lines), variables)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("Usage: python -m ai_features.tts.extract book.pdf segments.json")
    segments = extract(sys.argv[1])
    if not segments:
        sys.exit("No text found. A scanned PDF needs OCR first.")
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(segments, f, ensure_ascii=False, indent=2)
    print(f"{len(segments)} segments written to {sys.argv[2]}")


if __name__ == "__main__":
    main()