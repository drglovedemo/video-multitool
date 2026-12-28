"""What Adjust does to a video: the choices, the sizes that follow from them and the ffmpeg filters. No Qt.

The order is always: turn (the file's own rotation is already applied by ffmpeg), mirror, crop, resize. A crop is kept in the
pixels of the picture as it is seen, after turning and mirroring. The preview and the saved file are built from the same filters.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from core.encode import picture, tracks
from core.encode.engine import known_deep
from core.encode.settings import FORMATS
from core.media import Clip

FOLDER = 'Adjusted'
TURNS = (0, 90, 180, 270)               # clockwise
SPEEDS = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0)
# Short side at most, in pixels; 0: as it is. A smaller video is never made bigger.
SIZES = (0, 2160, 1440, 1080, 720, 480, 360)
# Width : height of a crop; None: any shape.
SHAPES = {'free': None, '1:1': (1, 1), '16:9': (16, 9), '9:16': (9, 16), '4:3': (4, 3), '3:4': (3, 4), '4:5': (4, 5)}
SOUNDS = ('keep', 'volume', 'level', 'music', 'mute', 'replace')
WITH_FILE = ('music', 'replace')         # these need a sound file
VOLUME_RANGE = (10, 400)                # percent
SMALLEST = 16                           # px: the smallest side of a crop
LOUDNESS, TRUE_PEAK, RANGE = -16.0, -1.5, 11.0          # what "even out" aims at (LUFS, dBTP, LU)
# Music under the video's own sound. Its place on the slider (0 to 100) is heard as even steps; the middle is well under a voice.
MUSIC_START = 50
_MUSIC_UNDER = -12.0            # dB: the music in the middle of the slider, compared with the video's own sound
_MUSIC_STEP = 0.36              # dB for each place of the slider: from 30 under to 6 over
_MUSIC_STEP_ALONE = 0.12        # ... above the middle, when there is no own sound to be louder than
_NOTHING_HEARD = -50.0          # LUFS: a sound track this quiet is as good as none
_MOST_GAIN = 20.0               # dB
FADE = 3.0                      # s: the music's end
_PEAK_LIMIT = 0.89              # -1 dB: room for what packing the sound adds
_CROWDED = -5.5                 # LUFS: about where the limit above holds a sum of two loud sounds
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
    mirror: bool = False                # left and right change places, after turning
    crop: Crop | None = None
    short_side: int = 0                 # one of SIZES
    speed: float = 1.0
    sound: str = 'keep'                 # one of SOUNDS
    volume: int = 100                   # percent; used with 'volume'
    new_sound: Path | None = None       # used with 'replace' and 'music'
    music: int = MUSIC_START            # how loud the music is, 0 to 100; used with 'music'
    anew: bool = False                  # make the picture anew, also where a mark in the file would turn it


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


def mirror_crop(crop: Crop, size: tuple[int, int]) -> Crop:
    """The same content after left and right have changed places."""
    return Crop(size[0] - crop.x - crop.width, crop.y, crop.width, crop.height)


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
    if not picture_changed(clip, choices) and not choices.anew:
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
    return _more_than_turned(clip, choices) or bool(choices.turn % 360) and not marked(clip, choices)


def copied(clip: Clip, choices: Choices) -> bool:
    """The picture goes into the new file as it is: a matter of seconds, and hardly any work for the computer."""
    return not picture_changed(clip, choices) and clip.path.suffix.lower().lstrip('.') in (file_format(clip.path), 'm4v')


def _more_than_turned(clip: Clip, choices: Choices) -> bool:
    return bool(choices.mirror or real_crop(clip, choices) or resized(clip, choices) or choices.speed != 1)


def can_be_marked(clip: Clip, choices: Choices) -> bool:
    """Only the turn changes the picture, and the file can hold it as a mark that players follow: the picture is then copied. Only MP4
    and MOV have a mark every usual player knows; one that also mirrors (some selfie cameras) cannot be changed to another turn."""
    kind = _FORMATS.get(clip.path.suffix.lower())
    return (bool(choices.turn % 360) and not _more_than_turned(clip, choices) and kind in ('mp4', 'mov')
            and tracks.shows(kind, clip.video.codec) and _plainly_turned(clip))


def marked(clip: Clip, choices: Choices) -> bool:
    return not choices.anew and can_be_marked(clip, choices)


def mark(clip: Clip, choices: Choices) -> int:
    """What the file has to say: its own turn and the new one, as ffmpeg counts (against the clock, -180 to 180)."""
    ahead = (clip.video.rotation + choices.turn) % 360
    return 360 - ahead if ahead > 180 else -ahead


def _plainly_turned(clip: Clip) -> bool:
    """The file's own mark is none or a plain quarter turn, not a mirror or a slant."""
    stream = next(one for one in clip.info['streams'] if one['index'] == clip.video.index)
    for side in stream.get('side_data_list') or ():
        if 'displaymatrix' not in side:
            continue
        rows = [[int(part) for part in line.split(':')[1].split()] for line in side['displaymatrix'].splitlines() if ':' in line]
        (a, b, *_), (c, d, *_) = rows[:2]
        if a * d - b * c <= 0 or a and b:
            return False
    return True


def codec(clip: Clip) -> str:
    """The kind of picture to make: H.265 stays H.265 (it keeps HDR), WebM gets its own, all else plays everywhere."""
    first = FORMATS[file_format(clip.path)][0]
    return 'hevc' if first == 'h264' and clip.video.codec == 'hevc' else first


def deep(clip: Clip) -> bool:
    """More than 8 bits for each colour are kept. H.264 with them does not play widely."""
    return clip.video.bits > 8 and codec(clip) != 'h264' and known_deep(codec(clip))


def keeps_hdr(clip: Clip, choices: Choices) -> bool:
    return deep(clip) or not picture_changed(clip, choices)


def sound_changed(clip: Clip, choices: Choices) -> bool:
    if choices.sound in WITH_FILE:
        return choices.new_sound is not None
    if not clip.audio:
        return False
    if choices.sound == 'volume':
        return choices.volume != 100
    return choices.sound in ('level', 'mute')


def anything_to_do(clip: Clip, choices: Choices) -> bool:
    if waits_for_file(choices):
        return False
    return bool(choices.turn % 360) or picture_changed(clip, choices) or sound_changed(clip, choices)


def waits_for_file(choices: Choices) -> bool:
    return choices.sound in WITH_FILE and choices.new_sound is None


def file_format(path) -> str:
    """The kind of file to make: the source's where it can be, else MP4."""
    return _FORMATS.get(Path(path).suffix.lower(), 'mp4')


def result_seconds(seconds: float | None, choices: Choices) -> float | None:
    return None if seconds is None else seconds / choices.speed


def picture_filters(clip: Clip, choices: Choices, *, crop: bool = True) -> tuple[str, ...]:
    """Turn, mirror and crop, as ffmpeg filters on the upright picture with square pixels."""
    chain = {90: ['transpose=clock'], 180: ['hflip', 'vflip'], 270: ['transpose=cclock']}.get(choices.turn % 360, [])
    if choices.mirror:
        chain.append('hflip')
    cut = real_crop(clip, choices) if crop else None
    if cut is not None:
        chain.append(f'crop={cut.width}:{cut.height}:{cut.x}:{cut.y}:exact=1')
    return tuple(chain)


def video_chain(clip: Clip, choices: Choices, colours: picture.Colours) -> str:
    """The whole video filter chain of the saved file."""
    video = clip.video
    extra = picture_filters(clip, choices)
    look = picture.Look(result_size(clip, choices), picture.steady_rate(video), 'yuv420p10le' if deep(clip) else 'yuv420p', colours)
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


def made_louder(gain: float) -> list[str]:
    return [f'volume={gain:.6f}', f'alimiter=limit={_PEAK_LIMIT}:level=0']


def loudness_measure() -> str:
    return f'loudnorm=I={LOUDNESS}:TP={TRUE_PEAK}:LRA={RANGE}:print_format=json'


def loudness_apply(measured: dict) -> str:
    """The second step of evening out, with what was measured, so the whole track is changed by one even amount where
    that is possible."""
    spread = min(50.0, max(RANGE, float(measured['input_lra'])))
    return (f'loudnorm=I={LOUDNESS}:TP={TRUE_PEAK}:LRA={spread:g}:measured_I={measured["input_i"]}:'
            f'measured_TP={measured["input_tp"]}:measured_LRA={measured["input_lra"]}:'
            f'measured_thresh={measured["input_thresh"]}:offset={measured["target_offset"]}:linear=true,aresample=48000')


@dataclass(frozen=True)
class Balance:
    """How loud the two sounds are, in LUFS. None: there is none, or it is silent."""
    own: float | None = None
    music: float | None = None


def music_gain(balance: Balance, place: int) -> float:
    """How much louder or quieter the music is made (1: as it is) for a place of the slider."""
    if balance.own is not None and balance.own > _NOTHING_HEARD:
        wanted = balance.own + _MUSIC_UNDER + (place - MUSIC_START) * _MUSIC_STEP
    else:
        wanted = LOUDNESS + (place - MUSIC_START) * (_MUSIC_STEP if place < MUSIC_START else _MUSIC_STEP_ALONE)
    change = 0.0 if balance.music is None else wanted - balance.music
    return 10 ** (min(_MOST_GAIN, change) / 20)


def played_gain(balance: Balance, song_channels: int | None) -> float | None:
    """A player can only make a sound quieter, and plays one channel 3 dB too quietly. A song for which that matters is played from a copy
    in two channels that is this much louder. None: the song itself will do."""
    most = music_gain(balance, 100)
    return max(1.0, most) if balance.music is not None and (most > 1 or song_channels == 1) else None


def played_volumes(balance: Balance, played: float | None, own_channels: int | None, place: int) -> tuple[float, float]:
    """How loud the page's two players are set (0 to 1), for the video's sound and for the music, so that they sound like the saved
    file. ``played``: how loud the song or its copy is, in LUFS."""
    gain = music_gain(balance, place)
    parts = [level for level in (balance.own, None if balance.music is None else balance.music + 20 * math.log10(gain)) if level is not None]
    own = music = 1.0
    if parts:
        both = 10 * math.log10(sum(10 ** (level / 10) for level in parts))
        held = -5 * math.log10(10 ** (-both / 5) + 10 ** (-_CROWDED / 5))        # the file's limit makes a loud sum quieter
        own = music = 10 ** ((held - both) / 20)
    if balance.music is not None and played is not None:
        music *= gain * 10 ** ((balance.music - played) / 20)
    if own_channels == 1:
        own *= math.sqrt(2)                     # see ``played_gain``
    most = max(1.0, own, music)
    return own / most, music / most


def fade_seconds(length: float) -> float:
    return min(FADE, length / 4)


def faded(at: float, length: float) -> float:
    """How much of the music is left at this moment of the result: 1, and less and less at the end."""
    return min(1.0, max(0.0, (length - at) / (fade_seconds(length) or 1.0)))


def both_sides(channels: int | None) -> tuple[str, ...]:
    """One channel becomes two that are as loud (ffmpeg itself would make them 3 dB quieter)."""
    return ('pan=stereo|c0=c0|c1=c0',) if channels == 1 else ()


def mix(own: list[tuple[int, int | None]], music: tuple[int, int | None], count: int, choices: Choices, gain: float, length: float) -> str:
    """The filters that put the music (a stream of the second file) under each of the video's sound tracks ``own``, as
    [mixed0], [mixed1]...; both as (number, channels). It is repeated by the reader, faded out at the end, and held below the top so that the
    sum never crackles."""
    form = f'aformat=sample_rates=48000:sample_fmts=fltp:channel_layouts={ {8: "7.1", 6: "5.1"}.get(count, "stereo")}'
    fade = fade_seconds(length)
    limit = f'alimiter=limit={_PEAK_LIMIT}:level=0'
    song = (','.join([f'[1:{music[0]}]aresample=async=1:first_pts=0', *both_sides(music[1]), form, f'volume={gain:.6f}'])
            + f',atrim=end={length:.6f},afade=t=out:st={length - fade:.6f}:d={fade:.6f}')
    if not own:
        return f'{song},apad,atrim=end={length:.6f},{limit}[mixed0]'
    parts = [song + (f',asplit={len(own)}' if len(own) > 1 else '') + ''.join(f'[music{number}]' for number in range(len(own)))]
    for number, (track, channels) in enumerate(own):
        parts.append(','.join([f'[0:{track}]aresample=async=1:first_pts=0', *both_sides(channels), *tempo_filters(choices.speed), form, 'apad',
                               f'atrim=end={length:.6f}[own{number}]']))
        parts.append(f'[own{number}][music{number}]amix=inputs=2:duration=first:normalize=0,{limit}[mixed{number}]')
    return ';'.join(parts)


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
