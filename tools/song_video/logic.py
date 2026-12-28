"""What a song's video is made of: its pictures, its part, its shape, and the command that makes it. No Qt, nothing is run here."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from core import media
from core.encode import limits
from core.encode.run import source
from core.encode.tracks import encoder

from . import texts

FPS = 30
SHAPES = {'9:16': (1080, 1920), '4:5': (1080, 1350), '1:1': (1080, 1080), '16:9': (1920, 1080)}
BLUR, FILL, PLAIN = FITS = ('blur', 'fill', 'plain')
FADES = (0, 1, 2, 3, 5, 10)             # seconds
COLOURS = ('black', 'white')           # behind the picture; any other one is written as its number
DEFAULTS = {'shape': '9:16', 'fit': BLUR, 'colour': 'black', 'fade_in': 0, 'fade_out': 0}
SHORTEST = 1.0                          # seconds of a part
SOUND_KBPS = 320
_PICTURE_KBPS = 1500                    # more than a picture that stands still ever took
PICTURE_NAME = 'picture{number:05d}.png'
RESULT = 'result.mp4'


def usable(saved: dict) -> dict:
    """The remembered choices; anything this version does not know becomes the usual one."""
    known = {'shape': SHAPES, 'fit': FITS, 'fade_in': FADES, 'fade_out': FADES}
    choice = {key: saved.get(key) if saved.get(key) in tuple(options) else DEFAULTS[key] for key, options in known.items()}
    colour = saved.get('colour')
    known = isinstance(colour, str) and (colour in COLOURS or re.fullmatch('#[0-9a-f]{6}', colour))
    choice['colour'] = colour if known else DEFAULTS['colour']
    return choice


@dataclass(frozen=True)
class Look:
    """How a picture is put into the video's shape."""
    shape: str = DEFAULTS['shape']
    fit: str = DEFAULTS['fit']
    colour: str = DEFAULTS['colour']

    @property
    def size(self) -> tuple[int, int]:
        return SHAPES[self.shape]


@dataclass(frozen=True)
class Source:
    """A picture: a file, or the cover inside a song (``cover``: which stream of it)."""
    path: Path
    cover: int | None = None


@dataclass
class Song:
    """One line of the list. ``clip`` and ``peaks`` are there once the file was read; ``clip.seconds`` is measured then."""
    path: Path
    clip: media.Clip | None = None
    peaks: tuple[float, ...] = ()
    cover: Source | None = None
    pictures: list[Source] = field(default_factory=list)
    start: float = 0.0
    end: float = 0.0
    fade_in: int = 0
    fade_out: int = 0
    notes: tuple[str, ...] = ()

    @property
    def seconds(self) -> float:
        return self.clip.seconds if self.clip else 0.0

    @property
    def whole(self) -> bool:
        return self.start <= 0 and self.end >= self.seconds

    @property
    def used(self) -> list[Source]:
        """Its own pictures, else the cover, else none."""
        return list(self.pictures) or ([self.cover] if self.cover else [])

    def mark(self, *, start: float | None = None, end: float | None = None):
        """Move one side of the part. The other side gives way when they meet."""
        least = min(SHORTEST, self.seconds)
        if start is not None:
            self.start = min(max(0.0, start), self.seconds - least)
            if self.end < self.start + least:
                self.end = self.seconds
        if end is not None:
            self.end = max(min(self.seconds, end), least)
            if self.start > self.end - least:
                self.start = 0.0

    def push(self, side: str, seconds: float):
        """While dragging: this side stops before it meets the other."""
        least = min(SHORTEST, self.seconds)
        if side == 'start':
            self.start = min(max(0.0, seconds), self.end - least)
        else:
            self.end = max(min(self.seconds, seconds), self.start + least)

    def mark_whole(self):
        self.start, self.end = 0.0, self.seconds

    def picture_at(self, seconds: float) -> int:
        """Which picture is seen at this moment of the song."""
        count = len(self.used)
        if not count:
            return 0
        share = (seconds - self.start) / max(0.001, self.end - self.start)
        return min(count - 1, max(0, math.floor(share * count + 1e-9)))

    def loudness_at(self, seconds: float) -> float:
        """0 to 1: what the fades leave of the sound at this moment, for listening to the part."""
        level = 1.0
        if self.start <= seconds <= self.end:
            begin, end = fades(self.end - self.start, self.fade_in, self.fade_out)
            if begin:
                level = min(level, (seconds - self.start) / begin)
            if end:
                level = min(level, (self.end - seconds) / end)
        return max(0.0, level)

    def order(self, look: Look) -> Order:
        return Order(self.clip, tuple(self.used), look, self.start, self.end, self.fade_in, self.fade_out)


@dataclass(frozen=True)
class Order:
    """One video as it was asked for."""
    clip: media.Clip
    pictures: tuple[Source, ...]
    look: Look
    start: float
    end: float
    fade_in: int = 0
    fade_out: int = 0

    @property
    def seconds(self) -> float:
        return self.end - self.start

    @property
    def frames(self) -> int:
        """Enough pictures to last as long as the sound."""
        return max(1, math.ceil(self.seconds * FPS - 0.01))

    @property
    def shown(self) -> tuple[Source, ...]:
        """More pictures than there are moments to show them: the last ones stay out."""
        return self.pictures[:self.frames]

    @property
    def bytes(self) -> int:
        return round(self.seconds * (SOUND_KBPS + _PICTURE_KBPS) * 125) + 6_000_000 * len(self.shown)

    @property
    def name(self) -> str:
        return f'{Path(self.clip.path).stem} {self.look.shape.replace(":", "x")}'


def fades(seconds: float, begin: float, end: float) -> tuple[float, float]:
    """Both fades, shortened alike when the part is too short for them."""
    room = min(1.0, seconds / (begin + end)) if begin + end else 1.0
    return begin * room, end * room


def sound_filter(order: Order) -> str:
    """The part, on the dot whatever the file says about its times, with its fades, in stereo."""
    begin, end = fades(order.seconds, order.fade_in, order.fade_out)
    steps = ['aresample=async=1:first_pts=0', f'atrim=start={order.start:.6f}:end={order.end:.6f}', f'asetpts=PTS-{order.start:.6f}/TB']
    if begin:
        steps.append(f'afade=t=in:st=0:d={begin:.6f}')
    if end:
        steps.append(f'afade=t=out:st={order.seconds - end:.6f}:d={end:.6f}')
    if order.clip.sound.channels == 1:
        steps.append('pan=stereo|c0=c0|c1=c0')          # (ffmpeg's own way makes it quieter)
    steps.append(f'aformat=sample_rates={sound_rate(order.clip.sound.rate)}:channel_layouts=stereo')
    return ','.join(steps)


def sound_rate(rate: int) -> int:
    """Kept as it is where every site and phone takes it; the rest becomes 48 kHz."""
    return rate if rate in (44100, 48000) else 48000


def picture_filter(order: Order) -> str:
    """Each finished picture is read once and stands for its share."""
    colours = 'bt709:color_primaries=bt709:color_trc=bt709:range=tv'
    return (f'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_inp,format=yuv420p,settb=1/{FPS},'
            f'setpts=floor(N*{order.frames}/{len(order.shown)}),fps={FPS}:start_time=0,tpad=stop_mode=clone:stop=-1,'
            f'trim=end_frame={order.frames},setsar=1,setparams=colorspace={colours}')


_KEPT = 'title', 'artist', 'album'


def names(clip: media.Clip) -> list[str]:
    """The song's title, artist and album, for the video. Everything else that a file tells stays out."""
    streams = [stream.get('tags') or {} for stream in clip.info.get('streams', []) if stream.get('index') == clip.sound.index]
    told = {}
    for tags in (*streams, clip.tags):              # (Ogg files keep them with the sound)
        told.update({key.lower(): str(value).strip()[:500] for key, value in tags.items()})
    return [part for key in _KEPT if told.get(key) for part in ('-metadata', f'{key}={told[key]}')]


def command(order: Order) -> list[str]:
    """ffmpeg's arguments, for the workspace that holds the finished pictures. The sound is encoded here, once."""
    return ['-f', 'image2', '-framerate', str(FPS), '-start_number', '0', '-i', 'picture%05d.png', *source(order.clip.path),
            '-filter_complex', f'[0:v]{picture_filter(order)}[v];[1:{order.clip.sound.index}]{sound_filter(order)}[a]',
            '-map', '[v]', '-map', '[a]', '-map_metadata', '-1', '-map_chapters', '-1', *names(order.clip),
            # (for a picture that stands still, slower presets make larger files and look the same)
            '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'veryfast', '-tune', 'stillimage', '-crf', '18',
            '-maxrate', '20M', '-bufsize', '25M', '-g', str(2 * FPS),
            *encoder('aac', 2, SOUND_KBPS), '-movflags', '+faststart', RESULT]


# ----- what the page says -----

def hint(seconds: float, shape: str) -> str:
    """Where a video this long does well. Never a reason not to make it."""
    wide = SHAPES[shape][0] > SHAPES[shape][1]
    if seconds > min(limits.REELS_SHOWN_TO_ALL_SECONDS, limits.SHORTS_SECONDS):
        return texts.HINT_LONG_WIDE if wide else texts.HINT_LONG
    if seconds > limits.STORY_SECONDS:
        return texts.HINT_MIDDLE_WIDE if wide else texts.HINT_MIDDLE
    return texts.HINT_SHORT_WIDE if wide else texts.HINT_SHORT


def ticks(seconds: float, width: float, apart: float = 90) -> list[float]:
    """The times written over the strip."""
    steps = (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600)
    step = next((step for step in steps if width * step / max(seconds, 0.001) >= apart), steps[-1])
    return [number * step for number in range(int(seconds // step) + 1)]
