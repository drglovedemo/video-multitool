"""What Adjust does to a video: the choices, the sizes that follow from them and the ffmpeg filters. No Qt.

The order is always: turn (the file's own rotation is already applied by ffmpeg), then crop, then resize. A crop is kept in
the pixels of the picture as it is seen, after turning. The preview and the saved file are built from the same filters.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from core.encode import picture
from core.media import Clip

FOLDER = 'Adjusted'
TURNS = (0, 90, 180, 270)               # clockwise
SPEEDS = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0)
# Short side at most, in pixels; 0: as it is. A smaller video is never made bigger.
SIZES = (0, 2160, 1440, 1080, 720, 480, 360)
# Width : height of a crop; None: any shape.
SHAPES = {'free': None, '1:1': (1, 1), '16:9': (16, 9), '9:16': (9, 16), '4:3': (4, 3), '3:4': (3, 4), '4:5': (4, 5)}
SOUNDS = ('keep', 'volume', 'level', 'mute', 'replace')
VOLUME_RANGE = (10, 400)                # percent
SMALLEST = 16                           # px: the smallest side of a crop
LOUDNESS, TRUE_PEAK, RANGE = -16.0, -1.5, 11.0          # what "even out" aims at (LUFS, dBTP, LU)
_PEAK_LIMIT = 0.89              # -1 dB: room for what packing the sound adds
_FORMATS = {'.mp4': 'mp4', '.m4v': 'mp4', '.mov': 'mov', '.mkv': 'mkv', '.webm': 'webm'}


@dataclass(frozen=True)
class Crop:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Choices:
    turn: int = 0
    crop: Crop | None = None
    short_side: int = 0                 # one of SIZES
    speed: float = 1.0
    sound: str = 'keep'                 # one of SOUNDS
    volume: int = 100                   # percent; used with 'volume'
    new_sound: Path | None = None       # used with 'replace'


def turned_size(clip: Clip, turn: int) -> tuple[int, int]:
    """The picture as it is seen after turning (before any crop)."""
    size = clip.video.width, clip.video.height
    return (size[1], size[0]) if turn in (90, 270) else size


def clamp_crop(crop: Crop, size: tuple[int, int]) -> Crop:
    """Inside the picture, at least SMALLEST (where the picture is that large), in even numbers as encoders need."""
    width, height = size
    most_w, most_h = width // 2 * 2 or width, height // 2 * 2 or height
    w = max(min(SMALLEST, most_w), min(most_w, crop.width // 2 * 2))
    h = max(min(SMALLEST, most_h), min(most_h, crop.height // 2 * 2))
    x = max(0, min(width - w, crop.x)) // 2 * 2
    y = max(0, min(height - h, crop.y)) // 2 * 2
    return Crop(x, y, w, h)


def shaped_crop(size: tuple[int, int], shape: tuple[int, int] | None, share: float = 1.0) -> Crop:
    """The largest crop of this shape in the middle of the picture, ``share`` of it."""
    width, height = size
    if shape is None:
        w, h = width * min(share, 0.8), height * min(share, 0.8)
    else:
        ratio = shape[0] / shape[1]
        w = min(width, height * ratio) * share
        h = w / ratio
    w, h = max(SMALLEST, round(w)), max(SMALLEST, round(h))
    return clamp_crop(Crop((width - w) // 2, (height - h) // 2, w, h), size)


def turn_crop(crop: Crop, size: tuple[int, int], turn: int) -> Crop:
    """The same content of a picture of ``size`` after turning it ``turn`` degrees more, clockwise."""
    width, height = size
    turn %= 360
    if turn == 90:
        return Crop(height - crop.y - crop.height, crop.x, crop.height, crop.width)
    if turn == 180:
        return Crop(width - crop.x - crop.width, height - crop.y - crop.height, crop.width, crop.height)
    if turn == 270:
        return Crop(crop.y, width - crop.x - crop.width, crop.height, crop.width)
    return crop


def move_crop(crop: Crop, dx: int, dy: int, size: tuple[int, int]) -> Crop:
    return clamp_crop(Crop(crop.x + dx, crop.y + dy, crop.width, crop.height), size)


def stretch_crop(anchor: tuple[float, float], point: tuple[float, float], size: tuple[int, int],
                 shape: tuple[int, int] | None) -> Crop:
    """A crop from the corner ``anchor``, which stays, towards ``point``, inside the picture and of ``shape`` if given."""
    ax, ay = anchor
    right, down = point[0] >= ax, point[1] >= ay
    room_w, room_h = (size[0] - ax if right else ax), (size[1] - ay if down else ay)
    w, h = max(SMALLEST, abs(point[0] - ax)), max(SMALLEST, abs(point[1] - ay))
    if shape is None:
        w, h = min(w, room_w), min(h, room_h)
    else:
        ratio = shape[0] / shape[1]
        w = min(max(w, h * ratio), room_w, room_h * ratio)
        h = w / ratio
    w, h = round(w) // 2 * 2, round(h) // 2 * 2
    return clamp_crop(Crop(round(ax if right else ax - w), round(ay if down else ay - h), w, h), size)


def turned_shape(key: str) -> str:
    """The name of this crop shape after a quarter turn."""
    if key in ('off', 'free'):
        return key
    across, down = SHAPES[key]
    return next((name for name, shape in SHAPES.items() if shape == (down, across)), 'free')


def real_crop(clip: Clip, choices: Choices) -> Crop | None:
    """The crop that really cuts something off, fitted into the picture; None: the whole picture."""
    if choices.crop is None:
        return None
    size = turned_size(clip, choices.turn)
    crop = clamp_crop(choices.crop, size)
    return None if crop == Crop(0, 0, size[0] // 2 * 2 or size[0], size[1] // 2 * 2 or size[1]) else crop


def cut_size(clip: Clip, choices: Choices) -> tuple[int, int]:
    crop = real_crop(clip, choices)
    return turned_size(clip, choices.turn) if crop is None else (crop.width, crop.height)


def result_size(clip: Clip, choices: Choices) -> tuple[int, int]:
    """Width and height of the finished picture."""
    size = cut_size(clip, choices)
    if not picture_changed(clip, choices):
        return size
    box = (10 ** 6, choices.short_side) if choices.short_side else None
    return picture.fitted(size, box)


def smaller_sizes(clip: Clip, choices: Choices) -> list[int]:
    """The sizes that would make this picture smaller."""
    short = min(cut_size(clip, choices))
    return [0, *(side for side in SIZES if 0 < side < short)]


def resized(clip: Clip, choices: Choices) -> bool:
    return bool(choices.short_side) and choices.short_side < min(cut_size(clip, choices))


def picture_changed(clip: Clip, choices: Choices) -> bool:
    """Whether the picture has to be encoded again; if not, it is copied as it is."""
    return bool(choices.turn % 360 or real_crop(clip, choices) or resized(clip, choices) or choices.speed != 1)


def sound_changed(clip: Clip, choices: Choices) -> bool:
    if choices.sound == 'replace':
        return choices.new_sound is not None
    if not clip.audio:
        return False
    if choices.sound == 'volume':
        return choices.volume != 100
    return choices.sound in ('level', 'mute')


def anything_to_do(clip: Clip, choices: Choices) -> bool:
    if choices.sound == 'replace' and choices.new_sound is None:
        return False
    return picture_changed(clip, choices) or sound_changed(clip, choices)


def file_format(path) -> str:
    """The kind of file to make: the source's where it can be, else MP4."""
    return _FORMATS.get(Path(path).suffix.lower(), 'mp4')


def result_seconds(seconds: float | None, choices: Choices) -> float | None:
    return None if seconds is None else seconds / choices.speed


def picture_filters(clip: Clip, choices: Choices, *, crop: bool = True) -> tuple[str, ...]:
    """Turn and crop, as ffmpeg filters on the upright picture with square pixels."""
    chain = {90: ['transpose=clock'], 180: ['hflip', 'vflip'], 270: ['transpose=cclock']}.get(choices.turn % 360, [])
    cut = real_crop(clip, choices) if crop else None
    if cut is not None:
        chain.append(f'crop={cut.width}:{cut.height}:{cut.x}:{cut.y}:exact=1')
    return tuple(chain)


def video_chain(clip: Clip, choices: Choices, colours: picture.Colours) -> str:
    """The whole video filter chain of the saved file."""
    video = clip.video
    extra = picture_filters(clip, choices)
    look = picture.Look(result_size(clip, choices), picture.steady_rate(video), 'yuv420p', colours)
    chain = picture.filters(video, look, picture.Window(), extra, cut_size(clip, choices) if extra else None)
    # The speed changes the pictures' times; the steady frame rate is made after that.
    return chain if choices.speed == 1 else f'setpts=PTS/{choices.speed:g},{chain}'


def output_rate(clip: Clip) -> Fraction:
    return picture.steady_rate(clip.video)


# ----- sound -----

def tempo_filters(speed: float) -> list[str]:
    """Faster or slower without changing the pitch. Far from 1 in steps, which sounds better."""
    chain, left = [], float(speed)
    while left > 2.0 + 1e-9:
        chain.append('atempo=2')
        left /= 2
    while left < 0.5 - 1e-9:
        chain.append('atempo=0.5')
        left /= 0.5
    if abs(left - 1) > 1e-9:
        chain.append(f'atempo={left:g}')
    return chain


def sound_filters(choices: Choices) -> tuple[str, ...]:
    """What happens to the video's own sound, apart from evening it out (that needs measuring first)."""
    chain = tempo_filters(choices.speed)
    if choices.sound == 'volume' and choices.volume != 100:
        chain.append(f'volume={choices.volume / 100:g}')
        if choices.volume > 100:
            chain.append(f'alimiter=limit={_PEAK_LIMIT}:level=0')       # louder must not crackle
    return tuple(chain)


def loudness_measure() -> str:
    return f'loudnorm=I={LOUDNESS}:TP={TRUE_PEAK}:LRA={RANGE}:print_format=json'


def loudness_apply(measured: dict) -> str:
    """The second step of evening out, with what was measured, so the whole track is changed by one even amount where
    that is possible."""
    spread = min(50.0, max(RANGE, float(measured['input_lra'])))
    return (f'loudnorm=I={LOUDNESS}:TP={TRUE_PEAK}:LRA={spread:g}:measured_I={measured["input_i"]}:'
            f'measured_TP={measured["input_tp"]}:measured_LRA={measured["input_lra"]}:'
            f'measured_thresh={measured["input_thresh"]}:offset={measured["target_offset"]}:linear=true,aresample=48000')


# ----- chapters -----

def chapter_file(chapters: list[dict], speed: float) -> str:
    """The chapters with their times after the change of speed, in ffmpeg's own text form."""
    def escaped(text: str) -> str:
        for mark in ('\\', '=', ';', '#', '\n'):
            text = text.replace(mark, '\\' + mark)
        return text
    lines = [';FFMETADATA1']
    for chapter in chapters:
        lines += ['[CHAPTER]', 'TIMEBASE=1/1000',
                  f'START={max(0, round(float(chapter.get("start_time") or 0) / speed * 1000))}',
                  f'END={max(0, round(float(chapter.get("end_time") or 0) / speed * 1000))}']
        if title := (chapter.get('tags') or {}).get('title'):
            lines.append(f'title={escaped(title)}')
    return '\n'.join(lines) + '\n'
