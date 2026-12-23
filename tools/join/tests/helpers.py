"""Clips whose picture flashes white exactly when a tone sounds, and the moments of both in a finished video."""
from __future__ import annotations

from array import array
from pathlib import Path

from conftest import ffmpeg
from core import proc
from tools.join import plan, work

FLASH = 0.1             # s, at the start of every second
_RATE = 8000


def flashing(path: Path, seconds: float = 2, *, size='320x180', fps='30', rate=48000, channels=2, sound=True, tracks=1, ground='gray',
             picture=('-c:v', 'libx264', '-preset', 'ultrafast', '-bf', '2'), heard=('-c:a', 'aac'), pixels='yuv420p', colours='', extra=()) -> Path:
    inputs = ['-f', 'lavfi', '-i', f"color={ground}:s={size}:r={fps}:d={seconds},drawbox=c=white:t=fill:enable='lt(mod(t+0.0005,1),{FLASH})'{colours}"]
    if sound:
        inputs += ['-f', 'lavfi', '-i', f"aevalsrc='0.5*sin(2*PI*1000*t)*lt(mod(t,1),{FLASH})':s={rate}:d={seconds}"]
    maps = ['-map', '0:v', *(['-map', '1:a'] * tracks if sound else [])]
    ffmpeg(*inputs, *maps, '-pix_fmt', pixels, *picture, *([*heard, '-ac', channels] if sound else []), *extra, path)
    return path


def _starts(values, step: float, least: float) -> list[float]:
    """The moments at which ``values`` go up over ``least`` after a while below it."""
    found, last = [], -1.0
    for number, value in enumerate(values):
        if value > least:
            if number * step - last > 0.15:
                found.append(number * step)
            last = number * step
    return found


def flashes(path, fps: int = 120) -> list[float]:
    raw = proc.run([proc.exe('ffmpeg'), '-v', 'error', '-i', path, '-map', '0:v:0', '-vf',
                    f'fps={fps}:start_time=0,crop=iw/8:ih/8,scale=1:1,format=gray', '-f', 'rawvideo', '-'], text=False).stdout
    return _starts(raw, 1 / fps, 200)


def beeps(path, track: int = 0) -> list[float]:
    raw = proc.run([proc.exe('ffmpeg'), '-v', 'error', '-i', path, '-map', f'0:a:{track}', '-af', 'aresample=async=1:first_pts=0', '-ac',
                    1, '-ar', _RATE, '-f', 's16le', '-'], text=False).stdout
    return _starts([abs(value) for value in array('h', raw)], 1 / _RATE, 3000)


def pictures(path, *filters) -> list[str]:
    """A fingerprint of every decoded picture."""
    text = proc.run([proc.exe('ffmpeg'), '-v', 'error', '-i', path, '-map', '0:v:0', *filters, '-fps_mode', 'passthrough', '-f', 'framemd5',
                     '-']).stdout
    return [line.rsplit(',', 1)[1].strip() for line in text.splitlines() if line and line[0] != '#']


def joined(paths, guard, *, size=None, how=None, **options):
    """(Decision, encode.Made) for these files in this order."""
    looks = [plan.look(path) for path in paths]
    decision = plan.decide(looks, size)
    assert how in (None, decision.how), decision
    return decision, work.join(looks, decision, guard, work.FOLDER, 'All', **options)
