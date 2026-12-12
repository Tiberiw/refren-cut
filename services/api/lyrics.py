"""Lyrics text helpers. Lyrics are used exactly as given: we only fix the Romanian cedilla letters,
drop lines that are section labels ([Refren], Verse 2:, Chorus x2) and trailing repeat markers (x2).
Repeats are never expanded; the user writes the lyrics as sung."""

import re

_CEDILLA_TO_COMMA = str.maketrans({"ş": "ș", "ţ": "ț", "Ş": "Ș", "Ţ": "Ț"})

_LABEL_WORDS = (
    r"refren|refrenul|strofa|strofă|vers|verse|chorus|pre-?chorus|pre-?refren|post-?chorus|"
    r"bridge|punte|hook|intro|outro|interlude|drop|breakdown"
)
# One or more label words (each with an optional number), e.g. "Intro hook:", "Pre-Chorus 2", "Outro / Refren",
# optionally bracketed, with an optional repeat marker and colon.
_LABEL_TOKEN = rf"(?:{_LABEL_WORDS})\s*\d*"
_LABEL_LINE = re.compile(
    rf"^[\[(]?\s*{_LABEL_TOKEN}(?:\s*[/+&,]?\s*{_LABEL_TOKEN})*\s*[:.]?\s*"
    rf"(?:[(\[]?\s*[x×]\s*\d+\s*[)\]]?)?\s*[\])]?\s*:?$",
    re.IGNORECASE,
)
_BRACKETED = re.compile(r"^\[.*\]$")
_TRAILING_REPEAT = re.compile(r"\s+[(\[]?\s*[x×]\s*\d+\s*[)\]]?\s*$", re.IGNORECASE)


def normalise(text: str) -> str:
    """ş ţ Ş Ţ (cedilla) → ș ț Ș Ț (comma below); Windows line endings → \\n."""
    return text.replace("\r\n", "\n").translate(_CEDILLA_TO_COMMA)


def lines(text: str) -> list[str]:
    """The sung lines, in order: blank lines and label-only lines removed, repeat markers stripped."""
    out = []
    for raw in normalise(text).split("\n"):
        line = raw.strip()
        if not line or _BRACKETED.match(line) or _LABEL_LINE.match(line):
            continue
        line = _TRAILING_REPEAT.sub("", line).strip()
        if line:
            out.append(line)
    return out


def _count_non_overlapping(ls: list[str], block: tuple[str, ...]) -> int:
    n, i, count = len(block), 0, 0
    while i + n <= len(ls):
        if tuple(ls[i:i + n]) == block:
            count += 1
            i += n
        else:
            i += 1
    return count


def repeated_block(ls: list[str]) -> tuple[int, int] | None:
    """(first, last) line index of the most repeated block of >= 2 consecutive lines, at its first
    occurrence. Ties go to the longer block, then the earlier one. None if nothing repeats."""
    key = [line.casefold() for line in ls]
    best: tuple[int, int, int] | None = None   # (count, length, -start)
    for length in range(2, len(key) // 2 + 1):
        seen: set[tuple[str, ...]] = set()
        for i in range(len(key) - length + 1):
            block = tuple(key[i:i + length])
            if block in seen:
                continue
            seen.add(block)
            count = _count_non_overlapping(key, block)
            if count >= 2:
                cand = (count, length, -i)
                if best is None or cand > best:
                    best = cand
    if best is None:
        return None
    _, length, neg_start = best
    return -neg_start, -neg_start + length - 1
