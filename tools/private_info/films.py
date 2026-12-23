"""Video and sound: what they tell, and a copy without it, made by ffmpeg without encoding anything again. No Qt."""
from __future__ import annotations

import json
import re
from pathlib import Path

from core import media, proc

from . import inside, texts
from .findings import Finding, PrivateError, add
from .tags import tag as _tag

# what ffmpeg itself names a TV programme: nobody's words
_PROGRAMME_OURS = {'service01', 'ffmpeg'}
_TEXT = ('subrip', 'ass', 'ssa', 'webvtt', 'mov_text', 'text')
_MP4 = ('.mp4', '.m4v', '.m4a', '.mov', '.3gp')
_HANDLERS = [b'VideoHandler', b'SoundHandler', b'SubtitleHandler']         # what ffmpeg calls a track that has no name


def _places_in_text(path: Path, index: int, cancel) -> bool:
    """Whether a subtitle track writes down where the camera was (drones and dash cameras do)."""
    result = proc.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', str(path),
                       '-map', f'0:{index}', '-f', 'srt', '-'], cancel=cancel, check=False)
    return bool(re.search(r'GPS\s*\(|latitude|longitude|\[lat|GPS:', result.stdout or '', re.IGNORECASE))


def _programmes(path: Path, findings: list, cancel):
    """A TV stream names its programme and station apart from the tags of the file."""
    result = proc.run([proc.exe('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe', '-show_programs', '-of',
                       'json', str(path)], cancel=cancel, check=False)
    try:
        programmes = json.loads(result.stdout or '{}').get('programs', [])
    except ValueError:
        return
    for programme in programmes:
        for key, value in (programme.get('tags') or {}).items():
            if str(value).strip().lower() not in _PROGRAMME_OURS:
                _tag(findings, 'title' if key == 'service_name' else key, value)


def scan(path: Path, cancel=None) -> tuple[dict, list, list[Finding], bool]:
    """(what ffprobe says, the tracks that stay, what the file tells, whether all of the file could be looked at)."""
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
    if 'mpegts' in str((info.get('format') or {}).get('format_name', '')):
        _programmes(path, findings, cancel)
    whole = inside.look(path, findings, cancel)
    return info, kept, findings, whole


def copy(path: Path, target: Path, info: dict, kept: list, cancel=None):
    """The tracks that stay, as they are, with no tags, chapters or anything attached."""
    command = [proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', str(path)]
    for stream in kept:
        command += ['-map', f'0:{stream["index"]}']
    command += ['-map_metadata', '-1', '-map_chapters', '-1', '-c', 'copy', '-strict', 'experimental',
                '-fflags', '+bitexact', '-flags:v', '+bitexact', '-flags:a', '+bitexact']
    for number, stream in enumerate(kept):              # which language a track is in tells nothing about anyone
        language = (stream.get('tags') or {}).get('language')
        if language and language != 'und':
            command += [f'-metadata:s:{number}', f'language={language}']
    result = proc.run([*command, str(target)], cancel=cancel, check=False)
    if result.returncode or not target.is_file() or not target.stat().st_size:
        raise PrivateError(texts.NOT_WRITTEN.format(name=path.name))
    inside.matroska.blank(target)


def spoken(made: Path, info: dict, folder: Path, cancel=None) -> bytes:
    """What stays in a copy and may have words: its subtitles, the looks they name, and what ffmpeg calls every track of an MP4."""
    tracks = [stream['index'] for stream in info.get('streams', []) if stream.get('codec_name') in _TEXT]
    command = [proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', str(made)]
    for index in tracks:
        command += ['-map', f'0:{index}', '-c', 'copy', '-f', 'data', str(folder / f'words-{index}')]
    if tracks:
        proc.run(command, cancel=cancel, check=False)           # what cannot be read here is not let through
    said = [path.read_bytes() for index in tracks if (path := folder / f'words-{index}').is_file()]
    names = _HANDLERS * len(info.get('streams', [])) if made.suffix.lower() in _MP4 else []
    return b'\n'.join([*said, *inside.matroska.subtitle_headers(made), *names])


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
