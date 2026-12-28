"""Looking at finished videos: what colour each picture has, and when there is sound."""
import json
import shutil
import struct

from conftest import SECOND_COLOURS
from core import hidden

_RGB = dict(red=(255, 0, 0), lime=(0, 255, 0), blue=(0, 0, 255), yellow=(255, 255, 0), magenta=(255, 0, 255), cyan=(0, 255, 255),
            white=(255, 255, 255), gray=(128, 128, 128))


def raw(path, *args) -> bytes:
    done = hidden.run([shutil.which('ffmpeg'), '-v', 'error', '-nostdin', '-i', str(path), *map(str, args), '-'],
                      capture_output=True)
    # An open group of pictures may name one from the group before it: no picture is harmed.
    trouble = [line for line in done.stderr.splitlines() if b'mmco: unref short failure' not in line]
    assert not done.returncode and not trouble, trouble
    return done.stdout


def pictures(path) -> list[tuple[int, int, int]]:
    """The average colour of every stored picture."""
    data = raw(path, '-map', '0:v:0', '-fps_mode', 'passthrough', '-vf', 'scale=1:1:flags=area', '-pix_fmt',
               'rgb24', '-f', 'rawvideo')
    return [tuple(data[at:at + 3]) for at in range(0, len(data), 3)]


def seconds_of(path) -> list[int]:
    """For every picture of a ``make_clip`` clip, which second of the clip it is from."""
    def nearest(colour):
        return min(range(len(SECOND_COLOURS)),
                   key=lambda second: sum((a - b) ** 2 for a, b in zip(colour, _RGB[SECOND_COLOURS[second]])))
    return [nearest(colour) for colour in pictures(path)]


def loud(path, track=0) -> list[bool]:
    """Whether there is sound, for every hundredth of a second."""
    data = raw(path, '-map', f'0:a:{track}', '-af', 'aresample=async=1:first_pts=0', '-ac', 1, '-ar', 8000, '-f', 's16le')
    samples = struct.unpack(f'<{len(data) // 2}h', data)
    return [max(map(abs, samples[at:at + 80])) > 1000 for at in range(0, len(samples), 80)]


def first_loud(path) -> float:
    return loud(path).index(True) / 100


def spoil(path, kind: str, first: float, last: float):
    """Empty the stored pieces of the picture ('v') or the sound ('a') that belong to these seconds: nothing can read them."""
    listed = hidden.run([shutil.which('ffprobe'), '-v', 'error', '-select_streams', kind, '-show_entries', 'packet=pos,size,pts_time', '-of',
                         'json', str(path)], capture_output=True, check=True).stdout
    data = bytearray(path.read_bytes())
    for packet in json.loads(listed)['packets']:
        if first <= float(packet['pts_time']) < last:
            at, size = int(packet['pos']), int(packet['size'])
            data[at:at + size] = bytes(size)
    path.write_bytes(data)
    return path
