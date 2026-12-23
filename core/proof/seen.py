"""The second opinion: ffprobe, a program that knows nothing of this app, reads both files whole. It must see the same tracks,
chapters and attached files, and in every track the same packets: their bytes, times, lengths and marks."""
from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter

from .. import applog, proc
from ..tags import ALSO
from ..tags.matroska import COVERS
from .common import Unproven, need

# "[mov,mp4 @ 000001f3a2b4c5d0]" on Windows, "[mov,mp4 @ 0x600003b04a80]" on a Mac: a place in memory, another one in every run.
# Only there: a number in the complaint itself counts.
_WHO = re.compile(r'^(?:\[[^\]@]* @ (?:0x)?[0-9a-fA-F]+\] ?)+')
_ADDRESS = re.compile(r' @ [0-9a-fA-Fx]+\]')
# About the file as a whole and following from its size or its details, not from picture and sound.
_FOLLOWS = ('filename', 'size', 'bit_rate', 'nb_streams')
_MORE = {'show': ('media_type',)}


_LANGUAGE = re.compile(r'-[a-z]{3}$')           # "title-eng": how ffprobe names a detail that states its language
_KIND = re.compile(r'^(movie|episode|album|opera|concert)/')        # "MOVIE/DATE_RELEASED": what an MKV's tag says it speaks of


def _plain_name(name: str) -> str:
    return _KIND.sub('', _LANGUAGE.sub('', name.lower()))


def _is_cover(stream: dict) -> bool:
    """An MKV names its attached pictures: only those with a cover's name are the cover."""
    name = next((value for key, value in (stream.get('tags') or {}).items() if key.lower() == 'filename'), '')
    return bool((stream.get('disposition') or {}).get('attached_pic')) and (
        not name or os.path.splitext(os.path.basename(name.lower()))[0] in COVERS)


def _command(path, *args) -> list:
    return [proc.exe('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe', '-show_data_hash', 'sha256', *args, str(path)]


def _complaint(line: str) -> str:
    return _WHO.sub(lambda who: _ADDRESS.sub(']', who[0]), line)


def _same_complaints(before: list[str], after: list[str], when: str, *paths):
    """Unproven, saying what differs (without the files' names), unless ffprobe says the same about both, in the same order."""
    if before == after:
        return

    def few(lines) -> str:
        return ' | '.join(lines[:3])[:400] + (f' | and {len(lines) - 3} more' if len(lines) > 3 else '') if lines else 'nothing'
    old, new = Counter(before), Counter(after)
    if old == new:
        at = next(number for number, (a, b) in enumerate(zip(before, after)) if a != b)
        text = f'the same {len(before)} lines in another order, from line {at + 1}: {before[at]} | {after[at]}'
    else:
        text = (f'{len(before)} lines before, {len(after)} after; only before: {few(list((old - new).elements()))}; '
                f'only after: {few(list((new - old).elements()))}')
    for path in paths:
        text = text.replace(str(path), '<file>').replace(os.path.basename(path), '<file>')
    raise Unproven('reading', f'ffprobe complains differently while reading {when}: {applog.without_paths(text)}')


def _about(path, changed, cancel) -> tuple[dict, dict[int, int], list[str]]:
    """What the file holds without the edited details, {ffprobe's number of a track: its place}, and the complaints."""
    result = proc.run(_command(path, '-show_format', '-show_streams', '-show_chapters', '-show_programs', '-of', 'json'),
                      cancel=cancel, check=False)
    need(result.returncode == 0, 'reading', 'ffprobe cannot read it')
    found = json.loads(result.stdout)
    about = {name: value for name, value in found.get('format', {}).items() if name not in _FOLLOWS}
    away = {name for field in changed for name in (*ALSO.get(field, ()), *_MORE.get(field, ()))}
    about['tags'] = {name: value for name, value in about.get('tags', {}).items() if name.lower() not in away and _plain_name(name) not in away}
    tracks, places = [], {}
    for stream in found.get('streams', []):
        if 'cover' in changed and _is_cover(stream):
            continue
        places[stream.pop('index')] = len(tracks)
        tracks.append(stream)
    programs = [{name: value for name, value in program.items() if name != 'streams'} for program in found.get('programs', [])]
    complaints = [_complaint(line) for line in result.stderr.splitlines()]
    return {'format': about, 'tracks': tracks, 'chapters': found.get('chapters', []), 'programs': programs}, places, complaints


class _Packets:
    """Two running checksums per track: of what is stored, and of when and how it is shown."""

    def __init__(self, places):
        self.places, self.found = places, {place: [hashlib.sha256(), hashlib.sha256(), 0] for place in places.values()}
        self.count = 0

    def line(self, text: str):
        if not text.startswith('packet|'):
            return
        self.count += 1
        parts = text.split('|')[1:]
        number = next(int(part[13:]) for part in parts if part.startswith('stream_index='))
        if number not in self.places:               # a cover that was edited
            return
        stored, shown, _count = track = self.found[self.places[number]]
        stored.update('|'.join(part for part in parts if part.startswith(('data_hash=', 'size='))).encode())
        shown.update('|'.join(part for part in parts if not part.startswith(('data_hash=', 'size=', 'stream_index='))).encode() + b'\n')
        track[2] += 1

    def result(self):
        return {place: (stored.digest(), shown.digest(), count) for place, (stored, shown, count) in self.found.items()}


def _packets(path, places, cancel, told):
    found, complaints = _Packets(places), []

    def line(text):
        found.line(text)
        if not found.count % 2000:
            told(found.count)
    code = proc.stream(_command(path, '-show_entries', 'packet=stream_index,pts,dts,duration,size,flags,data_hash:packet_side_data',
                                '-of', 'compact=nk=0'), on_stdout=line, on_stderr=complaints.append, cancel=cancel, gentle=True)
    need(code == 0, 'reading', 'ffprobe cannot read all of it')
    return found.result(), [_complaint(text) for text in complaints]


def same(old, new, changed, *, cancel=None, told=lambda packets: None):
    """Unproven unless ffprobe sees the same in both. ``told``: packets read so far, of either file."""
    before, places, complaints = _about(old, changed, cancel)
    after, new_places, more = _about(new, changed, cancel)
    need(len(before['tracks']) == len(after['tracks']), 'tracks', 'another number of tracks')
    for a, b in zip(before['tracks'], after['tracks']):
        if a != b:
            names = sorted(name for name in a.keys() | b.keys() if a.get(name) != b.get(name))
            attached = 'attachment' in (a.get('codec_type'), b.get('codec_type'))
            raise Unproven('attachments' if attached else 'tracks' if 'codec_type' in names else 'about', f'a track\'s {names}')
    need(before['chapters'] == after['chapters'], 'chapters', 'chapters')
    if before['format'] != after['format'] or before['programs'] != after['programs']:
        names = sorted(name for name in before['format'].keys() | after['format'].keys()
                       if before['format'].get(name) != after['format'].get(name))
        raise Unproven('times' if {'duration', 'start_time'} & set(names) else 'details', f'the file\'s {names}')
    left, said = _packets(old, places, cancel, told)
    right, said_more = _packets(new, new_places, cancel, told)
    for place in left:
        need(left[place][0] == right[place][0] and left[place][2] == right[place][2], 'data', f'packets of track {place}')
        need(left[place][1] == right[place][1], 'times', f'times of track {place}')
    _same_complaints(complaints, more, 'what is inside', old, new)
    _same_complaints(said, said_more, 'the packets', old, new)
