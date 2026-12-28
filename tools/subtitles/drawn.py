"""How burned-in words look: the ASS text and the filter ffmpeg gets. No Qt.

Everything becomes one ASS file, in which each run of letters names its font (``fonts.py``)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from core.subtitles.cues import MARKS, Cue, Words, draws

from . import fonts

OUTLINE, BOX, OWN = 'outline', 'box', 'own'             # OWN: as an ASS file says
BOTTOM, TOP = 'bottom', 'top'
SIZES = {'small': 0.045, 'medium': 0.056, 'large': 0.072}       # the height of the letters, of the picture's shorter side
DEFAULTS = {'how': 'put', 'look': OUTLINE, 'size': 'medium', 'place': BOTTOM}
UPRIGHT = 1.2           # upright videos are watched on phones, and their shorter side is what the letters have to share
# How far from the edge, of the height. In upright videos the apps lay their names and buttons over the lower fifth.
_FAR = {(BOTTOM, False): 0.06, (TOP, False): 0.06, (BOTTOM, True): 0.2, (TOP, True): 0.14}
_SIDE = 0.06
FILE, FONTS = 'words.ass', 'fonts'


@dataclass(frozen=True)
class Style:
    look: str = OUTLINE
    size: str = 'medium'
    place: str = BOTTOM


def script(words: Words, style: Style, picture: tuple[int, int], carried: tuple[fonts.Font, ...] = ()) -> str:
    """The ASS file for a picture of this size."""
    if style.look == OWN and words.kind == 'ass':
        return _own(words.source, carried)
    wide, high = picture
    size = SIZES[style.size] * min(wide, high) * (UPRIGHT if high > wide else 1)
    height = round(size * sum(fonts.OWN_HEIGHT) / 1000)
    # Encoding -1: a line that begins in Hebrew or Arabic runs from right to left.
    border = ('4', '&H60000000', 0, round(size * 0.22)) if style.look == BOX else ('1', '&H00000000', max(1.0, round(size * 0.07, 1)), 0)
    align = 8 if style.place == TOP else 2
    side, far = round(wide * _SIDE), round(high * _FAR[style.place, high > wide])
    lines = ['[Script Info]', 'ScriptType: v4.00+', f'PlayResX: {wide}', f'PlayResY: {high}', 'WrapStyle: 0',
             'ScaledBorderAndShadow: yes', 'YCbCr Matrix: None', '', '[V4+ Styles]',
             'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, '
             'StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
             f'Style: Words,{fonts.own()[0].name},{height},&H00FFFFFF,&H00FFFFFF,&H00000000,{border[1]},0,0,0,0,100,100,0,0,'
             f'{border[0]},{border[2]},{border[3]},{align},{side},{side},{far},-1', '', '[Events]',
             'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
    for cue in together(words.cues):
        lines.append(f'Dialogue: 0,{_stamp(cue.start)},{_stamp(cue.end)},Words,,0,0,0,,{_line(cue.text)}')
    return '\n'.join(lines) + '\n'


def together(cues) -> tuple[Cue, ...]:
    """Words that are up at the same time as one text, the earlier ones above: some files cannot hold two at once, and drawn
    apart they would change places when one ends."""
    cues = sorted(cues, key=lambda cue: (cue.start, cue.end))
    marks = sorted({moment for cue in cues for moment in (cue.start, cue.end)})
    made: list[Cue] = []
    first = 0
    for start, end in zip(marks, marks[1:]):
        while first < len(cues) and cues[first].end <= start:
            first += 1
        up = []
        for cue in cues[first:]:
            if cue.start >= end:
                break
            if cue.end > start and cue.text not in up:
                up.append(cue.text)
        text = '\n'.join(up)
        if made and made[-1].end == start and made[-1].text == text and not _begins(cues, start, text):
            made[-1] = Cue(made[-1].start, end, text)
        elif text:
            made.append(Cue(start, end, text))
    return tuple(made)


def _begins(cues, moment: float, text: str) -> bool:
    return any(cue.start == moment and cue.text == text for cue in cues)


def _stamp(seconds: float) -> str:
    hundredths = round(seconds * 100)
    return f'{hundredths // 360000}:{hundredths // 6000 % 60:02}:{hundredths // 100 % 60:02}.{hundredths % 100:02}'


def _line(text: str) -> str:
    """A cue's text with a font for every run of letters."""
    made, name = [], fonts.own()[0].name
    for part in re.split(r'(</?[ibu]>|\n)', text):
        if part == '\n':
            made.append(r'\N')
        elif re.fullmatch(r'</?[ibu]>', part):
            made.append(f'{{\\{part.strip("</>")}{int(part[1] != "/")}}}')
        else:
            for font, piece in fonts.runs(part):
                if font.name != name:
                    made.append(f'{{\\fn{font.name}}}')
                    name = font.name
                made.append(_safe(piece))
    return ''.join(made)


def _safe(text: str) -> str:
    """Braces and backslashes as letters, not as commands. (A mark may follow the last letter: it must not become \\{ with it.)"""
    return re.sub(r'\\(?=[nNh{]|$)', '\\\\\u2060', text).replace('{', r'\{').replace('}', r'\}')


# ----- an ASS file's own look -----

def _own(source: str, carried: tuple[fonts.Font, ...]) -> str:
    """The file as it is, but every font that neither it nor the app brings along becomes the app's."""
    known = {name.lower(): font for font in carried for name in font.names}
    usual = fonts.own()[0]

    def found(name: str) -> fonts.Font:
        return known.get(name.strip().lstrip('@').lower(), usual)
    # (without a line that names the fields, or before it, libass takes the usual order; one counts for later sections too)
    styles, lines, order, section = {}, [], ['name', 'fontname'], ''
    for line in source.split('\n'):
        name = line.strip().lower()
        if name.startswith('['):
            section = name
        elif section.startswith('[v4') and name.startswith('format:'):
            order = [part.strip().lower() for part in line.split(':', 1)[1].split(',')]
        elif section.startswith('[v4') and name.startswith('style:') and 'fontname' in order:
            parts = line.split(':', 1)[1].split(',')
            at = order.index('fontname')
            if len(parts) > at:
                font = found(parts[at])
                called = parts[order.index('name')] if 'name' in order[:len(parts)] else ''
                styles[called.strip().lstrip('*').lower()] = font
                parts[at] = font.name
                line = 'Style:' + ','.join(parts)
        elif section == '[fonts]' or section == '[graphics]':
            continue                                # (fonts inside the text itself: see ``carried``)
        lines.append(line)
    text = '\n'.join(lines)
    from core.subtitles.cues import events
    for match, fields in list(events(text)):
        said = fields.get('text', '')
        if match['what'].lower() == 'dialogue' and said:
            style = fields.get('style', '').strip().lstrip('*').lower()
            made = _own_line(said, styles.get(style, usual), found)
            if made != said:
                text = text.replace(match[0], match[0][:len(match[0]) - len(said)] + made, 1)
    return text


def _own_line(text: str, font: fonts.Font, found) -> str:
    """Names the font at the start and after every ``\\r``: the line's style may not exist, and libass would take a font of the computer."""
    made, style, drawing = [], font, False
    now = None
    for part in MARKS.split(text):
        if part.startswith('{') and part.endswith('}'):
            def name(mark):
                nonlocal font, now
                if mark[1] is None:
                    font, now = style, None
                    return mark[0]
                font = now = found(mark[1]) if mark[1].strip() else style
                return f'\\fn{font.name}'
            part = re.sub(r'\\\s*(?:fn([^\\}]*)|r[^\\}]*)', name, part)
            drawing = draws(part, drawing)
            made.append(part)
            continue
        if part and now is None:
            made.append(f'{{\\fn{font.name}}}')
            now = font
        if part in (r'\N', r'\n', r'\h') or drawing or not part:
            made.append(part)
        else:
            brace = part in (r'\{', r'\}')
            for use, piece in fonts.runs(part[1:] if brace else part, font):
                if use is not now:
                    made.append(f'{{\\fn{use.name}}}')
                    now = use
                made.append(part if brace else re.sub(r'\\$', '\\\\\u2060', piece))      # (see ``_safe``)
    return ''.join(made)


def spoken(words: Words) -> str:
    """All letters that are drawn."""
    return re.sub(r'</?[ibu]>', '', '\n'.join(cue.text for cue in words.cues))


# ----- for ffmpeg -----

def prepare(folder: Path, words: Words, style: Style, picture: tuple[int, int], carried: tuple[fonts.Font, ...] = ()) -> str:
    """Write what the filter needs into ``folder`` and return the filter."""
    own = style.look == OWN and words.kind == 'ass'
    place = fonts.put(folder / FONTS, fonts.LIKE_ARIAL if own else fonts.OWN_HEIGHT)
    for number, font in enumerate(carried):
        (place / f'carried{number}{font.path.suffix}').write_bytes(font.path.read_bytes())
    (folder / FILE).write_bytes(script(words, style, picture, carried).encode('utf-8'))
    return f'subtitles=filename={escaped(folder / FILE)}:fontsdir={escaped(place)}'


def escaped(path: Path) -> str:
    """A path inside a filter: once for the option, once more for the chain of filters."""
    text = re.sub(r"([\\':])", r'\\\1', path.as_posix())
    return re.sub(r"([\\'\[\],;])", r'\\\1', text)
