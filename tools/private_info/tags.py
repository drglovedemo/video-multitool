"""What kind of detail a named tag is, and which tags only say how a file is built. No Qt."""
from __future__ import annotations

import re

from .findings import add

# tags that describe how the file is built, not anyone
TECHNICAL = {'major_brand', 'minor_version', 'compatible_brands', 'language', 'vendor_id', 'duration', 'bps',
             'number_of_frames', 'number_of_bytes', 'timecode', 'rotate', 'filename', 'mimetype', 'alpha_mode'}
# what programs and Apple devices call every track, whoever made the file
HANDLERS = {'videohandler', 'soundhandler', 'subtitlehandler', 'datahandler', 'core media video', 'core media audio',
            'core media metadata', 'core media data handler', 'apple video media handler', 'apple sound media handler',
            'apple alias data handler', 'apple url data handler', 'apple metadata handler', 'apple text media handler',
            'time code media handler', 'timecodehandler', 'iso media file produced by google inc.', ''}
KINDS = (('place', r'location|gps|iso6709'),
         ('serial', r'serial|uuid|content\.identifier'),
         ('device', r'(^|[._-])(make|model|manufacturer|device|brand)($|[._-])|android\.version|^firmware'),
         ('date', r'date|time|year'),
         ('name', r'artist|author|composer|performer|owner|copyright|publisher|producer|director|engineer|technician'),
         ('program', r'encoder|encoded_by|software|writing'),
         ('text', r'^name$|title|comment|description|synopsis|keywords|lyrics|album|show|genre|caption|subject'))
_OURS = re.compile(r'^(lav[fc]|ffmpeg$)', re.IGNORECASE)        # what ffmpeg itself writes


def sort(key: str) -> str:
    name = key.lower()
    for kind, pattern in KINDS:
        if re.search(pattern, name):
            return kind
    return 'other'


def tag(findings: list, key: str, value):
    name, words = key.lower(), str(value).replace('\x00', ' ').strip()
    if name.startswith(('_statistics', 'number_of', 'duration', 'bps')) or name in TECHNICAL:
        return
    if name == 'time_reference' and words == '0':
        return
    if name == 'handler_name' and words.lower() in HANDLERS:
        return
    if name in ('encoder', 'software', 'writing_app', 'muxing_app') and _OURS.match(words):
        return
    kind = 'other' if name == 'handler_name' else sort(name)
    says = words if kind != 'other' else f'{key}: {words}'
    add(findings, kind, says, '' if kind == 'program' else words)
