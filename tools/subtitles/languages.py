"""Languages a track can be marked with, by their codes. No Qt. The names are in ``texts.py``."""
from __future__ import annotations

import re

# short code (in file names), long code (inside videos), other long codes for the same
_CODES = (('en', 'eng'), ('es', 'spa'), ('pt', 'por'), ('fr', 'fra', 'fre'), ('de', 'deu', 'ger'), ('it', 'ita'), ('nl', 'nld', 'dut'),
          ('pl', 'pol'), ('sv', 'swe'), ('el', 'ell', 'gre'), ('tr', 'tur'), ('ru', 'rus'), ('uk', 'ukr'), ('ar', 'ara'), ('he', 'heb'),
          ('hi', 'hin'), ('th', 'tha'), ('ja', 'jpn'), ('zh', 'zho', 'chi'), ('ko', 'kor'))
SHORT = tuple(codes[0] for codes in _CODES)
_BY_ANY = {code: codes[0] for codes in _CODES for code in codes}
_LONG = {codes[0]: codes[1] for codes in _CODES}


def short(code: str) -> str:
    """The short code for any code; an unknown one as it is, if it can stand in a file name."""
    code = code.lower().split('-')[0].split('_')[0]
    return _BY_ANY.get(code, code if re.fullmatch('[a-z]{2,3}', code) and code != 'und' else '')


def long(code: str) -> str:
    """What is written into a video. 'und': not stated."""
    code = short(code)
    return _LONG.get(code, code if len(code) == 3 else 'und')


def of_name(stem: str) -> str:
    """``film.es`` and ``film_eng``: the language a file name ends with, or ''."""
    last = re.split(r'[.\s_()\[\]-]+', re.sub(r'(?i)[.\s_-]+(sdh|cc|forced|default)$', '', stem).rstrip(')]'))
    code = last[-1].lower() if len(last) > 1 else ''
    if code in ('mx', 'latam') and len(last) > 2:
        code = last[-2].lower()
    return _BY_ANY.get(code, '')
