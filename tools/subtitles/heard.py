"""From what the speech program heard to lines of subtitles: which word was said when, and where a line ends. No Qt, no programs.

The silence detector knows to a few hundredths of a second when somebody speaks, but no words. Whisper knows the words, but its
times drift, most of all around pauses. So the stretches of speech are put close together into pieces of at most half a minute
(``pack``), Whisper listens to those, and every word goes back to the stretch it was said in (``place``). A line then begins and
ends with its stretch. Where somebody speaks but hardly a word was heard, Whisper stopped too early (``gap``): it hears that piece
again, in two parts.
"""
from __future__ import annotations

import json
import re
import textwrap
from dataclasses import dataclass, replace

from core.subtitles.cues import Cue

PIECE = 28.0                    # seconds: Whisper listens to half a minute at a time
BETWEEN = 0.4                   # seconds of silence between two stretches of a piece
LETTERS, ROWS = 42, 2           # of a line, and the lines that are up together
LONGEST, SHORTEST = 6.0, 1.0    # seconds a line is up
PAUSE = 0.7                     # a pause that ends a line
LINGER, APART = 0.4, 0.08       # a line stays up a little after the last word, but not into the next line

SPOKEN, SLOWEST = 0.6, 3.0      # this many seconds of speech have at least so many letters a second (people say about 14)

_SENTENCE = re.compile(r'[.?!…。？！]["\'”’»)\]]*$')
_CLAUSE = re.compile(r'[,;:，、；：–—]["\'”’»)\]]*$')


@dataclass(frozen=True)
class Stretch:
    """Speech without a pause, in the seconds of the video. ``at``: where it stands in its piece."""
    start: float
    end: float
    at: float = 0.0


@dataclass(frozen=True)
class Word:
    """``text`` with the space before it, if there is one."""
    start: float
    end: float
    text: str


def pack(stretches, longest: float = PIECE, between: float = BETWEEN) -> list[tuple[Stretch, ...]]:
    """The stretches, close together, in pieces of at most ``longest`` seconds."""
    pieces, piece, filled = [], [], 0.0
    for stretch in stretches:
        length = stretch.end - stretch.start
        if piece and filled + between + length > longest:
            pieces.append(tuple(piece))
            piece, filled = [], 0.0
        at = filled + between if piece else 0.0
        piece.append(replace(stretch, at=at))
        filled = at + length
    return pieces + [tuple(piece)] if piece else pieces


def words_of(data: bytes, exact: bool = True) -> tuple[list[Word], str]:
    """The words of whisper-cli's full JSON file and the language. ``exact``: the times it worked out for each word."""
    found = json.loads(data.decode('utf-8', 'surrogateescape'), strict=False)
    words: list[Word] = []
    for part in found.get('transcription', ()):
        for token in part.get('tokens', ()):
            text = token.get('text', '')
            if not text or text.startswith('[_') or text.startswith('<|'):
                continue
            start, end = (token['offsets'][key] / 1000 for key in ('from', 'to'))
            if exact and token.get('t_dtw', -1) >= 0:
                start = token['t_dtw'] / 100
                end = max(start, end)
            if words and not text.startswith(' '):          # the rest of a word, or its full stop
                words[-1] = replace(words[-1], text=words[-1].text + text, end=max(words[-1].end, end))
            else:
                words.append(Word(start, end, text))
    whole = [replace(word, text=word.text.encode('utf-8', 'surrogateescape').decode('utf-8', 'replace')) for word in words]
    return [word for word in whole if word.text.strip()], found.get('result', {}).get('language', '')


def place(words, piece) -> list[Word]:
    """The words of a piece in the seconds of the video. Each goes to the stretch it was said in, in order: the nearest one,
    but rather with the end of a sentence at the end of a stretch."""
    if not words or not piece:
        return []
    ends = [stretch.at + stretch.end - stretch.start for stretch in piece]

    def away(word, number):
        middle = (word.start + word.end) / 2
        return max(piece[number].at - middle, middle - ends[number], 0.0)
    best = [0.0 if number == 0 else float('inf') for number in range(len(piece))]
    came: list[list[int]] = []
    for at, word in enumerate(words):
        before = _SENTENCE.search(words[at - 1].text) if at else None
        clause = _CLAUSE.search(words[at - 1].text) if at else None
        change = 0.0 if at == 0 else 0.0 if before else 0.1 if clause else 0.35
        now, source = [], []
        lowest, where = float('inf'), 0
        for number in range(len(piece)):
            stay = best[number] if at else (0.0 if number == 0 else float('inf'))
            if at == 0:
                cost, origin = 0.0, number
            else:
                cost, origin = (stay, number) if stay <= lowest + change else (lowest + change, where)
            now.append(cost + away(word, number))
            source.append(origin)
            if best[number] < lowest:
                lowest, where = best[number], number
        best = now
        came.append(source)
    number = min(range(len(piece)), key=best.__getitem__)
    chosen = []
    for source in reversed(came):
        chosen.append(number)
        number = source[number]
    chosen.reverse()
    placed = []
    for at, (word, number) in enumerate(zip(words, chosen)):
        stretch = piece[number]
        first, last = at == 0 or chosen[at - 1] != number, at + 1 == len(words) or chosen[at + 1] != number
        start = stretch.start if first else min(max(word.start - stretch.at + stretch.start, placed[-1].start), stretch.end)
        end = stretch.end if last else min(max(word.end - stretch.at + stretch.start, start), stretch.end)
        placed.append(Word(start, end, word.text))
    return placed


def letters(words) -> int:
    return sum(len(word.text.strip()) for word in words)


def gap(piece, placed) -> int | None:
    """The first stretch of the piece with next to no words, though somebody speaks there."""
    for number, stretch in enumerate(piece):
        length = stretch.end - stretch.start
        said = letters(word for word in placed if stretch.start <= (word.start + word.end) / 2 <= stretch.end)
        if length >= SPOKEN and said < SLOWEST * length:
            return number
    return None


def divide(piece, at: int) -> list[tuple[Stretch, ...]]:
    """The piece in two, the second beginning with stretch ``at`` (or the one after it, when that is the first of all)."""
    at = at or 1
    return [pack(part, float('inf'))[0] for part in (piece[:at], piece[at:]) if part]


# ----- lines -----

def lines(words) -> tuple[Cue, ...]:
    """The words as lines: a new one at a pause and after a sentence, never more than two rows of 42 letters."""
    groups: list[list[Word]] = []
    for word in words:
        last = groups[-1][-1] if groups else None
        if last is None or word.start - last.end >= PAUSE or _SENTENCE.search(last.text):
            groups.append([])
        groups[-1].append(word)
    parts = [part for group in groups for part in _divide(group)]
    joined: list[list[Word]] = []
    for part in parts:                      # "No." alone is gone before it is read: it goes with what follows at once
        before = joined[-1] if joined else None
        if (before and before[-1].end - before[0].start < SHORTEST and part[0].start - before[-1].end < 0.3
                and part[-1].end - before[0].start <= LONGEST and _rows(_text(before + part))):
            before.extend(part)
        else:
            joined.append(list(part))
    made = []
    for number, part in enumerate(joined):
        following = joined[number + 1][0].start if number + 1 < len(joined) else float('inf')
        start, end = part[0].start, part[-1].end
        end = max(min(max(end + LINGER, start + SHORTEST), following - APART), min(end, following), start + 0.1)
        made.append(Cue(round(start, 3), round(end, 3), '\n'.join(_rows(_text(part)) or textwrap.wrap(_text(part), LETTERS))))
    return tuple(made)


def _text(words) -> str:
    return ' '.join(''.join(word.text for word in words).split())


def _divide(words) -> list[list[Word]]:
    """In two where it reads best, until each part fits."""
    if len(words) < 2 or (_rows(_text(words)) and words[-1].end - words[0].start <= LONGEST):
        return [words]
    whole = len(_text(words))

    def cost(at):
        left = words[at - 1]
        uneven = abs(len(_text(words[:at])) - whole / 2) / whole
        return uneven - min(words[at].start - left.end, 0.5) - (0.25 if _CLAUSE.search(left.text) else 0)
    starts = [at for at in range(1, len(words)) if words[at].text.startswith(' ')] or range(1, len(words))
    at = min(starts, key=cost)
    return _divide(words[:at]) + _divide(words[at:])


def _rows(text: str) -> list[str] | None:
    """In as few rows as possible, two of them about the same length. None: it does not fit."""
    if len(text) <= LETTERS:
        return [text]
    places = [at for at, letter in enumerate(text) if letter == ' '] or range(1, len(text))
    fitting = [at for at in places if at <= LETTERS and len(text[at:].strip()) <= LETTERS]
    if not fitting:
        return None
    at = min(fitting, key=lambda at: abs(at - len(text) / 2) - (6 if _CLAUSE.search(text[:at]) else 0))
    return [text[:at].strip(), text[at:].strip()]
