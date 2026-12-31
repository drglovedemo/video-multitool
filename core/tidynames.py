"""What the name of a video says: show, season, episode, title and year out of "Show.S01E02.The.Title.1080p.WEB" or "Movie (2019)", and
titles without what only describes the file ("1080p", "WEB-DL", "(Official Video)"). Rules only: no files, no Qt.

    read_name('Coast.S01E02.Tides.1080p.WEB-DL')    # Said(title='Tides', show='Coast', season=1, episode=2)
    read_name('The Long Way Home (2019)')           # Said(title='The Long Way Home', year='2019')
    clean_title('Tides (Official Video) [HD]')      # 'Tides'

``Said.sure`` is False where it is a guess ("Holiday 2019": a year, or part of the title?). Whoever asks shows it before anything is changed.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

# What stands for characters Windows does not allow in a name, in files of some programs.
_FROM_WIDE = str.maketrans({'＂': '"', '＊': '*', '：': ':', '＜': '<', '＞': '>', '？': '?', '｜': '|', '⧸': '/', '⧹': '\\'})
_YOUTUBE_ID = re.compile(r'\s*\[([\w-]{11})\]$')

# Never a word of a title: how large, where from, which codec.
_SURE = re.compile(r'(?:(?:480|540|576|720|1080|1440|2160|4320)[pi]\d{0,2}|web-?dl|web-?rip|blu-?ray|b[dr]-?rip|dvd-?rip|hd-?rip|hdtv(?:rip)?|pdtv|'
                   r'dvdscr|[xh]\.?26[456]|hevc|xvid|divx|aac(?:\d.*)?|e?ac-?3|ddp?\+?\d.*|dts(?:-?hd.*|-?x)?|truehd|(?:8|10)-?bits?|hdr10\+?)'
                   r'(?:-[\w.]+)?', re.I)
# Only beside one of those, and only in capitals: any of these could be a word of a title.
_BESIDE = {'WEB', 'HD', 'FHD', 'UHD', 'QHD', '4K', '8K', 'HQ', 'HDR', 'SDR', 'DV', 'REMUX', 'ATMOS', 'PROPER', 'REPACK', 'INTERNAL', 'EXTENDED',
           'UNCUT', 'UNRATED', 'REMASTERED', 'LIMITED', 'COMPLETE', 'IMAX', 'MULTI', 'DUAL', 'LATINO', 'CASTELLANO', 'SPANISH', 'ENGLISH',
           'SUBBED', 'DUBBED', 'SUBS', 'NF', 'AMZN', 'DSNP', 'HMAX', 'HULU', 'ATVP', 'DVD', 'BD'}
_AT_THE_END = {'WEB', 'HD', 'FHD', 'UHD', 'QHD', '4K', '8K', 'HQ', 'HDR'}       # these are enough by themselves, as the last words
_IN_BRACKETS = {'official', 'oficial', 'music', 'musical', 'video', 'videoclip', 'clip', 'audio', 'lyric', 'lyrics', 'letra', 'visualizer',
                'hd', 'hq', 'uhd', 'fhd', '4k', '8k', 'web', 'hdr', 'mv', 'with', 'con', 'in'}
_NOT_ALONE = {'official', 'oficial', 'music', 'musical', 'clip', 'with', 'con', 'in'}
_BRACKETS = re.compile(r'\s*(?:\(([^()\[\]]*)\)|\[([^()\[\]]*)\])')

_EPISODES = (                                                       # pattern, whether it is certain
    (re.compile(r'(?<![a-z\d])s(\d{1,2})[\s._-]{0,3}e(\d{1,4})(?:-?e\d{1,4}|-\d{2,3}(?![\dpi]))*(?![a-z\d])', re.I), True),
    (re.compile(r'(?<![a-z\d])(\d{1,2})x(\d{2,3})(?:-\d{2,3})?(?![a-z\d])', re.I), True),
    (re.compile(r'(?<![^\W\d_])(?:season|temporada|temp\.?|series)\s*(\d{1,2})\s*[-–—,.]?\s*(?:episode|episodio|cap[ií]tulo|ep|cap)\.?\s*(\d{1,4})(?!\d)',
                re.I), True),
    (re.compile(r'(?<![^\W\d_])()(?:episode|episodio|cap[ií]tulo|ep)\.?\s*(\d{1,4})(?!\d)', re.I), False),
    (re.compile(r'(?<![a-z\d])()e(\d{2,3})(?![a-z\d])', re.I), False))
_FANSUB = re.compile(r'^\[[^\]]+\]\s*(.+?)\s+-\s+(\d{1,3})(?:v\d)?(?=\s*(?:[\[(]|$))')      # "[Group] Show - 05 [1080p]"
_YEAR = re.compile(r'(?<![\d-])(19\d\d|20\d\d)(?![\d]|-\d)')
_YEAR_IN_BRACKETS = re.compile(r'[(\[](19\d\d|20\d\d)[)\]]')
_DATE = re.compile(r'(?<!\d)(?:19|20)\d\d[\s._-]?(?:0[1-9]|1[0-2])[\s._-]?(?:0[1-9]|[12]\d|3[01])(?!\d)')
_EDGES = ' \t-–—_,:;'


@dataclass(frozen=True)
class Said:
    title: str = ''
    year: str = ''
    show: str = ''
    season: int | None = None
    episode: int | None = None
    sure: bool = True


def plain(name: str) -> str:
    """A name reduced to its letters and digits, for comparing: "Canción" and "cancion" are the same."""
    letters = unicodedata.normalize('NFKD', name).casefold()
    return ''.join(letter for letter in letters if letter.isalnum())


def _words_apart(name: str) -> str:
    """"The.Long_Way.Home" as words. Names like S.W.A.T. keep their dots; a name with spaces and few dots is taken as it was
    written."""
    name = name.strip()
    if not re.search(r'[._]', name) or ' ' in name and len(re.findall(r'(?<=\w)\.(?=\w)', name)) < 3:
        return name
    kept = []

    def keep(match):
        kept.append(match[0])
        return f' \0{len(kept) - 1}\0 '
    name = re.sub(r'(?<![^\W_])(?:[A-Z]\.){3,}(?:[A-Z](?![^\W_]))?', keep, name)
    name = re.sub(r'([hx])\.(26[456])', r'\1\2', name, flags=re.I)
    name = re.sub(r'\s+', ' ', re.sub(r'[._]+', ' ', name))
    return re.sub(r'\0(\d+)\0', lambda match: kept[int(match[1])], name).strip()


def _without_brackets(text: str) -> str:
    """Without brackets that hold nothing but such words: "(Official Video)", "[1080p]". Any other word in it keeps it: "(4K Remaster)"."""
    def look(match):
        words = [word for word in re.split(r'[\s,]+', (match[1] or match[2] or '').strip()) if word]
        about = [bool(_SURE.fullmatch(word)) or word.casefold() in _IN_BRACKETS for word in words]
        alone = any(_SURE.fullmatch(word) or word.casefold() not in _NOT_ALONE for word in words)
        return '' if words and all(about) and alone else match[0]
    return _BRACKETS.sub(look, text)


def _without_tail(text: str) -> str:
    """Without what follows the title in the names of downloads: from the first word on that only describes the file."""
    words = text.split(' ')
    first = next((number for number, word in enumerate(words) if _SURE.fullmatch(word.strip('()[],'))), None)
    if first is None:
        first, beside = len(words), _AT_THE_END
    else:
        beside = _BESIDE
    while first > 0 and words[first - 1].strip('()[],') in beside:
        first -= 1
    kept = ' '.join(words[:first])
    return kept if kept.strip(_EDGES + '([') else ''


def _neat(text: str) -> str:
    text = re.sub(r'\s{2,}', ' ', text).lstrip(_EDGES + '.').rstrip(_EDGES)
    if text.count('(') > text.count(')') or text.count('[') > text.count(']'):          # an open bracket: what was in it is gone
        text = re.sub(r'\s*[(\[][^)\]]*$', '', text).strip(_EDGES)
    return text


def _readable(name: str) -> str:
    if not any(unicodedata.east_asian_width(letter) == 'W' for letter in name):         # in Japanese or Chinese they belong there
        name = name.translate(_FROM_WIDE)
    found = _YOUTUBE_ID.search(name)
    if found and re.search(r'[A-Z]', found[1]) and re.search(r'[a-z]', found[1]) and re.search(r'[\d_-]', found[1]):
        name = name[:found.start()] or name
    return _words_apart(name)


def clean_title(title: str) -> str:
    """The title without what only describes or advertises the file. One that would be empty then stays as it is."""
    text = _readable(title) if len(re.findall(r'[._]', title)) > 1 or '[' in title else title.translate(_FROM_WIDE)
    return _neat(_without_tail(_without_brackets(text))) or title


def is_file_name(title: str) -> bool:
    """Whether a title is really the name of a download: it says an episode or what the file is made of."""
    text = _readable(title)
    return any(pattern.search(text) for pattern, sure in _EPISODES if sure) or \
        any(_SURE.fullmatch(word.strip('()[],')) for word in text.split(' '))


def _from_camera(name: str) -> bool:
    """"VID_20260217_213044", "IMG-1234567": a number a device gave, no title."""
    digits = sum(letter.isdigit() for letter in name)
    return digits >= 6 and sum(letter.isalpha() for letter in name) <= 8


def read_name(stem: str) -> Said:
    """What a file's name (without its ending) says of the video. Only what it really says; the title is '' when there is none."""
    name = _readable(stem)
    if found := _FANSUB.match(name):
        return Said(show=_neat(found[1]), episode=int(found[2]))
    for pattern, sure in _EPISODES:
        if found := pattern.search(name):
            return _episode(name, found, sure and _is_episode(name, found))
    name = _without_brackets(name)
    return _film(name) or (Said() if _from_camera(name) else Said(title=_neat(_without_tail(name))))


def _is_episode(name: str, found: re.Match) -> bool:
    """"1x02" and " - 3x10 - " are; "Abs 3x10 workout" may be anything."""
    beside = name[:found.start()].rstrip()[-1:] + name[found.end():].lstrip()[:1]
    return 'x' not in found[0].lower() or found[2].startswith('0') or any(sign in '-–—' for sign in beside)


def _episode(name: str, found: re.Match, sure: bool) -> Said:
    show = _neat(_without_brackets(re.sub(r'^\[[^\]]+\]\s*', '', name[:found.start()])))
    title = _neat(_without_tail(_without_brackets(name[found.end():])))
    return Said(title, '', show, int(found[1]) if found[1] else None, int(found[2]), sure)


def _film(name: str) -> Said | None:
    """"Movie (2019)", "Movie.2019.1080p". The last year counts: "2001 A Space Odyssey 1968"."""
    newest = date.today().year + 1
    inside = [found for found in _YEAR_IN_BRACKETS.finditer(name) if int(found[1]) <= newest and _neat(name[:found.start()])]
    if inside:
        found = inside[-1]
        rest = _without_tail(name[found.end():])
        return Said(_neat(name[:found.start()] + (rest if rest.strip(_EDGES) else '')), found[1])
    if _DATE.search(name):
        return None
    before = _without_tail(name) or name
    years = [found for found in _YEAR.finditer(before) if int(found[1]) <= newest and _neat(before[:found.start()])]
    if not years or _neat(before[years[-1].end():]):                # in the middle of the title it belongs to it
        return None
    return Said(_neat(before[:years[-1].start()]), years[-1][1], sure=len(before.strip()) < len(name.strip()))
