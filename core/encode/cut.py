"""Lossless cuts: the stored picture and sound are copied, nothing is made anew. They can only start at a key frame.

What makes them safe here:
  * The result begins with that key frame, visibly. Pictures of the scene before it that some files store after it (open
    groups of pictures) are left out, instead of being hidden with a list that not every player reads.
  * The number of pictures to copy is counted beforehand from the file's packets, so the end is right with B-frames too.
  * Every copied picture is compared with the source before the file gets its name.
"""
from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

from .. import media
from ..errors import ConversionError, ProcessFailed
from . import texts, tracks
from .checks import check, decode
from .codecs import tag
from .damage import is_serious, lost_seconds
from .make import CHECK_WEIGHT, Made, with_ending
from .plan import RESULT, counted_from_start
from .problems import Damaged, TooShort, in_words
from .progress import Meter
from .run import explain, run, source

_NEAR = 0.0015              # s; a mark this close before a key frame means that key frame (times are rounded)
_READ_EARLY = 5.0           # s; jumping in a file can land after the wanted place, so jump earlier and skip
_HEARD = 0.2                # s; more sound than this in a part has to be in the result (a stored piece has 0.1 s at most)
_REORDER = 2.0              # s; pictures are stored at most this much out of order
_NUDGE = 0.001              # s; the skip ends just before the key frame is needed, so rounding cannot lose it
_IN_MP4 = frozenset('h264 hevc av1 vp9 mpeg4'.split())
# Only the pictures themselves, in one common form, where the kind of file and so the wrapping around them changes.
_PLAIN = {'h264': 'h264_mp4toannexb,filter_units=pass_types=1-5', 'hevc': 'hevc_mp4toannexb,filter_units=pass_types=0-31'}


def cut_plan(clip: media.Clip, start: float, end: float, keyframes: list[float]) -> tuple[float, float]:
    """Where a lossless cut really starts (the key frame at or before ``start``, else the first one) and ends."""
    if not keyframes:
        raise ConversionError(texts.NO_KEYFRAMES)
    before = [time for time in keyframes if time <= start + _NEAR]
    begin = max(before) if before else min(keyframes)
    if clip.seconds is not None:
        end = min(end, clip.seconds)
    if end <= begin:
        raise ConversionError(texts.NOTHING_BETWEEN)
    return begin, end


def container_for(clip: media.Clip) -> str:
    """The source's own kind of file where possible; else one that holds its picture and all its sound."""
    kinds, suffix, video = clip.container.split(','), clip.path.suffix.lower(), clip.video.codec
    if 'mov' in kinds:
        wanted = ['mov'] if suffix == '.mov' or video == 'h263' else ['mp4', 'mov']      # MP4 cannot hold old phones' H.263
    elif 'webm' in kinds:
        wanted = ['webm'] if suffix == '.webm' else []
    else:
        wanted = ['mp4'] if video in _IN_MP4 else []
    return next((name for name in wanted if all(tracks.holds(name, track.codec) for track in clip.audio)), 'mkv')


@in_words
def cut_lossless(clip: media.Clip, start: float, end: float, guard, folder: str, name: str, *, keyframes=None,
                 progress=None, notice=None, cancel=None, publish=nullcontext, log=None) -> Made:
    """Copy the part from ``start`` (see ``cut_plan``) to ``end`` into a new file. The arguments are those of ``make``.
    ``keyframes``: from ``media.keyframes``, when the page has them already."""
    if clip.video is None:
        raise ConversionError(texts.NO_PICTURE)
    if not clip.current():
        clip, keyframes = media.read(clip.path, cancel=cancel), None
    if keyframes is None:
        keyframes = media.keyframes(clip.path, clip.video.index, cancel=cancel)
    begin, end = cut_plan(clip, start, end, keyframes)
    pieces = _pieces(clip, begin, end, cancel)
    container = container_for(clip)
    chosen = tracks.choose(clip, container, begin=begin, end=end)
    for text in chosen.notes:
        if notice is not None:
            notice(text)
    share = (end - begin) / clip.seconds if clip.seconds else 1.0
    guard.check_room(round(clip.size * min(1.0, share) * 1.1) + 1_000_000)
    meter, seconds, notes = Meter(progress, (1.0, CHECK_WEIGHT, 2 * CHECK_WEIGHT)), end - begin, list(chosen.notes)
    with guard.workspace(folder) as workspace:
        result = workspace / (RESULT + container)
        try:
            run(_copy_args(clip, begin, end, pieces, chosen, container, result.name), seconds=seconds, progress=meter.step(0),
                cancel=cancel, log=log, cwd=workspace)
            _compare(workspace, result, _plain(clip, container), pieces.copied, meter.step(1), cancel, log)
        except ProcessFailed as error:
            raise explain(error, clip.path, with_ending(name, container)) from error
        video = clip.video
        try:
            made = check(result, seconds=seconds, picture_seconds=seconds if video.seconds is None else
                         min(seconds, video.start + video.seconds - begin), size=(video.width, video.height),
                         sound=_has_sound(chosen, begin, end), read_through=False, part=True, cancel=cancel, log=log)
        except TooShort as error:
            raise Damaged(begin + error.made) from error
        _starts_with_key_frame(made, cancel)
        report = decode(made, progress=meter.step(2), cancel=cancel, log=log)
        if is_serious(lost_seconds(clip, report), seconds):
            raise ConversionError(texts.CHECK_DAMAGED)
        if report.lost_pictures or report.lost_sounds:      # it is in the source just the same
            notes.append(texts.SMALL_DAMAGE)
            if notice is not None:
                notice(texts.SMALL_DAMAGE)
        with publish():
            path = guard.finalize(result, guard.folder(folder), with_ending(name, container), source=clip.path, kind='cut',
                                  cancel=cancel)
    if progress:
        progress(100.0, 0.0)
    return Made(Path(path), made.size, made.seconds, tuple(notes))


def _has_sound(chosen: tracks.Tracks, begin: float, end: float) -> bool | None:
    """What the check asks for. None: the part has so little of it that no piece may have been copied."""
    if not chosen.audio:
        return False
    longest = max(end - begin if track.seconds is None else min(end, track.start + track.seconds) - max(begin, track.start)
                  for track in chosen.audio)
    return True if longest > _HEARD else None


@dataclass(frozen=True)
class _Pieces:
    stored: int             # packets from the key frame on, until all pictures shown before the end are there
    copied: int             # how many of them go into the result
    needed: float           # how long before it is shown a player needs the key frame (pictures are stored out of order)


def _pieces(clip: media.Clip, begin: float, end: float, cancel) -> _Pieces:
    zero = media.clip_zero(clip.info)
    around = (begin - _READ_EARLY + zero if begin > _READ_EARLY else None, end + _REORDER + zero) if clip.jumps else None
    found = media.packets(clip.path, clip.video.index, cancel=cancel, around=around)
    first = next((number for number, packet in enumerate(found)
                  if packet.key and packet.time is not None and abs(packet.time - begin) <= _NEAR), None)
    if first is None:
        raise ConversionError(texts.NO_KEYFRAMES)
    key, after = found[first], found[first:]
    last = max(number for number, packet in enumerate(after) if packet.time is not None and packet.time < end - _NEAR)
    copied = sum(packet.time is not None and packet.time >= key.time for packet in after[:last + 1])
    if key.decoded is None:                 # Matroska does not say it for the first picture
        stream = next(stream for stream in clip.info['streams'] if stream['index'] == clip.video.index)
        needed = int(stream.get('has_b_frames') or 0) / float(clip.video.fps or 24)
    else:
        needed = max(0.0, key.time - key.decoded)
    return _Pieces(last + 1, copied, needed)


def _plain(clip: media.Clip, container: str) -> str:
    kinds = clip.container.split(',')
    same = 'mov' in kinds and container in ('mp4', 'mov') or 'matroska' in kinds and container in ('mkv', 'webm')
    return '' if same else _PLAIN.get(clip.video.codec, '')


def _copy_args(clip, begin: float, end: float, pieces: _Pieces, chosen: tracks.Tracks, container: str,
               result: str) -> list:
    jump = max(0.0, begin - _READ_EARLY) if clip.jumps else 0.0
    skip = begin - jump - pieces.needed - _NUDGE
    early = begin - jump - skip             # the copy begins this much before the key frame's moment: taken off below
    window = ['-ss', f'{skip:.6f}', '-t', f'{end - begin + early:.6f}']
    video = ['-map', f'0:{clip.video.index}', '-c', 'copy']
    pick = rf'noise=drop=lt(pts\,startpts)+gte(n\,{pieces.stored})'
    other = rf'noise=drop=lt(pts*tb\,{early - _NUDGE:.6f}),setts=ts=TS-{early:.6f}/TB'
    used = {clip.video.index, *(track.index for track in (*chosen.audio, *chosen.subtitles))}
    args = ['-fflags', '+genpts', *counted_from_start(clip, used, jump), *(['-ss', f'{jump:.6f}'] if jump else []), '-t', f'{end - jump + _REORDER:.6f}',
            *source(clip.path), *window, *video, '-bsf:v:0', pick + ',setts=pts=PTS-STARTPTS:dts=DTS-STARTPTS']
    for number, track in enumerate(chosen.audio):
        args += ['-map', f'0:{track.index}', f'-bsf:a:{number}', other]
    args += tracks.other_args(chosen, container, places=True, begin=early, seconds=end - begin)
    if container in ('mp4', 'mov'):
        args += ['-movflags', '+faststart', '-strict', 'unofficial']        # for Dolby Vision's description
        if 'mov' not in clip.container.split(','):
            args += tag(clip.video.codec, container)
    compared = ','.join(filter(None, (pick, _plain(clip, container))))
    return [*args, result, *window, *video, '-bsf:v:0', compared, '-f', 'framehash', '-hash', 'md5', 'source.txt']


def _compare(workspace: Path, result: Path, plain: str, copied: int, progress, cancel, log):
    """Every picture in the result is the source's, bit for bit, and none is missing."""
    form = ['-bsf:v:0', plain] if plain else []
    run([*source(result), '-map', '0:v:0', '-c', 'copy', *form, '-f', 'framehash', '-hash', 'md5', 'result.txt'], progress=progress, cancel=cancel, log=log, cwd=workspace)
    before, after = (_hashes(workspace / name) for name in ('source.txt', 'result.txt'))
    if not before or before != after or len(before) != copied:
        raise ConversionError(texts.CUT_DIFFERS)


def _hashes(path: Path) -> list[str]:
    """stream, dts, pts, duration, size, HASH, and sometimes more."""
    return [line.split(',')[5].strip() for line in path.read_text('utf-8').splitlines() if line and line[0] != '#']


def _starts_with_key_frame(made: media.Clip, cancel):
    zero = media.clip_zero(made.info)
    found = media.packets(made.path, made.video.index, around=(None, zero + _REORDER), cancel=cancel)
    first = found[0] if found else None
    if first is None or not first.key or first.hidden or first.time != min(p.time for p in found if p.time is not None):
        raise ConversionError(texts.CUT_DIFFERS)
