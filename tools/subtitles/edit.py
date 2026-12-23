"""Correcting subtitles: new words, other times, lines taken out or divided. No Qt. Each gives new ``Words``; the old ones stay as
they were, so "Undo" is going back to them."""
from __future__ import annotations

import re
from dataclasses import replace

from .cues import Cue, Words

SHORTEST = 0.1                  # seconds a line keeps, whatever is done to it


def plain(text: str) -> str:
    return re.sub(r'</?[ibu]>', '', text)


def _with(words: Words, cues) -> Words:
    """Only the lines and their times go on: what an ASS file says about colours and places belongs to its old lines."""
    kept = tuple(sorted(cues, key=lambda cue: cue.start))
    return replace(words, kind='srt' if words.kind == 'ass' else words.kind, cues=kept, source='')


def say(words: Words, row: int, text: str) -> Words:
    """Other words in one line. Empty: the same as taking it out."""
    text = '\n'.join(filter(None, (' '.join(part.split()) for part in text.split('\n'))))
    old = words.cues[row]
    if not text:
        return drop(words, [row])
    if text == plain(old.text):
        return words
    whole = re.fullmatch(r'<([ibu])>(.*)</\1>', old.text, re.DOTALL)      # a line all in italics stays so
    if whole and not re.search(r'</?[ibu]>', whole[2]):
        text = f'<{whole[1]}>{text}</{whole[1]}>'
    return _with(words, (*words.cues[:row], replace(old, text=text), *words.cues[row + 1:]))


def drop(words: Words, rows) -> Words:
    gone = set(rows)
    return _with(words, (cue for number, cue in enumerate(words.cues) if number not in gone)) if gone else words


def shift(words: Words, seconds: float, rows=None) -> tuple[Words, list[int]]:
    """Earlier (below 0) or later: these lines, or all. Never before the video begins: then all of them stop short together, so that
    the time between them stays. Also says where the lines stand now: they may have passed others."""
    chosen = sorted(set(range(len(words.cues)) if rows is None else rows))
    by = max(seconds, -min(words.cues[row].start for row in chosen)) if chosen else 0.0
    if abs(by) < 0.0005:
        return words, chosen
    moving = set(chosen)
    cues = [Cue(round(cue.start + by, 3), round(cue.end + by, 3), cue.text) if number in moving else cue for number, cue in enumerate(words.cues)]
    order = sorted(range(len(cues)), key=lambda number: cues[number].start)
    return _with(words, cues), [place for place, number in enumerate(order) if number in moving]


def halves(text: str) -> tuple[str, str] | None:
    """Where a line falls apart best: at its line break, after a sentence or a comma, else at the space nearest the middle."""
    text = text.strip()
    if text.count('\n') == 1:
        first, second = text.split('\n')
        return first.strip(), second.strip()
    places = [match.start() for match in re.finditer(r'\s', text)]
    if not places:
        return None

    def cost(at):
        before = text[:at].rstrip('"\'”’»)')
        return abs(at - len(text) / 2) / len(text) - (0.35 if before.endswith(tuple('.?!…')) else 0.25 if before.endswith(tuple(',;:')) else 0)
    at = min(places, key=cost)
    return text[:at].strip(), text[at:].strip()


def can_split(words: Words, row: int) -> bool:
    cue = words.cues[row]
    return cue.end - cue.start >= 2 * SHORTEST and halves(plain(cue.text)) is not None


def split(words: Words, row: int) -> Words:
    """One line becomes two. Each gets the share of the time its letters have."""
    cue = words.cues[row]
    if not can_split(words, row):
        return words
    first, second = halves(cue.text if '<' not in cue.text else plain(cue.text))
    share = min(max(len(first) / (len(first) + len(second)), 0.05), 0.95)
    at = min(max(cue.start + (cue.end - cue.start) * share, cue.start + SHORTEST), cue.end - SHORTEST)
    at = round(at, 3)
    return _with(words, (*words.cues[:row], Cue(cue.start, at, first), Cue(at, cue.end, second), *words.cues[row + 1:]))
