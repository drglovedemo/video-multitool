"""What a joined video tells about itself: the date of the first clip, a title, and one chapter for each clip. No Qt.

The place, the names and the chapters inside the clips belong to one clip and not to the whole, so they stay out.
"""
from __future__ import annotations

import re

from . import texts

CHAPTERS = 'chapters.txt'
_DATE = re.compile(r'(\d{4})-\d\d-\d\d[T ]\d\d:\d\d')
_LONGEST = 300              # characters of a title


def _tag(clip, name: str) -> str:
    """A tag of the file, or of its picture where the file as a whole has none."""
    streams = [stream.get('tags') or {} for stream in clip.info.get('streams', []) if stream.get('index') == clip.video.index]
    return next((str(value).strip() for tags in (clip.tags, *streams) for key, value in tags.items()
                 if key.lower() == name and str(value).strip()), '')


def date(clips) -> str:
    """When the first clip was taken; '' when it does not say (cameras without a clock write a year long ago)."""
    said = _tag(clips[0], 'creation_time')
    found = _DATE.match(said)
    return said if found and int(found[1]) > 1980 else ''


def title(clips) -> str:
    """The one all clips share; else the first clip's, with the word that it is joined, as the file's name has it."""
    first = _tag(clips[0], 'title')[:_LONGEST]
    if not first or all(_tag(clip, 'title')[:_LONGEST] == first for clip in clips):
        return first
    return texts.FILE.format(name=first)


def args(clips) -> list[str]:
    return [part for key, value in (('creation_time', date(clips)), ('title', title(clips))) if value
            for part in ('-metadata', f'{key}={value}')]


def chapters(clips, lengths, begins: float = 0.0) -> str:
    """ffmpeg's own form of a list of chapters: one for each clip, named after its file."""
    lines, start = [';FFMETADATA1'], 0.0
    for clip, length in zip(clips, lengths):
        end = start + length
        name = re.sub(r'([=;#\\\n])', r'\\\1', clip.path.stem)
        lines += ['[CHAPTER]', 'TIMEBASE=1/1000', f'START={round((start + (begins if start else 0)) * 1000)}',
                  f'END={round((end + begins) * 1000)}', f'title={name}']
        start = end
    return '\n'.join(lines) + '\n'
