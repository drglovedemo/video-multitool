"""Deciding how clips become one video: copied as they are, or converted to one shape first. ``decide`` starts no program."""
from __future__ import annotations

import json
from dataclasses import dataclass
from fractions import Fraction

from core import media, proc
from core.encode import picture
from core.errors import MediaError, MultitoolError

from . import texts

COPY, SOUND, CONVERT = 'copy', 'sound', 'convert'       # all copied; only the sound is made anew; both are made anew
MOST_FPS = 60
STICKS_OUT = 0.05           # s; sound that goes on this much longer than the picture is only how sound is stored
_BEGINNING = 1.0            # s looked at to see how a clip begins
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
        super().__init__(str(reason))
        self.number, self.at = number, at


@dataclass(frozen=True)
class Look:
    """A clip, and what has to be the same in two files so that one can go on where the other ends."""
    clip: media.Clip
    pictures: tuple
    sounds: tuple
    clean: bool = True              # it begins with a picture a player can start with, and hides none
    lead: float = 0.0               # s of sound stored before the clip's start (how AAC begins); never heard
    piece: float = 0.0              # s in one stored piece of sound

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
        heard = max((track.start + track.seconds for track in self.clip.audio if track.seconds is not None), default=0.0)
        return max(self.shown, heard - self.begins) if heard - self.begins > self.shown + STICKS_OUT else self.shown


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
    lead = piece = 0.0
    for track in clip.audio:
        heard = media.packets(path, track.index, around=(None, zero + _BEGINNING), cancel=cancel)
        if heard and heard[0].time is not None:
            lead, piece = max(lead, -heard[0].time), max(piece, heard[0].seconds)
    return Look(clip, (clip.video.index, clip.video.rotation, *(streams[clip.video.index].get(name) for name in _STORED)),
                tuple((track.index, track.language, *(streams[track.index].get(name) for name in _HEARD)) for track in clip.audio),
                clean, lead, piece)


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


def decide(looks, size: tuple[int, int] | None = None, *, may_copy: bool = True) -> Decision:
    """How these clips, in any order, become one video. ``size``: the picture's, when the user chose one.
    ``may_copy=False``: copying them was tried and did not come out right."""
    clips = [one.clip for one in looks]
    shape = _shape(clips, size)
    notes = [texts.SUBTITLES_LEFT] if any(clip.subtitles for clip in clips) else []
    same = len({one.pictures for one in looks}) == 1 and all(one.clean for one in looks) and _same_rate(clips)
    if same and may_copy and size in (None, usual_size(clips)):
        if len({one.sounds for one in looks}) == 1:
            return Decision(COPY, shape, texts.COPIED, ('',) * len(looks), tuple(notes))
        return Decision(SOUND, shape, texts.SOUND_ANEW, tuple(_sound_change(clip, shape) for clip in clips),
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
