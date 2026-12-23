"""Video and sound: what they tell, and a copy without it, made by ffmpeg without encoding anything again. No Qt."""
from __future__ import annotations

import re
from pathlib import Path

from core import media, proc

from . import texts
from .findings import Finding, PrivateError, add

# tags that describe how the file is built, not anyone
TECHNICAL = {'major_brand', 'minor_version', 'compatible_brands', 'language', 'vendor_id', 'duration', 'bps',
             'number_of_frames', 'number_of_bytes', 'timecode', 'rotate', 'filename', 'mimetype'}
HANDLERS = {'videohandler', 'soundhandler', 'subtitlehandler', 'datahandler', 'core media video', 'core media audio',
            'core media metadata', 'iso media file produced by google inc.', ''}
KINDS = (('place', r'location|gps|iso6709'),
         ('serial', r'serial|uuid|content\.identifier'),
         ('device', r'(^|[._-])(make|model|manufacturer|device|brand)($|[._-])|android\.version|^firmware'),
         ('date', r'date|time|year'),
         ('name', r'artist|author|composer|performer|owner|copyright|publisher|producer|director'),
         ('program', r'encoder|encoded_by|software|writing'),
         ('text', r'^name$|title|comment|description|synopsis|keywords|lyrics|album|show|genre|caption|subject'))
_OURS = re.compile(r'^lav[fc]', re.IGNORECASE)          # what ffmpeg itself writes


def _sort(key: str) -> str:
    name = key.lower()
    for kind, pattern in KINDS:
        if re.search(pattern, name):
            return kind
    return 'other'


def _tag(findings: list, key: str, value):
    name, words = key.lower(), str(value).strip()
    if name.startswith(('_statistics', 'number_of', 'duration', 'bps')) or name in TECHNICAL:
        return
    if name == 'handler_name' and words.lower() in HANDLERS:
        return
    if name in ('encoder', 'software') and _OURS.match(words):
        return
    kind = 'other' if name == 'handler_name' else _sort(name)
    says = words if kind != 'other' else f'{key}: {words}'
    add(findings, kind, says, '' if kind == 'program' else words)


def _places_in_text(path: Path, index: int, cancel) -> bool:
    """Whether a subtitle track writes down where the camera was (drones and dash cameras do)."""
    result = proc.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', str(path),
                       '-map', f'0:{index}', '-f', 'srt', '-'], cancel=cancel, check=False)
    return bool(re.search(r'GPS\s*\(|latitude|longitude|\[lat|GPS:', result.stdout or '', re.IGNORECASE))


def scan(path: Path, cancel=None) -> tuple[dict, list, list[Finding]]:
    """(what ffprobe says, the tracks that stay, what the file tells)."""
    info = media.probe(path, chapters=True, cancel=cancel)
    findings: list = []
    for key, value in ((info.get('format') or {}).get('tags') or {}).items():
        _tag(findings, key, value)
    covers = {stream['index'] for stream in media.cover_streams(info)}
    kept = []
    for stream in info.get('streams', []):
        index, kind = stream['index'], stream.get('codec_type')
        tags = stream.get('tags') or {}
        if index in covers:
            add(findings, 'picture', texts.COVER)
            continue
        if kind == 'attachment':
            add(findings, 'file', tags.get('filename', '?'), str(tags.get('filename', '')))
            continue
        for key, value in tags.items():
            _tag(findings, key, value)
        if kind not in ('video', 'audio', 'subtitle'):
            add(findings, 'track', texts.DATA_TRACK)
        elif kind == 'subtitle' and _places_in_text(path, index, cancel):
            add(findings, 'place', texts.PLACE_TRACK)
        else:
            kept.append(stream)
    if any((chapter.get('tags') or {}).get('title') for chapter in info.get('chapters', [])):
        add(findings, 'text', texts.CHAPTERS)
    if not any(stream.get('codec_type') in ('video', 'audio') for stream in kept):
        raise PrivateError(texts.NOT_READABLE.format(name=path.name))
    return info, kept, findings


def copy(path: Path, target: Path, info: dict, kept: list, cancel=None):
    """The tracks that stay, as they are, with no tags, chapters or anything attached."""
    command = [proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', str(path)]
    for stream in kept:
        command += ['-map', f'0:{stream["index"]}']
    command += ['-map_metadata', '-1', '-map_chapters', '-1', '-c', 'copy', '-strict', 'unofficial',
                '-fflags', '+bitexact', '-flags:v', '+bitexact', '-flags:a', '+bitexact']
    for number, stream in enumerate(kept):              # which language a track is in tells nothing about anyone
        language = (stream.get('tags') or {}).get('language')
        if language and language != 'und':
            command += [f'-metadata:s:{number}', f'language={language}']
    result = proc.run([*command, str(target)], cancel=cancel, check=False)
    if result.returncode or not target.is_file() or not target.stat().st_size:
        raise PrivateError(texts.NOT_WRITTEN.format(name=path.name))


def _turn(stream: dict) -> list:
    return [side.get('rotation') for side in stream.get('side_data_list') or () if 'rotation' in side]


def same(path: Path, target: Path, info: dict, kept: list, cancel=None) -> bool:
    """Whether the copy holds the very same picture and sound, turned the same way."""
    before, after = media.stream_hashes(path, cancel=cancel), media.stream_hashes(target, cancel=cancel)
    made = media.probe(target, cancel=cancel).get('streams', [])
    if len(made) != len(kept) or len(after) != len(kept):
        return False
    return all(before.get(stream['index']) == after.get(number) and _turn(stream) == _turn(made[number])
               for number, stream in enumerate(kept))
