"""Subtitles as text: SRT, VTT and ASS files read into ``Cue``s and written again. No Qt, no ffmpeg.

A cue's text holds only the marks every kind knows: <i>, <b>, <u> and line breaks."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path

from core.errors import MediaError

from . import letters, texts

KINDS = {'.srt': 'srt', '.vtt': 'vtt', '.ass': 'ass', '.ssa': 'ass'}
ENDINGS = {'srt': 'srt', 'vtt': 'vtt', 'ass': 'ass'}
BIGGEST = 20_000_000                    # bytes; longer than any film's subtitles
_LAST = 359_999.999                     # s: 99:59:59.999, the last moment the files can name


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class Words:
    """What a subtitle file or track says. ``source``: the whole ASS text when it is one, to keep its look."""
    kind: str
    cues: tuple[Cue, ...]
    source: str = ''
    encoding: str = 'utf-8'
    guessed: bool = False               # the encoding is only the likely one
    left_out: int = 0                   # pieces that made no sense

    @property
    def seconds(self) -> float:
        return max((cue.end for cue in self.cues), default=0.0)


# ----- reading -----

def read(path, encoding: str | None = None) -> Words:
    """A subtitle file. ``encoding``: the one the user chose. MediaError with a sentence when it is none."""
    path = Path(path)
    if path.stat().st_size > BIGGEST:
        raise MediaError(texts.NOT_SUBTITLES.format(name=path.name))
    data = path.read_bytes()
    text, used, guessed = letters.decode(data, encoding)
    try:
        return parse(text, KINDS.get(path.suffix.lower(), ''), used, guessed)
    except ValueError as error:
        raise MediaError((texts.EMPTY_FILE if not data.strip() else texts.NOT_SUBTITLES).format(name=path.name)) from error


def parse(text: str, kind: str = '', encoding: str = 'utf-8', guessed: bool = False) -> Words:
    """``kind`` is only a hint: files are often named wrongly. ValueError when nothing in it is a subtitle."""
    text = text.lstrip('\ufeff').replace('\r\n', '\n').replace('\r', '\n').replace('\0', '')
    if re.match(r'\s*WEBVTT\b', text):
        kind = 'vtt'
    elif re.search(r'^\s*\[(Script Info|Events)\]', text, re.MULTILINE | re.IGNORECASE):
        kind = 'ass'
    elif kind != 'vtt':
        kind = 'srt'
    found, bad = _ass(text) if kind == 'ass' else _blocks(text, kind)
    if not found:
        raise ValueError('no subtitles')
    return Words(kind, tuple(sorted(found, key=lambda cue: (cue.start, cue.end))), text if kind == 'ass' else '', encoding, guessed, bad)


_TIME = r'(?:(\d{1,3})\s*:\s*)?(\d{1,2})\s*:\s*(\d{1,2})(?:\s*[,.:]\s*(\d{1,3}))?'
_TIMES = re.compile(rf'^\s*{_TIME}\s*-+\s*>\s*{_TIME}(?:\s+.*)?$')

# Meant as times, but broken: nothing but a time (with three parts), and perhaps the number, on one side of the arrow. (An arrow can be
# among the words, too: "10:30 --> the bus".)
_CLOCK = r'\d+\s*[:;.]\s*\d{2}\s*[:;.,]'
_NUMBER = r'(?:\d+[.)]?\s+)?'
_NEARLY = re.compile(rf'(?:{_NUMBER}{_CLOCK}[\d\s:;.,]{{0,40}}[^\s>]{{0,40}}\s*-->|[^\s>]{{0,40}}\s*-->\s*{_CLOCK})')


def _seconds(hours, minutes, seconds, part) -> float:
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds) + (int(part.ljust(3, '0')) / 1000 if part else 0.0)


def _blocks(text: str, kind: str) -> tuple[list[Cue], int]:
    """The line with the times is what counts: numbers and blank lines around it are often missing or wrong."""
    lines = text.split('\n')
    places = [(number, match) for number, line in enumerate(lines) if '>' in line and (match := _TIMES.match(line))]
    found, bad = [], sum('-->' in line and not _TIMES.match(line) and bool(_NEARLY.match(line.strip())) for line in lines)
    for (number, match), (following, _) in zip(places, [*places[1:], (len(lines) + 1, None)]):
        said = lines[number + 1:following]
        if following <= len(lines):
            # What stands right above the next line of times is its number (or, in VTT, its name), not something said.
            if said and (re.fullmatch(r'\s*\d+\s*', said[-1]) or (kind == 'vtt' and len(said) > 1 and said[-1].strip() and not said[-2].strip())):
                said.pop()
        if kind == 'vtt':                       # a blank line ends the cue; what follows is a note, a style or a name
            said = said[:next((at for at, line in enumerate(said) if not line.strip()), len(said))]
        start, end = _seconds(*match.groups()[:4]), _seconds(*match.groups()[4:])
        words = _marks('\n'.join(said), kind)
        if end <= start:
            bad += 1
        elif words:
            found.append(Cue(start, end, words))
    return found, bad


def _marks(text: str, kind: str) -> str:
    """Only <i>, <b> and <u> stay, each closed; everything else that is no word goes."""
    text = re.sub(r'\{\\[^}]*\}', '', text).strip()
    if kind == 'vtt':
        text = re.sub(r'<(/?)([ibu])(?:\.[^>]*)?>', r'<\1\2>', text)
    pieces, opened, end = [], [], 0
    for mark in re.finditer(r'<(/?)([a-zA-Z][\w.]*|\d[\d:.]*)([^<>]*)>', text):
        pieces.append(_plain(text[end:mark.start()], kind))
        end = mark.end()
        name = mark[2].lower()
        if name not in ('i', 'b', 'u'):
            continue
        if not mark[1]:
            if name not in opened:
                opened.append(name)
                pieces.append(f'<{name}>')
        elif name in opened:
            again = opened[opened.index(name) + 1:]
            pieces += [f'</{other}>' for other in reversed(opened[opened.index(name):])] + [f'<{other}>' for other in again]
            opened = opened[:opened.index(name)] + again
    pieces += [_plain(text[end:], kind), *(f'</{name}>' for name in reversed(opened))]
    lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in ''.join(pieces).split('\n')]
    made = '\n'.join(line for line in lines if line)
    while (less := re.sub(r'<([ibu])>(\s*)</\1>', r'\2', made)) != made:
        made = less
    return made.strip()


def _plain(text: str, kind: str) -> str:
    return html.unescape(text).replace('\xa0', ' ') if kind == 'vtt' or re.search(r'&(amp|lt|gt|nbsp|#\d+);', text) else text


_ASS_TIME = re.compile(r'\s*(\d+):(\d{1,2}):(\d{1,2})(?:[.:](\d{1,3}))?\s*$')


def _ass(text: str) -> tuple[list[Cue], int]:
    found, bad = [], 0
    for line, fields in events(text):
        if line.group('what').lower() != 'dialogue':
            continue
        start, end = (_ASS_TIME.match(fields.get(name, '')) for name in ('start', 'end'))
        if not start or not end:
            bad += 1
            continue
        begin, stop = _seconds(*start.groups()), _seconds(*end.groups())
        words = _ass_words(fields.get('text', ''))
        if stop > begin and words:
            found.append(Cue(begin, stop, words))
    # The same words drawn several times on top of each other (outline, shadow, glow) are said once.
    return list(dict.fromkeys(found)), bad


_EVENT = re.compile(r'^(?P<what>Dialogue|Comment)\s*:\s*(?P<rest>.*)$', re.IGNORECASE)
_USUAL = ['layer', 'start', 'end', 'style', 'name', 'marginl', 'marginr', 'marginv', 'effect', 'text']


def events(text: str):
    """(the line's match, its fields by name) of every line of [Events]."""
    order, inside = _USUAL, False
    for line in text.split('\n'):
        if line.strip().startswith('['):
            inside = line.strip().lower() == '[events]'
        elif inside and line.lower().startswith('format:'):
            order = [name.strip().lower() for name in line.split(':', 1)[1].split(',')]
        elif inside and (match := _EVENT.match(line)):
            yield match, dict(zip(order, match['rest'].split(',', len(order) - 1)))


MARKS = re.compile(r'(\\[Nnh{}]|\{[^}]*\})')     # what is no plain word in an ASS line; \{ and \} are braces to be shown


def draws(mark: str, now: bool) -> bool:
    """Whether what follows this mark is a drawing, not words. ``now``: whether it was one before."""
    asked = re.findall(r'\\\s*p(?!os|bo)\s*\(?\s*\+?([0-9]*)', mark)
    return bool(asked[-1].strip('0')) if asked else now


def _ass_words(text: str) -> str:
    made, drawing = [], False
    for part in MARKS.split(text.replace('<', '\ue000').replace('>', '\ue001')):
        if part.startswith('{') and part.endswith('}'):
            drawing = draws(part, drawing)
            made += [f'<{name}>' if on not in ('', '0') else f'</{name}>' for name, on in re.findall(r'\\([ibu])(\d*)(?![a-zA-Z(])', part)]
        elif not drawing:
            made.append({r'\N': '\n', r'\n': '\n', r'\h': ' ', r'\{': '\ue002', r'\}': '\ue003'}.get(part, part))
    words = _marks(''.join(made), 'ass')
    for mark, letter in zip('\ue000\ue001\ue002\ue003', '<>{}'):
        words = words.replace(mark, letter)
    return words


# ----- writing -----

def write(words: Words, kind: str) -> bytes:
    """The whole file, in UTF-8."""
    if kind == 'ass':
        return ('\ufeff' + words.source).encode('utf-8')       # (the mark: older players need it to see that it is UTF-8)
    if kind == 'vtt':
        body = ''.join(f'{_stamp(cue.start, ".")} --> {_stamp(cue.end, ".")}\n{_escaped(cue.text)}\n\n' for cue in words.cues)
        return f'WEBVTT\n\n{body}'.encode()
    body = ''.join(f'{number}\n{_stamp(cue.start, ",")} --> {_stamp(cue.end, ",")}\n{cue.text}\n\n'
                   for number, cue in enumerate(words.cues, 1))
    return body.replace('\n', '\r\n').encode()


def _stamp(seconds: float, point: str) -> str:
    whole, part = divmod(round(min(seconds, _LAST) * 1000), 1000)
    return f'{whole // 3600:02}:{whole // 60 % 60:02}:{whole % 60:02}{point}{part:03}'


def _escaped(text: str) -> str:
    text = re.sub(r'<(?!/?[ibu]>)', '&lt;', re.sub(r'&(?!\w+;)', '&amp;', text))
    return text.replace('-->', '--&gt;')
