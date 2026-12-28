"""Test clips whose pictures and sounds say where they came from, and reading results back with ffmpeg alone."""
from __future__ import annotations

import array
import json
import math
import shutil
from pathlib import Path

from conftest import ffmpeg
from core import hidden, media
from core.proc import CancelToken

X264 = ('-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p')
BARS = r"geq=lum='if(mod(floor(N/pow(2,floor(X/20))),2),235,16)':cb=128:cr=128"
RATE = 8000                     # Hz of the sound read back
NAMED = {'red': (255, 0, 0), 'lime': (0, 255, 0), 'blue': (0, 0, 255), 'yellow': (255, 255, 0), 'black': (0, 0, 0)}


class Job:
    """What the work needs of a job."""

    def __init__(self):
        self.token, self.lines, self.percents = CancelToken(), [], []

    def log(self, line):
        self.lines.append(line)

    def report(self, percent):
        self.percents.append(percent)


def tone(seconds: float, *, pitch=440, level=0.5, beep=None) -> str:
    """A lavfi sine: the whole time, or only between ``beep`` = (from, to)."""
    on = f'between(t,{beep[0]},{beep[1]})*' if beep else ''
    return f"aevalsrc='{on}{level}*sin(2*PI*{pitch}*t)':d={seconds}:s=48000"


def quarters(path: Path, *, size=(320, 180), rate=25, seconds=2, sound=True, extra=()) -> media.Clip:
    """Four plain colours, so that turning and cropping show: red top left, lime top right, blue bottom left, yellow."""
    w, h = size
    half_w, half_h = w // 2, h // 2
    colours = (('red', 0, 0, half_w, half_h), ('lime', half_w, 0, w - half_w, half_h),
               ('blue', 0, half_h, half_w, h - half_h), ('yellow', half_w, half_h, w - half_w, h - half_h))
    boxes = ','.join(f'drawbox=x={x}:y={y}:w={bw}:h={bh}:color={name}:t=fill' for name, x, y, bw, bh in colours)
    sounds = ['-f', 'lavfi', '-i', tone(seconds), '-c:a', 'aac'] if sound else []
    ffmpeg('-f', 'lavfi', '-i', f'color=black:s={w}x{h}:r={rate}:d={seconds},format=rgb24,{boxes}', *sounds, *X264,
           '-g', '20', *extra, path)
    return media.read(path)


def numbered(path: Path, *, rate='30', seconds=4, filters='', sound=None, extra=()) -> media.Clip:
    """A 160×90 clip whose picture says which frame it is (eight black or white bars). ``sound``: a lavfi source."""
    sounds = ['-f', 'lavfi', '-i', sound, '-c:a', 'aac'] if sound else []
    ffmpeg('-f', 'lavfi', '-i', f'color=black:s=160x90:r={rate}:d={seconds},format=yuv420p,{BARS}{filters}', *sounds,
           *X264, '-g', '40', *extra, path)
    return media.read(path)


def facts(path: Path) -> dict:
    """ffprobe's streams, format and chapters."""
    done = hidden.run([shutil.which('ffprobe'), '-v', 'error', '-show_format', '-show_streams', '-show_chapters', '-of',
                       'json', str(path)], capture_output=True)
    return json.loads(done.stdout)


def streams(path: Path, kind: str) -> list[dict]:
    return [one for one in facts(path)['streams'] if one['codec_type'] == kind]


def pictures(path: Path) -> list[bytes]:
    """Every frame as it is shown (turned), as rgb24."""
    done = hidden.run([shutil.which('ffmpeg'), '-v', 'error', '-nostdin', '-i', str(path), '-map', '0:v:0', '-fps_mode',
                       'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
    video = media.read(path).video
    size = video.width * video.height * 3
    return [done.stdout[start:start + size] for start in range(0, len(done.stdout), size)]


def colour_at(data: bytes, size, x: float, y: float) -> str:
    """The plain colour nearest to the pixel at this share of the width and height."""
    width, height = size
    spot = (int(y * (height - 1)) * width + int(x * (width - 1))) * 3
    found = data[spot:spot + 3]
    return min(NAMED, key=lambda name: sum((a - b) ** 2 for a, b in zip(NAMED[name], found)))


def corners(data: bytes, size) -> tuple[str, str, str, str]:
    """The colours in the top left, top right, bottom left and bottom right."""
    return tuple(colour_at(data, size, x, y) for x, y in ((0.1, 0.1), (0.9, 0.1), (0.1, 0.9), (0.9, 0.9)))


def number(data: bytes, size) -> int:
    """The frame's number from its bars."""
    width, height = size
    row = height // 2
    return sum(1 << bit for bit in range(8) if data[(row * width + int(width / 8 * (bit + 0.5))) * 3 + 1] > 128)


def difference(one: bytes, other: bytes) -> float:
    """How much two pictures of one size differ, on average per colour of a pixel."""
    assert len(one) == len(other)
    return sum(abs(a - b) for a, b in zip(one[::7], other[::7])) / len(one[::7])


def samples(path: Path, track: int = 0) -> array.array:
    done = hidden.run([shutil.which('ffmpeg'), '-v', 'error', '-nostdin', '-i', str(path), '-map', f'0:a:{track}', '-ac',
                       '1', '-ar', str(RATE), '-f', 's16le', '-'], capture_output=True)
    return array.array('h', done.stdout)


def loudness(sound: array.array) -> float:
    """The root of the mean square, 0 to 1."""
    return math.sqrt(sum(value * value for value in sound) / max(1, len(sound))) / 32768


def pitch(sound: array.array, begin: float, end: float) -> float:
    """The tone's frequency between two moments, from how often it crosses zero."""
    part = sound[int(begin * RATE):int(end * RATE)]
    crossings = sum((a < 0) != (b < 0) for a, b in zip(part, part[1:]))
    return crossings / 2 / (len(part) / RATE)


def tone_level(path: Path, pitch: float, begin: float, end: float, track: int = 0) -> float:
    """How strong one tone is between two moments (its height, 0 to 1), whatever else is heard."""
    part = samples(path, track)[int(begin * RATE):int(end * RATE)]
    turn = 2 * math.pi * pitch / RATE
    real = sum(value * math.cos(turn * number) for number, value in enumerate(part))
    other = sum(value * math.sin(turn * number) for number, value in enumerate(part))
    return 2 * math.hypot(real, other) / len(part) / 32768


def heard(sound: array.array, at_least=0.05) -> tuple[float, float]:
    """When the first and the last loud moments are."""
    loud = [number for number, value in enumerate(sound) if abs(value) > at_least * 32768]
    return loud[0] / RATE, loud[-1] / RATE


def files_in(folder: Path) -> list[str]:
    """Every file under a folder, hidden ones too, as paths from it; the guard's own list of what it made left out."""
    return sorted(str(path.relative_to(folder)).replace('\\', '/') for path in folder.rglob('*')
                  if path.is_file() and not path.name.startswith('.videomultitool-manifest'))
