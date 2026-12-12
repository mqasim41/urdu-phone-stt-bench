"""Urdu text normalisation and scoring helpers."""
from __future__ import annotations

import re
import unicodedata

NEGATIONS = {"نہیں", "نہ", "مت"}

# Arabic-script variants that mean the same letter in Urdu.
_CHAR_MAP = str.maketrans({
    "ي": "ی", "ى": "ی", "ئ": "ئ", "ك": "ک", "ۃ": "ہ", "ة": "ہ",
    "ه": "ہ",  # Arabic heh -> Urdu heh goal (do-chashmi ھ is kept as is)
    "أ": "ا", "إ": "ا", "ٱ": "ا",
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
    "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
    "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
})
_DIACRITICS = re.compile("[ً-ٰٟۖ-ۭ]")
_PUNCT = re.compile(r"[۔،؟؛!?.,;:\"'()\[\]{}«»\-–—…]+")


def raw_words(text: str) -> list[str]:
    """Light tokenisation only: split on whitespace, drop punctuation."""
    return _PUNCT.sub(" ", text).split()


def normalise(text: str) -> str:
    t = unicodedata.normalize("NFC", text).translate(_CHAR_MAP)
    t = _DIACRITICS.sub("", t)
    t = t.replace("‌", "").replace("‍", "")  # zero-width joiners
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)  # 2,500 -> 2500
    t = _PUNCT.sub(" ", t).lower()
    return " ".join(t.split())


def wer(ref: list[str], hyp: list[str]) -> tuple[int, int]:
    """Return (edit distance, reference length) at word level."""
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return prev[-1], len(ref)


def _count(phrase: str, text: str) -> int:
    """Whole-word occurrences of a normalised phrase in normalised text."""
    if not phrase:
        return 0
    return len(re.findall(rf"(?<!\S){re.escape(phrase)}(?!\S)", text))


def critical_hits(critical: str, hypothesis: str) -> list[dict]:
    """critical: 'a/alt|b|b' (| separates items, / separates accepted spellings).
    An item repeated n times needs n occurrences in the transcript."""
    hyp = normalise(hypothesis)
    items = [i for i in critical.split("|") if i]
    needed: dict[str, int] = {}
    for it in items:
        needed[it] = needed.get(it, 0) + 1
    out = []
    for it, n in needed.items():
        alts = [normalise(a) for a in it.split("/")]
        found = sum(_count(a, hyp) for a in alts)
        primary = it.split("/")[0]
        for k in range(n):
            out.append({"word": primary, "hit": k < found, "negation": primary in NEGATIONS})
    return out
