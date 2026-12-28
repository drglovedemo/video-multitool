"""Deciding how clips become one video: copied as they are, or converted to one shape first. ``decide`` starts no program."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from fractions import Fraction

from core import media, proc
from core.encode import picture
from core.encode.tracks import has_place
from core.errors import MediaError, MultitoolError

from . import texts

COPY, SOUND, CONVERT = 'copy', 'sound', 'convert'       # all copied; only the sound is made anew; both are made anew
MOST_FPS = 60
STICKS_OUT = 0.05           # s; sound that goes on this much longer than the picture is only how sound is stored
EARLY = 0.03                # s of missing sound that a copy may have in all, for players that do not look at the stored times
_BEGINNING = 1.0            # s looked at to see how a clip begins, and how its sound ends
_ROUNDED = 0.0021           # s two times may be off that are stored in whole milliseconds
_NEARLY = 0.005             # frame rates this close (as a share) are one
_SAME_TO_THE_EYE = Fraction(1, 40)       # a change of the frame rate this small (as a share) is not worth a word
_ALSO_USUAL = (Fraction(24000, 1001), Fraction(30000, 1001), Fraction(60000, 1001))
_FILLS = 0.01               # a picture this close to the shape (as a share) fills it: no black lines of a few pixels
_LAYOUTS = {1: 'mono', 2: 'stereo', 6: '5.1', 8: '7.1'}
_STORED = ('codec_name', 'codec_tag_string', 'profile', 'level', 'width', 'height', 'sample_aspect_ratio', 'pix_fmt', 'field_order',
           'color_range', 'color_space', 'color_transfer', 'color_primaries', 'chroma_location', 'extradata_hash')
_HEARD = ('codec_name', 'profile', 'sample_rate', 'channels', 'channel_layout', 'sample_fmt', 'extradata_hash')
_SCREEN = ('Mastering display metadata', 'Content light level metadata')


class ClipProblem(MultitoolError):
    """One clip stopped the whole. ``number``: which one, from 0; ``at``: where in it, in seconds, or None."""
    names_files = True

    def __init__(self, number: int, reason, at: float | None = None):
        super().__init__(str(reason), details=getattr(reason, 'details', ''))
        self.number, self.at = number, at


@dataclass(frozen=True)
class Look:
    """A clip, and what has to be the same in two files so that one can go on where the other ends."""
    clip: media.Clip
    pictures: tuple
    sounds: tuple
    clean: bool = True              # it begins with a picture a player can start with, and hides none
    leads: tuple[float, ...] = ()   # for each sound track: s stored before the clip's start (how AAC begins); never heard
    tails: tuple[tuple, ...] = ()   # for each sound track: (start, end) of its last stored pieces, in s from the clip's start

    @property
    def begins(self) -> float:
        """Where it begins in its file: with its first picture. Sound from a moment before it (how some files store it) is not used."""
        start = self.clip.video.start
        return start if 0 < start <= STICKS_OUT else 0.0

    @property
    def shown(self) -> float:
        """How long it has a picture."""
        video = self.clip.video
        return ((self.clip.seconds or 0.0) if video.seconds is None else video.start + video.seconds) - self.begins

    @property
    def seconds(self) -> float:
        """How long it is in the joined video: its picture, or its sound where that really goes on longer."""
        # What a file states about its sound's length can be wrong (TS): what is stored counts.
        ends = [tail[-1][1] for tail in self.tails if tail] or [track.start + track.seconds for track in self.clip.audio
                                                                if track.seconds is not None]
        piece = max((tail[-1][1] - tail[-1][0] for tail in self.tails if tail), default=0.0)
        heard = max(ends, default=0.0) - self.begins
        return heard if heard > self.shown + max(STICKS_OUT, piece) else self.shown


def look(path, *, cancel=None) -> Look:
    """Read a clip. MediaError when it cannot be part of a joined video."""
    clip = media.read(path, cancel=cancel)
    if clip.video is None:
        raise MediaError(texts.SOUND_ONLY)
    result = proc.run([proc.exe('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe', '-show_streams', '-show_data_hash',
                       'sha256', '-of', 'json', str(path)], cancel=cancel)
    streams = {stream['index']: stream for stream in json.loads(result.stdout)['streams']}
    zero = media.clip_zero(clip.info)
    begins = media.packets(path, clip.video.index, around=(None, zero + _BEGINNING), cancel=cancel)
    shown = [packet.time for packet in begins if packet.time is not None]
    clean = bool(shown) and begins[0].key and begins[0].time == min(shown) and not any(packet.hidden for packet in begins)
    leads, tails, seconds = [], [], clip.seconds or 0.0
    for track in clip.audio:
        first = media.packets(path, track.index, around=(None, zero + _BEGINNING), cancel=cancel)
        last = first if seconds <= _BEGINNING else media.packets(
            path, track.index, around=(zero + seconds - _BEGINNING, zero + seconds + 60), cancel=cancel)
        leads.append(-first[0].time if first and first[0].time is not None else 0.0)
        tail = _pieces(last, leads[-1], track.rate)
        if tail and track.codec == 'opus' and track.rate:
            unheard = _unheard(path, track.index, zero + max(0.0, seconds - _BEGINNING), cancel) / track.rate
            tail = (*tail[:-1], (tail[-1][0], max(tail[-1][0], tail[-1][1] - unheard)))
        tails.append(tail)
    return Look(clip, (clip.video.index, clip.video.rotation, *(streams[clip.video.index].get(name) for name in _STORED)),
                tuple((track.index, track.language, *(streams[track.index].get(name) for name in _HEARD)) for track in clip.audio),
                clean, tuple(leads), tuple(tails))


def _unheard(path, index: int, begin: float, cancel) -> int:
    """Samples at the end of the last piece that are marked not to be played (Opus). A copy keeps that mark."""
    result = proc.run([proc.exe('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe', '-select_streams', str(index),
                       '-read_intervals', f'{begin:.6f}%', '-show_entries', 'packet=pts_time:packet_side_data', '-of', 'compact=nk=0',
                       str(path)], cancel=cancel, check=False)
    rows = result.stdout.splitlines()
    found = re.search(r'discard_padding=(\d+)', rows[-1]) if rows else None
    return int(found[1]) if found else 0


def _pieces(last, lead: float, rate: int | None) -> tuple:
    """(start, end) of the last stored pieces of sound. Matroska and WebM round every time to a millisecond, which would add up from
    clip to clip: pieces of one length are counted in samples instead."""
    found = [(packet.time, packet.time + packet.seconds) for packet in last if packet.time is not None and packet.seconds]
    apart = [after[0] - one[0] for one, after in zip(found, found[1:])]
    if not rate or not apart or max(apart) - min(apart) > _ROUNDED:
        return tuple(found)
    piece = sum(apart) / len(apart)
    samples = round(piece * rate / 8) * 8
    if abs(piece * rate - samples) <= max(0.1, 1.5 * _ROUNDED / 2 / len(apart) * rate):
        piece = samples / rate
    exact = [(round((start + lead) / piece) * piece - lead, end) for start, end in found]
    return tuple((start, start + piece if abs(end - start - piece) <= _ROUNDED else end) for start, end in exact)


@dataclass(frozen=True)
class Shape:
    """What every clip is brought to."""
    size: tuple[int, int]
    fps: Fraction
    hdr: str = ''                   # 'pq', 'hlg': kept, because every clip has it; else normal colours
    sounds: int = 1                 # tracks
    channels: int = 2
    screen: bool = False            # every clip says the same about the screen its HDR was made on

    @property
    def codec(self) -> str:
        return 'hevc' if self.hdr else 'h264'

    @property
    def layout(self) -> str:
        return _LAYOUTS[self.channels]


@dataclass(frozen=True)
class Decision:
    how: str                        # COPY, SOUND, CONVERT
    shape: Shape
    why: str = ''                   # a sentence: what happens and why
    changes: tuple[str, ...] = ()   # for each clip what becomes different ('': nothing worth a word)
    notes: tuple[str, ...] = ()


def usual_size(clips) -> tuple[int, int]:
    """The biggest picture among the clips that are turned the way most of the time is."""
    upright = sum(clip.seconds or 0 for clip in clips if clip.video.upright)
    whole = sum(clip.seconds or 0 for clip in clips)
    turned = [clip.video for clip in clips if clip.video.upright == (upright > whole / 2)] or [clip.video for clip in clips]
    best = max(turned, key=lambda video: video.width * video.height)
    return picture.fitted((best.width, best.height), None)


def sizes(clips) -> list[tuple[int, int]]:
    """The sizes to offer: those the clips have, the biggest first."""
    found = {picture.fitted((clip.video.width, clip.video.height), None) for clip in clips}
    return sorted(found, key=lambda size: (-size[0] * size[1], size))


def fit(size: tuple[int, int], shape: tuple[int, int]) -> tuple[int, int]:
    """A picture of ``size`` as big as it can be inside ``shape``, in even numbers."""
    scale = min(shape[0] / size[0], shape[1] / size[1])
    made = [side * scale for side in size]
    return tuple(whole if side >= whole * (1 - _FILLS) else max(2, round(side / 2) * 2) for side, whole in zip(made, shape))


def _rate(clips) -> Fraction:
    """The highest, so that no movement is lost; at most 60, and a usual one where it is close to one (59 becomes 60)."""
    highest = max(picture.limited_rate(picture.steady_rate(clip.video), MOST_FPS) for clip in clips)
    nearest = min((24, 25, 30, 50, 60), key=lambda rate: abs(rate - highest))
    return Fraction(nearest) if highest not in _ALSO_USUAL and _close(nearest, highest) else highest


def _close(rate: Fraction, other: Fraction) -> bool:
    return abs(rate - other) <= other * _SAME_TO_THE_EYE


def _stream(clip) -> dict:
    return next(stream for stream in clip.info['streams'] if stream['index'] == clip.video.index)


def _screen(clip) -> list:
    return [side for side in _stream(clip).get('side_data_list') or () if side.get('side_data_type') in _SCREEN]


def _shape(clips, size) -> Shape:
    with_sound = [clip for clip in clips if clip.audio]
    kinds = {clip.video.hdr for clip in clips}
    hdr = kinds.pop() if len(kinds) == 1 else ''
    named = {tuple(track.language for track in clip.audio) for clip in with_sound}
    sounds = len(with_sound[0].audio) if len(named) == 1 else min(1, len(with_sound))
    counts = {track.channels for clip in with_sound for track in used_sounds(clip, sounds)}
    channels = counts.pop() if len(counts) == 1 else 2
    return Shape(size or usual_size(clips), _rate(clips), hdr, sounds, channels if channels in _LAYOUTS else 2,
                 bool(hdr) and all(_screen(clip) == _screen(clips[0]) for clip in clips))


def used_sounds(clip, sounds: int) -> tuple:
    """The tracks of a clip that go into the joined video's ``sounds`` tracks."""
    if not clip.audio or not sounds:
        return ()
    return clip.audio if sounds == len(clip.audio) and sounds > 1 else (clip.sound,)


def _same_rate(clips) -> bool:
    """A rate that varies (phones) goes on varying in a copy; steady ones have to agree."""
    rates = [clip.video.fps for clip in clips if not clip.video.variable and clip.video.fps]
    return not rates or max(rates) - min(rates) <= min(rates) * Fraction(_NEARLY)


def _differs(looks) -> str:
    """The most telling difference between the pictures, as words that end a sentence."""
    videos = [one.clip.video for one in looks]
    for text, of in ((texts.WHY_SIZE, lambda v: (v.width, v.height)), (texts.WHY_COLOURS, lambda v: v.hdr),
                     (texts.WHY_TURNED, lambda v: v.rotation), (texts.WHY_CODEC, lambda v: v.codec)):
        if len({of(video) for video in videos}) > 1:
            return text
    if not _same_rate([one.clip for one in looks]):
        return texts.WHY_RATE
    return texts.WHY_STORED


def steps(looks) -> list[float]:
    """Seconds from the beginning of each file to that of the next one in a joined copy. Every clip's first picture comes right after
    the last one of the clip before: a file that begins a moment earlier than its picture is laid that moment over the end of the
    other."""
    return [one.begins + one.seconds - after for one, after in zip(looks, [*(one.begins for one in looks[1:]), 0.0])]


def sound_ends(looks) -> tuple[list[float | None], float]:
    """Where the copied sound of each file stops (inside its last piece used, in s from the clip's start; None: not cut), and how many
    seconds of sound are missing in all at worst: so much too early it comes in a player that only plays piece after piece.

    Stored pieces cannot be cut, and the next clip's first piece is from before its start, so each clip leaves out its last ones to
    make room. What is too much or too little (half a piece) is carried on to the next clip, so it does not add up. Sound that ends
    before its picture cannot be made longer: that is what is missing, and it does add up. So is sound of the first clip that begins
    after its picture."""
    over = [min(0.0, lead) for lead in looks[0].leads] if looks[0].tails else []
    ends, missing = [], -min(over, default=0.0)
    for one, after, step in zip(looks, looks[1:], steps(looks)):
        if not one.tails or not all(one.tails):         # no times are stored: nothing to go by
            ends.append(None)
            continue
        # Where each track's sound would have to stop so that the next clip's sound follows at its time.
        wanted = [step - lead - extra for lead, extra in zip(after.leads, over)]
        last = min(one.tails[0], key=lambda piece: abs(piece[1] - wanted[0]))
        ends.append((last[0] + last[1]) / 2)
        for number, tail in enumerate(one.tails):
            used = max((end for begin, end in tail if begin < ends[-1]), default=tail[0][0])
            over[number] = used - wanted[number]
            missing = max(missing, -over[number] - (last[1] - last[0]) / 2)
    return [*ends, None], missing


def decide(looks, size: tuple[int, int] | None = None, *, may_copy: bool = True) -> Decision:
    """How these clips, in this order, become one video. ``size``: the picture's, when the user chose one.
    ``may_copy=False``: copying them was tried and did not come out right."""
    clips = [one.clip for one in looks]
    shape = _shape(clips, size)
    notes = [texts.SUBTITLES_LEFT] if any(clip.subtitles for clip in clips) else []
    notes += [texts.PLACE_LEFT] if any(has_place(clip) for clip in clips) else []
    same = len({one.pictures for one in looks}) == 1 and all(one.clean for one in looks) and _same_rate(clips)
    if same and may_copy and size in (None, usual_size(clips)):
        alike = len({one.sounds for one in looks}) == 1
        overlap = any(track.codec == 'vorbis' for clip in clips for track in clip.audio)     # no two files of it fit together exactly
        if alike and not overlap and sound_ends(looks)[1] <= EARLY:
            return Decision(COPY, shape, texts.COPIED, ('',) * len(looks), tuple(notes))
        why = texts.WHY_SOUND if not alike else texts.WHY_VORBIS if overlap else texts.WHY_SHORT
        return Decision(SOUND, shape, texts.SOUND_ANEW.format(why=why), tuple(_sound_change(clip, shape) for clip in clips),
                        tuple(notes + _sounds_left(clips, shape)))
    why = texts.WHY_NOT_COPIED if not may_copy else texts.WHY_CHOSEN if same else _differs(looks)
    changes = tuple(', '.join(filter(None, (*_picture_changes(clip, shape), _sound_change(clip, shape)))) for clip in clips)
    return Decision(CONVERT, shape, texts.CONVERTED.format(why=why), changes, tuple(notes + _sounds_left(clips, shape)))


def _picture_changes(clip, shape: Shape):
    video = clip.video
    width, height = fit((video.width, video.height), shape.size)
    if width > video.width + 2 or height > video.height + 2:
        yield texts.ENLARGED
    elif width < video.width - 2 or height < video.height - 2:
        yield texts.REDUCED
    if width < shape.size[0]:
        yield texts.BLACK_SIDES
    elif height < shape.size[1]:
        yield texts.BLACK_ABOVE
    rate = picture.steady_rate(video)
    if not _close(rate, shape.fps):
        yield texts.NEW_RATE.format(before=plain(rate), after=plain(shape.fps))
    if video.hdr and not shape.hdr:
        yield texts.NORMAL_COLOURS


def _sound_change(clip, shape: Shape) -> str:
    return texts.SILENT if shape.sounds and not clip.audio else ''


def _sounds_left(clips, shape: Shape) -> list[str]:
    return [texts.ONE_SOUND] if any(len(clip.audio) > max(1, shape.sounds) for clip in clips) else []


def plain(fps: Fraction) -> str:
    return f'{float(fps):.2f}'.rstrip('0').rstrip('.')


def unplayable(clip) -> str:
    """Why this clip cannot be converted ('' when it can)."""
    return texts.DOLBY_ONLY if picture.only_dolby_vision(_stream(clip)) else ''
