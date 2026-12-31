"""Finding media files and reading what is in them with ffprobe (read-only)."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field, replace
from fractions import Fraction
from pathlib import Path

from . import proc, startlog, texts
from .errors import MediaError
from .folders import natural_key
from .identity import HIDDEN_PREFIXES

# File types picked up when a folder is added, and offered in "Open with" (a file added by itself is always tried).
VIDEO = frozenset('.mp4 .m4v .mov .mkv .webm .avi .wmv .asf .flv .f4v .3gp .3g2 .ts .m2ts .mts .mpg .mpeg .m2v .vob .ogv '
                  '.mxf .divx'.split())
AUDIO = frozenset('.mp3 .m4a .m4b .aac .flac .ogg .oga .opus .wav .aif .aiff .aifc .wma .wv .ape .ac3 .eac3 .dts .mka '
                  '.caf .amr .au .w64 .mp2 .tta'.split())
IMAGE = frozenset('.png .jpg .jpeg .webp .bmp .gif .tif .tiff .heic .heif .avif'.split())
_KINDS = {'video': VIDEO, 'audio': AUDIO, 'image': IMAGE}


def suffixes_of(kinds) -> frozenset[str]:
    """The file types of these kinds ('video', 'audio', 'image'), as ``ToolSpec.accepts`` names them."""
    return frozenset().union(*(_KINDS[kind] for kind in kinds))


def kind_of(path) -> str | None:
    """'video', 'audio' or 'image' by the file's type; None for anything else."""
    suffix = os.path.splitext(str(path))[1].lower()
    return next((kind for kind, suffixes in _KINDS.items() if suffix in suffixes), None)


def folder_files(path, suffixes) -> tuple[Path, list[Path]]:
    """An added folder, resolved, and the files inside it at any depth whose extension is in ``suffixes``
    (Mac ``._`` copies and hidden work files (``identity.HIDDEN_PREFIXES``) left out), in the order people count in
    (``folders.natural_key``), each as a full resolved path.

    The folder is resolved once and the names found are joined to it: ``Path.resolve()`` on every file was
    ~70 % of the time on Windows. A file that is itself a link is still resolved on its own, and a Windows
    junction is entered by its real path (as resolving each file did). Like ``Path.rglob('*')``, linked folders are not
    entered and folders that can't be read are skipped."""
    folder = Path(path).resolve()
    found = []
    pending = [str(folder)]
    junctions = {os.path.normcase(str(folder))}
    while pending:
        try:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    if entry.name.startswith(HIDDEN_PREFIXES):      # temporary files and folders of this app and its sibling
                        continue
                    try:
                        if entry.is_junction():
                            real = str(Path(entry.path).resolve())
                            if os.path.normcase(real) not in junctions:      # one that loops back is entered once
                                junctions.add(os.path.normcase(real))
                                pending.append(real)
                        elif entry.is_dir(follow_symlinks=False):
                            pending.append(entry.path)
                        elif (not entry.name.startswith('._')
                              and os.path.splitext(entry.name)[1].lower() in suffixes and entry.is_file()):
                            found.append(Path(entry.path).resolve() if entry.is_symlink() else Path(entry.path))
                    except OSError:
                        continue
        except OSError:
            continue
    found.sort(key=natural_key)
    return folder, found


def _same_file(a: Path, b: Path) -> bool:
    """For two paths that differ at most in capitals: "Maße.mp4" and "Masse.mp4" look alike that way but are two files."""
    if os.path.normcase(a) == os.path.normcase(b):
        return True
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


class Places:
    """Files (with something about each) found again by their place, also when it is written with other capitals."""

    def __init__(self, files=()):
        self._alike: dict[str, list[tuple]] = {}
        for path, value in files:
            self.add(path, value)

    def add(self, path, value=True):
        self._alike.setdefault(str(path).casefold(), []).append((path, value))

    def get(self, path):
        return next((value for other, value in self._alike.get(str(path).casefold(), ()) if _same_file(path, other)), None)

    def __contains__(self, path) -> bool:
        return self.get(path) is not None


def collect(paths, kinds=('video',)) -> tuple[list[Path], list[str]]:
    """``intake.take`` in short: the files, and what could not be used (not found, or plainly something else), as words for the user."""
    from . import intake
    taken = intake.take(paths, kinds)
    return taken.files, [*(texts.MEDIA_NOT_FOUND.format(name=Path(name).name) for name in taken.missing), *(path.name for path in taken.left_out)]


# How ffprobe says that a file holds no audio or video it can make out, and the memory address it puts before its lines.
_NOT_MEDIA = ('Invalid data found when processing input', 'moov atom not found', 'End of file')
_ADDRESS = re.compile(r'\[[^\]\n]* @ [0-9a-fA-Fx]+\]\s*')


def gone(path) -> MediaError | None:
    """What to say about a file that was moved, renamed or deleted since it was added; None while it is there."""
    return None if Path(path).is_file() else MediaError(texts.MEDIA_NOT_A_FILE.format(path=Path(path)))


def _probe(path, chapters: bool, cancel, level: str) -> tuple[dict, str]:
    """ffprobe's streams and format as JSON, and what it wrote to stderr at ``level``."""
    path = Path(path)
    if missing := gone(path):
        raise missing
    args = [proc.exe('ffprobe'), '-v', level, '-protocol_whitelist', 'file,pipe',
            '-show_format', '-show_streams']
    if chapters:
        args.append('-show_chapters')
    result = proc.run(args + ['-of', 'json', str(path)], cancel=cancel, check=False)
    startlog.note('ffprobe ready')              # its first answer after the start
    if result.returncode:
        if not path.stat().st_size:
            raise MediaError(texts.MEDIA_EMPTY.format(name=path.name))
        if any(sign in result.stderr for sign in _NOT_MEDIA):
            raise MediaError(texts.MEDIA_NOT_MEDIA.format(name=path.name))
        reason = _ADDRESS.sub('', result.stderr).strip()[-400:]
        raise MediaError(texts.MEDIA_FFPROBE_FAILED.format(name=path.name), details=reason)
    try:
        return json.loads(result.stdout or '{}'), result.stderr
    except ValueError as error:
        raise MediaError(texts.MEDIA_FFPROBE_UNREADABLE.format(name=path.name), details=str(error)) from error


def probe(path, *, chapters: bool = False, cancel=None) -> dict:
    return _probe(path, chapters, cancel, 'error')[0]


def _signature(path) -> tuple[int, ...]:
    stat = Path(path).stat()
    return stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino


@dataclass(frozen=True)
class SourceProbe:
    """A source file as ffprobe read it (``info``: as ``probe`` returns it), plus whether ffprobe only guessed the
    length from the bitrate, and the file's size, times and file ID from just before it was read.

    Made once when a file is added to Convert and reused when it is converted, but only while ``current`` says the
    file is unchanged (each program start costs ~50 ms on Windows)."""
    info: dict
    length_guessed: bool
    signature: tuple[int, ...]

    def current(self, path) -> bool:
        try:
            return _signature(path) == self.signature
        except OSError:
            return False

    def stated_length(self, stream_index: int | None = None) -> float | None:
        """See ``stated_length``: the same answer, without running ffprobe again."""
        return None if self.length_guessed else _stated(self.info, stream_index)


def probe_source(path, *, cancel=None) -> SourceProbe:
    """``probe`` with the chapters and ffprobe's warnings, so the stated length can be taken from the same run."""
    signature = _signature(path) if Path(path).is_file() else ()
    info, stderr = _probe(path, True, cancel, 'warning')
    return SourceProbe(info, _GUESSED in stderr.lower(), signature)


def audio_streams(info: dict) -> list[dict]:
    return [s for s in info.get('streams', []) if s.get('codec_type') == 'audio']


def cover_streams(info: dict) -> list[dict]:
    return [s for s in info.get('streams', []) if (s.get('disposition') or {}).get('attached_pic')]


def duration(info: dict) -> float | None:
    for value in ((info.get('format') or {}).get('duration'),
                  *(s.get('duration') for s in audio_streams(info))):
        try:
            if value is not None and float(value) > 0:
                return float(value)
        except (TypeError, ValueError):
            continue
    return None


# What ffprobe says (at -v warning) when it only guessed a file's length from its bitrate.
_GUESSED = 'estimating duration from bitrate'


def _stated(info: dict, stream_index: int | None) -> float | None:
    values = [s.get('duration') for s in info.get('streams', []) if s.get('index') == stream_index]
    values.append((info.get('format') or {}).get('duration'))
    for value in values:
        try:
            if value is not None and float(value) > 0:
                return float(value)
        except (TypeError, ValueError):
            continue
    return None


def stated_length(path, stream_index: int | None = None, cancel=None) -> float | None:
    """The length in seconds the file says it has (that audio stream's, else the whole file's).

    None when unknown, or when ffprobe only guessed it from the bitrate (raw AAC, MP3 without a
    length header): such a guess can be seconds off, so it can't prove anything is missing.
    ``SourceProbe.stated_length`` gives the same answer from a probe already made."""
    result = proc.run([proc.exe('ffprobe'), '-v', 'warning', '-protocol_whitelist', 'file,pipe',
                       '-show_entries', 'stream=index,duration:format=duration', '-of', 'json', str(path)],
                      cancel=cancel, check=False)
    if result.returncode or _GUESSED in result.stderr.lower():
        return None
    try:
        info = json.loads(result.stdout or '{}')
    except ValueError:
        return None
    return _stated(info, stream_index)


# ----- what a video file holds -----

# Subtitles made of words; all others (Blu-ray, DVD, TV) are pictures.
TEXT_SUBTITLES = frozenset('subrip srt ass ssa webvtt mov_text text microdvd subviewer subviewer1 sami realtext mpl2 '
                           'vplayer jacosub pjs stl'.split())
_HDR = {'smpte2084': 'pq', 'arib-std-b67': 'hlg'}
_SAME_RATE = 0.005          # two readings of the frame rate this close (as a share) are one steady rate
_BARE_STREAMS = 'mpegvideo', 'm4v', 'h264', 'hevc'       # ffprobe's names for pictures with no file around them
_TAIL = 10.0                # s; how much of an MPEG stream's end is read for its picture's length
_LIKELY_FPS = 1000          # above this the "rate" is only the clock the file counts in


@dataclass(frozen=True)
class VideoTrack:
    """The moving picture. ``width`` and ``height`` are what a player shows: turned, and with square pixels."""
    index: int
    codec: str
    width: int
    height: int
    coded_width: int
    coded_height: int
    rotation: int = 0               # degrees clockwise a player turns it
    square: bool = True
    fps: Fraction | None = None
    variable: bool = False
    pixels: str = ''
    bits: int = 8
    hdr: str = ''                   # 'pq', 'hlg'
    dolby_vision: bool = False
    interlaced: bool = False
    start: float = 0.0              # seconds after the clip's start
    seconds: float | None = None    # this track's own length, when the file states it

    @property
    def upright(self) -> bool:
        return self.height > self.width


@dataclass(frozen=True)
class AudioTrack:
    index: int
    codec: str
    channels: int
    rate: int
    language: str = ''
    title: str = ''
    default: bool = False
    start: float = 0.0
    seconds: float | None = None


@dataclass(frozen=True)
class SubtitleTrack:
    index: int
    codec: str
    text: bool
    language: str = ''
    title: str = ''
    default: bool = False


@dataclass(frozen=True)
class Clip:
    """A file as ffprobe read it. ``current`` says whether it is still the same file on disk."""
    path: Path
    size: int
    seconds: float | None
    container: str
    video: VideoTrack | None
    audio: tuple[AudioTrack, ...] = ()
    subtitles: tuple[SubtitleTrack, ...] = ()
    covers: tuple[int, ...] = ()
    chapters: int = 0
    tags: dict = field(default_factory=dict)
    info: dict = field(default_factory=dict, repr=False)
    signature: tuple[int, ...] = field(default=(), repr=False)

    def current(self) -> bool:
        try:
            return _signature(self.path) == self.signature
        except OSError:
            return False

    @property
    def jumps(self) -> bool:
        """Whether ffmpeg can go to a moment in it. A bare picture stream (.m2v) keeps no times: a jump lands far from
        the wanted place, so such a file is always read from its start."""
        return self.container not in _BARE_STREAMS

    @property
    def sound(self) -> AudioTrack | None:
        """The track a player starts with."""
        return next((track for track in self.audio if track.default), self.audio[0] if self.audio else None)


def read(path, *, cancel=None) -> Clip:
    """What a file holds. A second ffprobe run measures the length only when the file does not state it (screen recordings
    made in a browser, raw streams)."""
    path = Path(path)
    signature = _signature(path) if path.is_file() else ()
    info, stderr = _probe(path, True, cancel, 'warning')
    streams, about, zero = info.get('streams', []), info.get('format') or {}, clip_zero(info)
    covers = tuple(stream['index'] for stream in cover_streams(info))
    moving = [s for s in streams if s.get('codec_type') == 'video' and s['index'] not in covers and s.get('width')]
    moving.sort(key=lambda stream: not _is_default(stream))         # the default one, else the first
    video = _video_track(moving[0], zero) if moving else None
    container = about.get('format_name', '')
    audio = tuple(_audio_track(stream, zero) for stream in audio_streams(info))
    if video is None and not audio:
        raise MediaError(texts.MEDIA_NOT_MEDIA.format(name=path.name))
    seconds = None if _GUESSED in stderr.lower() else _number(about.get('duration'))
    if not seconds or seconds <= 0:
        seconds = _measure(path, video.index if video else audio[0].index, video.fps if video else None, cancel,
                           bare=container in _BARE_STREAMS)
    if video and video.seconds is not None and container == 'mpeg':
        video = replace(video, seconds=_picture_length(path, video, zero, seconds, cancel))
    return Clip(path=path, size=signature[0], seconds=seconds, container=container, video=video,
                audio=audio, subtitles=tuple(_subtitle_track(s) for s in streams if s.get('codec_type') == 'subtitle'),
                covers=covers, chapters=len(info.get('chapters', [])), tags=dict(about.get('tags') or {}), info=info,
                signature=signature)


def _picture_length(path, video: VideoTrack, zero: float, seconds: float | None, cancel) -> float:
    """An MPEG program stream (.mpg, DVD) does not state its picture's length: ffprobe guesses it from the end of the
    file and can come out some pictures short. The last pictures stored say it."""
    end = zero + (seconds or 0.0)
    found = packets(path, video.index, around=(end - _TAIL if end - zero > _TAIL else None, end + 60), cancel=cancel)
    last = max((packet.time + packet.seconds for packet in found if packet.time is not None), default=0.0)
    # Times that jump (pieces of a DVD put together) say nothing about the length: then the guess stays.
    return last - video.start if video.seconds < last - video.start <= (seconds or 0.0) + 1 else video.seconds


def clip_zero(info: dict) -> float:
    """The file's own time at the clip's start (recordings from TV rarely start counting at 0)."""
    return _number((info.get('format') or {}).get('start_time')) or 0.0


def _number(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _fraction(value) -> Fraction | None:
    """'30000/1001' or '8:9' as a number; None for ffprobe's '0/0', '0:1' and 'N/A'."""
    try:
        found = Fraction(str(value).replace(':', '/'))
    except (ValueError, ZeroDivisionError):
        return None
    return found if found > 0 else None


def _is_default(stream: dict) -> bool:
    return bool((stream.get('disposition') or {}).get('default'))


def _track_seconds(stream: dict) -> float | None:
    """MP4 states a track's length; Matroska keeps a tag ("00:01:02.500000000") with the moment the track ends."""
    seconds = _number(stream.get('duration'))
    if seconds is None:
        tag = next((v for k, v in (stream.get('tags') or {}).items() if k.upper().split('-')[0] == 'DURATION'), '')
        found = re.fullmatch(r'(\d+):(\d\d):(\d\d(?:\.\d+)?)', str(tag).strip())
        if found:
            seconds = int(found[1]) * 3600 + int(found[2]) * 60 + float(found[3]) - (_number(stream.get('start_time')) or 0.0)
    return seconds if seconds and seconds > 0 else None


def _starts(stream: dict, zero: float) -> float:
    start = _number(stream.get('start_time'))
    return 0.0 if start is None else round(start - zero, 6)


def _frame_rate(stream: dict) -> tuple[Fraction | None, bool]:
    """The frame rate, and whether it varies: then it is the average."""
    average, steady = _fraction(stream.get('avg_frame_rate')), _fraction(stream.get('r_frame_rate'))
    if steady is not None and steady > _LIKELY_FPS:
        steady = None
    if average is None or average > _LIKELY_FPS:
        return steady, False
    if steady is None:
        return average, True
    if abs(steady - average) <= average * Fraction(_SAME_RATE):
        return steady, False
    # Interlaced pictures are often counted in half pictures: twice the rate, and just as steady.
    return average, abs(steady - 2 * average) > average * Fraction(_SAME_RATE)


def _video_track(stream: dict, zero: float) -> VideoTrack:
    coded_width, coded_height = int(stream['width']), int(stream['height'])
    width, height, rotation, dolby_vision = coded_width, coded_height, 0, False
    for side in stream.get('side_data_list') or ():
        kind = side.get('side_data_type', '')
        if 'rotation' in side:
            rotation = round(-float(side['rotation']) / 90) * 90 % 360       # ffprobe counts the other way round
        elif kind == 'DOVI configuration record':
            dolby_vision = True
        elif kind == 'Frame Cropping':
            width -= int(side.get('crop_left', 0)) + int(side.get('crop_right', 0))
            height -= int(side.get('crop_top', 0)) + int(side.get('crop_bottom', 0))
    shape = _fraction(stream.get('sample_aspect_ratio')) or Fraction(1)
    width = max(1, round(width * shape))
    if rotation % 180:
        width, height = height, width
    fps, variable = _frame_rate(stream)
    pixels = stream.get('pix_fmt') or ''
    depth = re.search(r'(9|10|12|14|16)(?:le|be)$', pixels)
    return VideoTrack(index=stream['index'], codec=stream.get('codec_name') or '', width=width, height=height,
                      coded_width=coded_width, coded_height=coded_height, rotation=rotation, square=shape == 1, fps=fps,
                      variable=variable, pixels=pixels, bits=int(depth[1]) if depth else 8,
                      hdr=_HDR.get(stream.get('color_transfer'), ''), dolby_vision=dolby_vision,
                      interlaced=stream.get('field_order') in ('tt', 'bb', 'tb', 'bt'), start=_starts(stream, zero),
                      seconds=_track_seconds(stream))


def _audio_track(stream: dict, zero: float) -> AudioTrack:
    tags = stream.get('tags') or {}
    return AudioTrack(index=stream['index'], codec=stream.get('codec_name') or '', channels=int(stream.get('channels') or 0),
                      rate=int(stream.get('sample_rate') or 0), language=_language(tags), title=tags.get('title', ''),
                      default=_is_default(stream), start=_starts(stream, zero), seconds=_track_seconds(stream))


def _subtitle_track(stream: dict) -> SubtitleTrack:
    tags, codec = stream.get('tags') or {}, stream.get('codec_name') or ''
    return SubtitleTrack(index=stream['index'], codec=codec, text=codec in TEXT_SUBTITLES, language=_language(tags),
                         title=tags.get('title', ''), default=_is_default(stream))


def _language(tags: dict) -> str:
    language = tags.get('language', '')
    return '' if language == 'und' else language


# ----- packets: the stored pieces of a track, nothing decoded -----

@dataclass(frozen=True)
class Packet:
    time: float | None      # when it is shown, in seconds from the clip's start
    seconds: float          # how long (0: not stated)
    key: bool               # a decoder can start here
    hidden: bool            # the file says not to show it
    decoded: float | None = None        # when a player needs it: earlier than ``time`` where pictures are out of order


def packets(path, index: int, *, around: tuple[float | None, float] | None = None, cancel=None) -> list[Packet]:
    """A track's packets in the order they are stored. ``around``: only those from the key frame before the first moment
    to about the second one (as the file counts: ``clip_zero`` added). None for the first: from the beginning (a jump to a
    recording's first moment would land after it)."""
    path = Path(path)
    args = [proc.exe('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe', '-fflags', '+genpts',
            '-select_streams', str(index)]
    if around is not None:
        begin = '' if around[0] is None else f'{around[0]:.6f}'
        args += ['-read_intervals', f'{begin}%{around[1]:.6f}']
    result = proc.run([*args, '-show_entries', 'packet=pts_time,dts_time,duration_time,flags:format=start_time', '-of',
                       'compact=nk=0', str(path)], cancel=cancel, check=False)
    rows = [dict(part.split('=', 1) for part in line.split('|')[1:] if '=' in part)
            for line in result.stdout.splitlines()]
    zero = next((_number(row['start_time']) for row in rows if 'start_time' in row), None) or 0.0
    found = []
    for row in rows:
        if 'flags' in row:
            time, decoded = (None if value is None else round(value - zero, 6)
                             for value in (_number(row.get('pts_time')), _number(row.get('dts_time'))))
            found.append(Packet(time, _number(row.get('duration_time')) or 0.0, 'K' in row['flags'], 'D' in row['flags'], decoded))
    if result.returncode and not found:
        raise MediaError(texts.MEDIA_NOT_MEDIA.format(name=path.name))
    return found


def keyframes(path, index: int, *, cancel=None) -> list[float]:
    """Where a lossless cut can start: the shown key frames, in seconds from the clip's start as players show it."""
    return sorted({packet.time for packet in packets(path, index, cancel=cancel)
                   if packet.key and not packet.hidden and packet.time is not None and packet.time >= 0})


def _measure(path, index: int, fps: Fraction | None, cancel, *, bare: bool = False) -> float | None:
    found = packets(path, index, cancel=cancel)
    if bare and fps:            # its times are only made up, and begin a picture late
        return float(len(found) / fps)
    ends = [packet.time + packet.seconds for packet in found if packet.time is not None]
    if len(ends) < len(found) / 2:                  # a raw stream has no times: count the pictures
        return float(len(found) / fps) if fps and found else None
    return max(ends, default=0.0) or None


def stream_hashes(path, *, cancel=None) -> dict[int, str]:
    """SHA-256 of every track's stored data by the track's number. Two equal ones hold the same picture or sound."""
    path = Path(path)
    result = proc.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', str(path),
                       '-map', '0', '-copy_unknown', '-c', 'copy', '-f', 'streamhash', '-hash', 'sha256', '-'],
                      cancel=cancel, check=False)
    if result.returncode:
        raise MediaError(texts.MEDIA_NOT_MEDIA.format(name=path.name))
    # "0,v,SHA256=1302aa..." up to ffmpeg 8, "0,      307200, 1302aa..." from 9 on; behind that one there can be more: ", S=1,       36,
    # a17e3a..." is what is noted beside the picture, such as its turn
    found = re.findall(r'^\s*(\d+)\s*,.*?\b([0-9a-fA-F]{64})\b', result.stdout, re.MULTILINE)
    return {int(number): value.lower() for number, value in found}
