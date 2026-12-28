"""Every video file type the app takes (``core.media.VIDEO``), tried for real: open it, show a picture, play, jump and
step, trim both ways, convert, make a GIF, join.

Each clip carries its frame number in the picture (eight black or white bars, the bits of the number) and a short beep
at every whole second, so a result can be checked picture by picture and for sound that drifted.

``test_video_types.py`` runs a few of these with the other tests. All of them, as a table (a few minutes):

    python tests/video_types.py table.md [name ...]
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from array import array
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import encode, frames, hidden, media  # noqa: E402
from core.encode import cut  # noqa: E402
from core.errors import MultitoolError  # noqa: E402
from core.proc import CancelToken  # noqa: E402
from tests.pages import need  # noqa: E402

RATE, NTSC = Fraction(25), Fraction(30000, 1001)
SECONDS = 4
OK = 'works'
STILLS = 'ffmpeg pictures'          # the preview cannot play it and says so; exact pictures remain
_WAIT = 25                          # s for the player to answer


# ----- the clips -----

H264 = ('-c:v', 'libx264', '-preset', 'veryfast', '-g', '12', '-bf', '2', '-pix_fmt', 'yuv420p')
HEVC = ('-c:v', 'libx265', '-preset', 'ultrafast', '-x265-params', 'log-level=error', '-g', '12', '-pix_fmt', 'yuv420p')
MPEG4 = ('-c:v', 'mpeg4', '-q:v', '3', '-g', '12', '-bf', '2')
MPEG2 = ('-c:v', 'mpeg2video', '-q:v', '3', '-g', '12', '-bf', '2')
AAC = ('-c:a', 'aac', '-b:a', '128k')
MP3 = ('-c:a', 'libmp3lame', '-b:a', '128k')
AC3 = ('-c:a', 'ac3', '-b:a', '192k')
MP2 = ('-c:a', 'mp2', '-b:a', '192k')
PCM = ('-c:a', 'pcm_s16le')
WMA = ('-c:a', 'wmav2', '-b:a', '128k')
READY_AMR = ('-c:a', 'copy')             # from phone.amr, the same beeps: few builds of ffmpeg can make AMR, all of them read it
INTERLACED = ('-flags', '+ildct+ilme', '-field_order', 'tt')


@dataclass(frozen=True)
class Case:
    name: str
    suffix: str
    about: str                          # what it holds, for the table
    video: tuple
    sound: tuple = AAC                  # (): none
    size: tuple = (320, 240)            # as stored
    rate: Fraction = RATE
    filters: str = ''                   # after scaling to ``size``
    muxer: str = ''
    upright: bool = False               # stored lying, shown upright
    varying: bool = False               # frames dropped unevenly
    piped: bool = False                 # written as a browser writes a recording: no length, no list of key frames

    @property
    def shown(self) -> tuple[int, int]:
        """The content as it is made (before it is scaled to ``size``)."""
        return (240, 320) if self.upright else (320, 240)

    @property
    def kept(self) -> list[int]:
        total = int(SECONDS * self.rate)
        return [n for n in range(total) if not self.varying or n < 30 or n % 3 == 0 or 55 <= n < 62]


CASES = (
    Case('mp4', '.mp4', 'H.264, AAC', H264),
    Case('mp4 varying rate', '.mp4', 'H.264, AAC, uneven frame rate (phone)', H264, varying=True),
    Case('mp4 upright', '.mp4', 'H.264, AAC, turned by the file (phone held upright)', H264, upright=True),
    Case('mp4 no sound', '.mp4', 'H.264, no sound', H264, sound=()),
    Case('mp4 odd size', '.mp4', 'H.264 4:4:4, 321 x 241', ('-c:v', 'libx264', '-preset', 'veryfast', '-g', '12',
         '-pix_fmt', 'yuv444p'), size=(321, 241)),
    Case('mp4 interlaced', '.mp4', 'H.264 interlaced, AAC', (*H264, *INTERLACED, '-x264-params', 'tff=1'), filters='setfield=tff'),
    Case('m4v', '.m4v', 'H.264, AAC', H264, muxer='ipod'),
    Case('mov', '.mov', 'H.264, AAC', H264),
    Case('mov prores', '.mov', 'ProRes, PCM', ('-c:v', 'prores_ks', '-profile:v', '1', '-pix_fmt', 'yuv422p10le'), PCM),
    Case('mov camera', '.mov', 'Motion JPEG, PCM (older cameras)', ('-c:v', 'mjpeg', '-q:v', '3', '-pix_fmt', 'yuvj422p'), PCM),
    Case('mov upright hevc', '.mov', 'HEVC, AAC, turned by the file (iPhone)', (*HEVC, '-tag:v', 'hvc1'), upright=True),
    Case('mkv', '.mkv', 'H.264, AC-3', H264, AC3),
    Case('mkv hevc', '.mkv', 'HEVC, Opus', HEVC, ('-c:a', 'libopus')),
    Case('webm vp9', '.webm', 'VP9, Opus', ('-c:v', 'libvpx-vp9', '-b:v', '1M', '-deadline', 'realtime', '-cpu-used', '6',
         '-g', '12'), ('-c:a', 'libopus')),
    Case('webm vp8', '.webm', 'VP8, Vorbis', ('-c:v', 'libvpx', '-b:v', '1M', '-deadline', 'realtime', '-g', '12'),
         ('-c:a', 'libvorbis')),
    Case('webm av1', '.webm', 'AV1, Opus', ('-c:v', 'libsvtav1', '-preset', '8', '-crf', '18', '-g', '12',
         '-pix_fmt', 'yuv420p'),
         ('-c:a', 'libopus')),
    Case('webm recording', '.webm', 'VP8, Opus, as a browser records (no length stated, uneven)',
         ('-c:v', 'libvpx', '-b:v', '1M', '-deadline', 'realtime', '-g', '50'), ('-c:a', 'libopus'), varying=True,
         muxer='webm', piped=True),
    Case('avi', '.avi', 'MPEG-4 (Xvid), MP3', (*MPEG4, '-vtag', 'xvid'), MP3),
    Case('avi camera', '.avi', 'Motion JPEG, PCM (older cameras)', ('-c:v', 'mjpeg', '-q:v', '3', '-pix_fmt', 'yuvj422p'), PCM),
    Case('avi h264', '.avi', 'H.264, MP3', H264, MP3),
    Case('avi no sound', '.avi', 'MPEG-4, no sound', MPEG4, ()),
    Case('divx', '.divx', 'MPEG-4 (DivX), MP3', (*MPEG4, '-vtag', 'DX50'), MP3, muxer='avi'),
    Case('wmv', '.wmv', 'Windows Media Video 8, WMA', ('-c:v', 'wmv2', '-q:v', '3', '-g', '12'), WMA),
    Case('wmv old odd', '.wmv', 'Windows Media Video 7, WMA, 322 x 242', ('-c:v', 'wmv1', '-q:v', '3', '-g', '12'),
         ('-c:a', 'wmav1', '-b:a', '128k'), size=(322, 242)),
    Case('asf', '.asf', 'Microsoft MPEG-4 v3, WMA', ('-c:v', 'msmpeg4', '-q:v', '3', '-g', '12'), WMA),
    Case('flv', '.flv', 'Sorenson (FLV1), MP3', ('-c:v', 'flv', '-q:v', '3', '-g', '12'), (*MP3, '-ar', '44100')),
    Case('flv h264', '.flv', 'H.264, AAC', H264),
    Case('flv odd size', '.flv', 'Sorenson (FLV1), 321 x 241, no sound', ('-c:v', 'flv', '-q:v', '3', '-g', '12'), (),
         size=(321, 241)),
    Case('f4v', '.f4v', 'H.264, AAC', H264, muxer='f4v'),
    Case('3gp', '.3gp', 'H.263, AMR (old phones), 176 x 144', ('-c:v', 'h263', '-q:v', '3', '-g', '12'),
         READY_AMR, size=(176, 144)),
    Case('3gp mpeg4', '.3gp', 'MPEG-4, AAC', MPEG4),
    Case('3g2', '.3g2', 'H.263, AAC, 352 x 288', ('-c:v', 'h263', '-q:v', '3', '-g', '12'), size=(352, 288)),
    Case('ts', '.ts', 'H.264, AAC', H264),
    Case('ts mpeg2', '.ts', 'MPEG-2, MP2 (TV recording)', MPEG2, MP2),
    Case('m2ts', '.m2ts', 'H.264, AC-3 (Blu-ray, camcorder)', H264, AC3, muxer='mpegts'),
    Case('mts', '.mts', 'H.264 interlaced 1440 x 1080 shown wide, AC-3 (AVCHD camcorder)', (*H264, *INTERLACED,
         '-x264-params', 'tff=1'), AC3, size=(1440, 1080), filters='setsar=4/3,setfield=tff', muxer='mpegts'),
    Case('mpg mpeg1', '.mpg', 'MPEG-1, MP2', ('-c:v', 'mpeg1video', '-q:v', '3', '-g', '12', '-bf', '2'), MP2, muxer='mpeg'),
    Case('mpg', '.mpg', 'MPEG-2, MP2', MPEG2, MP2, muxer='vob'),
    Case('mpeg', '.mpeg', 'MPEG-2, AC-3', MPEG2, AC3, muxer='vob'),
    Case('m2v', '.m2v', 'raw MPEG-2 pictures, no sound', MPEG2, (), muxer='mpeg2video'),
    Case('vob', '.vob', 'MPEG-2 interlaced 720 x 480 shown wide, AC-3 (DVD)', (*MPEG2, *INTERLACED), AC3, size=(720, 480),
         rate=NTSC, filters='setsar=32/27,setfield=tff', muxer='dvd'),
    Case('ogv', '.ogv', 'Theora, Vorbis', ('-c:v', 'libtheora', '-q:v', '8', '-g', '12'), ('-c:a', 'libvorbis')),
    Case('ogv no sound', '.ogv', 'Theora, no sound', ('-c:v', 'libtheora', '-q:v', '8', '-g', '12'), ()),
    Case('mxf', '.mxf', 'MPEG-2, PCM (broadcast cameras)', (*MPEG2[:-4], '-g', '12', '-bf', '2', '-pix_fmt', 'yuv422p'), PCM),
    Case('mxf h264', '.mxf', 'H.264, PCM', H264, PCM),
)


def case(name: str) -> Case:
    return next(one for one in CASES if one.name == name)


def _picture(number: int, width: int, height: int) -> bytes:
    """Above: the frame's number in bits. Below: red, green, blue and grey."""
    bars = b''.join((b'\xff' if number >> (x * 8 // width) & 1 else b'\0') * 3 for x in range(width))
    patches = b''.join((b'\xc8\x1e\x1e', b'\x1e\xc8\x1e', b'\x1e\x1e\xc8', b'\x80\x80\x80')[x * 4 // width] for x in range(width))
    half = height // 2
    return bars * half + patches * (height - half)


def _ffmpeg(args, *, data: bytes | None = None, stdout=subprocess.DEVNULL, cwd=None):
    program = shutil.which('ffmpeg')
    done = hidden.run([program, '-hide_banner', '-v', 'error', '-y', *([] if data is not None else ['-nostdin']),
                       *map(str, args)], input=data, stdout=stdout, stderr=subprocess.PIPE, cwd=cwd)
    if done.returncode:
        raise RuntimeError(f'ffmpeg {" ".join(map(str, args))}: {done.stderr.decode("utf-8", "replace")[-800:]}')
    return done.stdout


def _as_a_browser(path: Path):
    """A browser does not say how long one picture lasts; ffmpeg does. That line is blanked out."""
    data = bytearray(path.read_bytes())
    at = data.find(b'\x23\xe3\x83\x84')                       # DefaultDuration, four bytes long
    if at >= 0:
        data[at:at + 8] = b'\xec\x86' + bytes(6)                 # an empty element of the same size
        path.write_bytes(data)


def make(one: Case, folder: Path, name: str = '') -> Path:
    path = folder / f'{name or one.name.replace(" ", "_")}{one.suffix}'
    width, height = one.shown
    data = b''.join(_picture(n, width, height) for n in range(int(SECONDS * one.rate)))
    args = ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{width}x{height}', '-r', str(one.rate), '-i', 'pipe:0']
    if one.sound is READY_AMR:
        args += ['-i', Path(__file__).with_name('phone.amr')]
    elif one.sound:
        args += ['-f', 'lavfi', '-i', f"aevalsrc='if(lt(mod(t,1),0.1),0.6*sin(2*PI*880*t),0)':s=48000:d={SECONDS}"]
    stored = one.size if not one.upright else (320, 240)
    filters = []
    if one.upright:
        filters.append('transpose=2')                                   # stored lying to the left
    else:
        filters.append(f'scale={stored[0]}:{stored[1]}:flags=neighbor')
    if one.varying:
        filters.append("select='lt(n\\,30)+not(mod(n\\,3))+between(n\\,55\\,61)'")
    if one.filters:
        filters.append(one.filters)
    args += ['-vf', ','.join(filters), *(['-fps_mode', 'vfr'] if one.varying else []), '-map', '0:v',
             *(['-map', '1:a', *one.sound] if one.sound else []), *one.video]
    muxer = ['-f', one.muxer] if one.muxer else []
    if one.suffix == '.m2ts':
        muxer += ['-mpegts_m2ts_mode', '1']
    if one.piped:
        with path.open('wb') as target:
            _ffmpeg([*args, *muxer, '-live', '1', 'pipe:1'], data=data, stdout=target)
        _as_a_browser(path)
    elif one.upright:
        lying = path.with_name('lying' + one.suffix)
        _ffmpeg([*args, *muxer, lying], data=data)
        _ffmpeg(['-display_rotation', '-90', '-i', lying, '-map', '0', '-c', 'copy', path])
        lying.unlink()
    else:
        _ffmpeg([*args, *muxer, path], data=data)
    return path


# ----- reading results back -----

def number_of(gray: bytes, width: int, height: int) -> int:
    row = gray[width * (height // 4): width * (height // 4 + 1)]
    return sum(1 << bit for bit in range(8) if row[int(width / 8 * (bit + 0.5))] > 128)


def numbers(path, shape: Fraction | None = None) -> list[int]:
    """The frame number of every picture in a file, turned as a player would. ``shape``: the picture lies in the middle,
    with this width to height; black borders around it are left out."""
    crop = ''
    if shape is not None:
        crop = f"crop=w='min(iw,ih*{shape.numerator}/{shape.denominator}/sar)':h='min(ih,iw*sar*{shape.denominator}/{shape.numerator})',"
    data = _ffmpeg(['-i', path, '-map', '0:v:0', '-vf', f'{crop}scale=160:120', '-fps_mode', 'passthrough', '-pix_fmt', 'gray',
                    '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    return [number_of(data[at:at + 19200], 160, 120) for at in range(0, len(data), 19200)]


def beeps(path) -> list[float]:
    """When each beep in a file starts, counted from the file's start."""
    data = _ffmpeg(['-i', path, '-map', '0:a:0', '-af', 'aresample=8000:async=1:first_pts=0', '-ac', '1', '-f', 's16le', '-'],
                   stdout=subprocess.PIPE)
    samples, found, quiet = array('h', data), [], 8000
    for at, value in enumerate(samples):
        if abs(value) > 4000:
            if quiet > 2000:
                found.append(at / 8000)
            quiet = 0
        else:
            quiet += 1
    return found


def _shape(one: Case) -> Fraction:
    """The picture's shape as a player shows it. H.263's two sizes have pixels that are wider than high."""
    if one.name in ('vob', 'mts'):
        return Fraction(16, 9)
    if one.video[1] == 'h263':
        return Fraction(4, 3)
    return Fraction(3, 4) if one.upright else Fraction(*one.size)


class Truth:
    """Every picture of a file in order: the number it carries and when ffmpeg says it is shown, from the file's start."""

    def __init__(self, path, rate):
        found = hidden.run([shutil.which('ffprobe'), '-v', 'error', '-show_entries',
                            'frame=best_effort_timestamp_time:stream=index:format=start_time', '-select_streams', 'v:0',
                            '-of', 'compact=nk=0', str(path)], capture_output=True).stdout.decode('utf-8', 'replace')
        zero = next((float(value) for value in re.findall(r'start_time=([-0-9.]+)', found)), 0.0)
        self.times = []
        raw = Path(path).suffix == '.m2v'       # a bare stream has no times: the pictures follow each other from 0
        for value in re.findall(r'best_effort_timestamp_time=([^|\r\n]+)', found):
            previous = self.times[-1] if self.times else -float(1 / rate)
            self.times.append(float(value) - zero if value != 'N/A' and not raw else previous + float(1 / rate))
        self.numbers = numbers(path)
        expect('pictures in the clip as made', len(self.numbers), len(self.times))
        self.frame = float(1 / rate)

    def index(self, seconds: float) -> int:
        """Which picture is on the screen at this moment."""
        return max(0, sum(time <= seconds + 1e-3 for time in self.times) - 1)

    def at(self, seconds: float) -> int:
        return self.numbers[self.index(seconds)]

    @property
    def last(self) -> int:
        """The last picture a moment inside the file's stated length shows. AVI files with B-pictures are decoded a
        picture or two late, so their very last ones lie after the end."""
        return len(self.times) - 1 - round(self.times[0] / self.frame)

    def middle(self, index: int) -> float:
        """A moment well inside this picture."""
        after = self.times[index + 1] if index + 1 < len(self.times) else self.times[index] + self.frame
        return (self.times[index] + after) / 2

    def between(self, start: float, end: float) -> list[int]:
        return [number for time, number in zip(self.times, self.numbers) if start - 0.005 <= time < end - 0.005]


class Wrong(Exception):
    """It ran, and the result is not right."""


def expect(what: str, found, wanted):
    if found != wanted:
        raise Wrong(f'{what}: {found} instead of {wanted}')


def span(found: list[int]) -> str:
    return f'{len(found)} pictures, {found[0]}..{found[-1]}' if found else 'no pictures'


def check_sound(one: Case, path, first: float, last: float):
    """The beeps of the part first..last (seconds in the source) are where they belong."""
    if not one.sound:
        expect('sound tracks', len(media.read(path).audio), 0)
        return
    wanted = [max(0.0, second - first) for second in range(SECONDS) if first - 0.09 <= second < last - 0.15]
    heard = beeps(path)
    heard = [moment for moment in heard if moment < last - first - 0.15]
    if len(heard) != len(wanted) or any(abs(a - b) > 0.09 for a, b in zip(heard, wanted)):
        raise Wrong(f'sound: beeps at {[round(m, 2) for m in heard]} instead of {[round(m, 2) for m in wanted]}')


# ----- the player -----

def _until(done, seconds: float = _WAIT) -> bool:
    from PySide6.QtCore import QCoreApplication, QEventLoop
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
        if done():
            return True
        time.sleep(0.005)
    return False


def _seen(picture) -> int:
    image = picture.shown()
    if image is None:
        return -1
    y = image.height() // 4
    return sum(1 << bit for bit in range(8) if image.pixelColor(int(image.width() / 8 * (bit + 0.5)), y).lightness() > 128)


def preview(clip, truth) -> dict[str, str]:
    """Play, jump and step, each by what is on the screen."""
    from core.playback import Picture, Player, errands
    player = Player()
    picture = Picture(player)
    picture.resize(640, 480)
    picture.show()
    said, opened, seen = [], [], []
    player.failed.connect(said.append)
    player.opened.connect(lambda: opened.append(True))
    result = {}
    try:
        player.open(clip)
        if not _until(lambda: opened or said):
            return {'play': 'the player never answered', 'jump': '-', 'step': '-'}

        def settled():
            if not _until(lambda: not player.busy):
                raise Wrong('no picture came')

        def jumps():
            wrong = []
            last = truth.last
            for index in (37, 5, min(80, last - 3), last, 0, min(61, last - 1)):
                moment = truth.middle(index)
                player.seek(moment)
                settled()
                if _seen(picture) != truth.numbers[index]:
                    wrong.append(f'at {moment:.2f} s shows {_seen(picture)} instead of {truth.numbers[index]}')
            if wrong:
                raise Wrong('; '.join(wrong[:3]))

        def steps():
            index = truth.index(1.5)
            player.seek(truth.middle(index))
            settled()
            expect('before stepping', _seen(picture), truth.numbers[index])
            for count in (1, 1, 1, -1, -1, -1, -1, 5, -3):
                index += count
                player.step(count)
                settled()
                expect(f'after a step of {count}', _seen(picture), truth.numbers[index])

        def plays():
            if said:
                raise Wrong('no playback')
            player.seek(1.0)
            settled()
            player.still = None
            looked = [0.0]

            def look():             # a few times a second: turning every picture into colours would hold the window up
                if player.playing and time.monotonic() - looked[0] > 0.1:
                    looked[0] = time.monotonic()
                    seen.append((_seen(picture), player.position))
            player.picture_changed.connect(look)
            player.play()
            if not _until(lambda: player.position > 2.2 or said or not player.playing, 8):
                raise Wrong(f'stands at {player.position:.2f} s while playing')
            player.pause()
            settled()
            different = {n for n, _ in seen}
            if len(different) < 5:
                raise Wrong(f'only {len(different)} different pictures while playing')
            apart = sorted(n - truth.at(where) for n, where in seen if n >= 0)
            middle = apart[len(apart) // 2]
            if abs(middle) > 3:
                raise Wrong(f'picture and position are {middle} frames apart while playing')
            if _seen(picture) != truth.at(player.position):
                raise Wrong(f'paused at {player.position:.2f} s it shows {_seen(picture)}, not {truth.at(player.position)}')

        for name, action in (('jump', jumps), ('step', steps), ('play', plays)):
            try:
                action()
                result[name] = STILLS if said else OK
            except Wrong as error:
                result[name] = f'{STILLS}; ' if said and name != 'play' else ''
                result[name] += str(error)
        if said:
            result['play'] = f'{STILLS}: "{said[0]}"'
        return result
    finally:
        player.close()
        errands.close()
        picture.deleteLater()


# ----- every action -----

@dataclass
class _Job:
    token: CancelToken

    def log(self, _text):
        pass

    def report(self, *_args, **_kwargs):
        pass


def _made(folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    return folder / name


class Trial:
    """One clip and what each action did with it."""

    def __init__(self, one: Case, folder: Path, guard):
        self.one, self.folder, self.guard = one, folder, guard
        self.results: dict[str, str] = {}
        self.notes: list[str] = []
        self.path = make(one, folder)
        self.truth = Truth(self.path, one.rate)
        self.clip = None

    def run(self, name: str, action) -> bool:
        try:
            self.results[name] = action() or OK
            return True
        except Wrong as error:
            self.results[name] = f'WRONG: {error}'
        except MultitoolError as error:
            self.results[name] = f'says: "{error}"'
        except Exception as error:                      # not a sentence for the user: a fault of the app
            self.results[name] = f'CRASH: {type(error).__name__}: {error}'
            self.notes.append(traceback.format_exc())
        return False

    def open(self):
        clip = self.clip = media.read(self.path)
        one = self.one
        shape = Fraction(clip.video.width, clip.video.height)
        wanted = _shape(one)
        if abs(shape - wanted) > Fraction(2, 100):
            raise Wrong(f'shown as {clip.video.width} x {clip.video.height}')
        if abs((clip.seconds or 0) - SECONDS) > 0.25:
            raise Wrong(f'length {clip.seconds}')
        if bool(clip.audio) != bool(one.sound):
            raise Wrong(f'{len(clip.audio)} sound tracks')

    def pictures(self):
        """The exact picture at a moment, and the small ones of the strip."""
        last = self.truth.last
        for index in (0, 12, 49, min(77, last - 2), last):
            moment = self.truth.middle(index)
            drawn = frames.still(self.clip, moment, max_width=320, max_height=320)
            found = number_of(drawn.rgb[1::3], drawn.width, drawn.height)
            expect(f'picture at {moment:.2f} s', found, self.truth.numbers[index])
        times = frames.strip_times(self.clip.seconds, 8)
        got = {}
        frames.grab(self.clip, times, height=90, on_frame=lambda number, picture: got.__setitem__(number, picture))
        expect('pictures in the strip', len(got), 8)
        for number, drawn in got.items():
            found = number_of(drawn.rgb[1::3], drawn.width, drawn.height)
            if abs(found - self.truth.at(times[number])) > 14:
                raise Wrong(f'strip picture {number} is frame {found}, not about {self.truth.at(times[number])}')

    def preview(self):
        self.results.update(preview(self.clip, self.truth))

    def _marks(self):
        logic = need('trim.logic')
        return logic.Part(logic.nearest_frame(self.clip, 1.0), logic.nearest_frame(self.clip, 3.0))

    def trim(self, how: str):
        logic = need('trim.logic')
        part, keyframes = self._marks(), media.keyframes(self.path, self.clip.video.index)
        outcome = logic.save(_Job(CancelToken()), self.clip, [part], how, keyframes, self.guard, 'Trimmed',
                             lambda *_: None)
        if outcome.problems:
            raise outcome.problems[0][1]
        made = outcome.saved[0]
        found = numbers(made.path)
        start = part.start
        if how == logic.LOSSLESS:
            start = logic.real_start(self.clip, part, keyframes)
        kept = self.truth.between(start, part.end)
        if self.one.varying and how == logic.EXACT:             # an uneven rate is filled up to an even one
            found, kept = sorted(set(found)), sorted({self.truth.at(start), *kept})
        # A lossless cut keeps a later picture that the last ones are built from. An uneven rate is made even, so its
        # first picture is the one nearest to the mark.
        # A lossless cut starts at a key frame, which AVI and bare streams show a picture apart from what they state.
        later, spare = (6, 3) if how == logic.LOSSLESS else (1, 1)
        first = 1 if how == logic.LOSSLESS or self.one.varying else 0
        if not found or abs(self.truth.numbers.index(found[0]) - self.truth.numbers.index(kept[0])) > first \
                or not -2 <= found[-1] - kept[-1] <= later or abs(len(found) - len(kept)) > spare:
            raise Wrong(f'{span(found)}; wanted {span(kept)}')
        check_sound(self.one, made.path, self.truth.times[self.truth.numbers.index(kept[0])], part.end)

    def convert(self, preset: str):
        logic = need('convert.logic')
        choice = {**logic.DEFAULTS, 'preset': preset}
        made = encode.make(self.clip, logic.settings_of(choice), self.guard, 'Converted', f'{self.path.stem}_{preset}')
        found = numbers(made.path)
        wanted = self.truth.numbers
        if self.one.varying:
            found = sorted(set(found))
        different = len(set(found))
        if not found or found[0] != wanted[0] or abs(found[-1] - wanted[-1]) > 1 or abs(different - len(wanted)) > 1 \
                or not -1 <= len(found) - len(wanted) <= 2:
            raise Wrong(f'{span(found)}; wanted {span(wanted)}')
        new = media.read(made.path)
        shape, before = new.video.width / new.video.height, self.clip.video.width / self.clip.video.height
        if abs(shape - before) > 0.03:
            raise Wrong(f'shape {new.video.width} x {new.video.height}')
        check_sound(self.one, made.path, 0.0, SECONDS)

    def gif(self):
        animate, logic = need('gifs.animate'), need('gifs.logic')
        part = logic.Part(1.0, 2.0)
        spec = animate.Spec(logic.GIF, part, 320, 10.0, logic.FOREVER)
        made = animate.make(_Job(CancelToken()), self.clip, spec, self.guard, f'{self.path.stem}_gif')
        found = numbers(made.path)
        wanted = [self.truth.at(1.0 + step / 10) for step in range(10)]
        if len(found) != 10 or any(abs(a - b) > 1 for a, b in zip(found, wanted)):
            raise Wrong(f'frames {found} instead of {wanted}')

    def join(self, other: Path):
        plan, work = need('join.plan'), need('join.work')
        looks = [plan.look(self.path), plan.look(other)]
        may_copy = True
        while True:
            decision = plan.decide(looks, may_copy=may_copy)
            try:
                made = work.join(looks, decision, self.guard, 'Joined', f'{self.path.stem}_{other.stem}')
                break
            except work.NotTheSame:
                if not may_copy:
                    raise
                may_copy = False
        new = media.read(made.path)
        if abs(new.seconds - 2 * SECONDS) > 0.35:
            raise Wrong(f'length {new.seconds:.2f} s instead of {2 * SECONDS}')
        # A clip of another shape stands between black borders: each half is read where its own picture lies.
        same = other.stem == f'{self.path.stem}_again'
        first = numbers(made.path, _shape(self.one))
        second = first if same else numbers(made.path, Fraction(4, 3))
        zeros = [at for at in range(20, len(second)) if second[at] == 0]       # the second clip's numbers start again
        boundary = next((at for at in reversed(zeros) if at - 1 not in zeros), len(self.truth.times))
        found = first[:boundary], second[boundary:]
        wanted = self.truth.numbers, self.truth.numbers if same else list(range(int(SECONDS * RATE)))
        for part, (got, meant) in enumerate(zip(found, wanted), 1):
            if not got or abs(got[0] - meant[0]) > 1 or abs(got[-1] - meant[-1]) > 2:
                raise Wrong(f'clip {part}: {span(got)}; wanted {span(meant)}')
            if not self.one.varying and decision.how != plan.CONVERT and abs(len(got) - len(meant)) > 2:
                raise Wrong(f'clip {part}: {span(got)}; wanted {span(meant)}')
        if self.one.sound:
            heard = beeps(made.path)
            wanted = list(range(2 * SECONDS))
            if len(heard) != len(wanted) or any(abs(a - b) > 0.15 for a, b in zip(heard, wanted)):
                raise Wrong(f'sound: beeps at {[round(m, 2) for m in heard]}')
        how = 'copied' if decision.how == plan.COPY else 'sound made anew' if decision.how == plan.SOUND else 'converted'
        return f'{OK} ({how})'


COLUMNS = (('open', 'Opens'), ('pictures', 'Pictures'), ('play', 'Plays'), ('jump', 'Jumps'), ('step', 'Steps'),
           ('exact', 'Trim exact'), ('lossless', 'Trim lossless'), ('convert', 'To MP4'), ('reencode', 'To MP4, made anew'),
           ('gif', 'GIF'), ('join', 'Join two of it'), ('mixed', 'Join with an MP4'))


def trial(one: Case, folder: Path, guard, plain: Path) -> Trial:
    """Every action on one case. ``plain``: an MP4 to join it with."""
    made = Trial(one, folder, guard)
    if not made.run('open', made.open):
        return made
    made.run('pictures', made.pictures)
    try:
        made.preview()
    except Exception as error:
        made.results['play'] = f'CRASH: {type(error).__name__}: {error}'
        made.notes.append(traceback.format_exc())
    made.run('exact', lambda: made.trim('exact'))
    made.run('lossless', lambda: made.trim('lossless'))
    made.run('convert', lambda: made.convert('smaller'))
    made.run('reencode', lambda: made.convert('custom'))
    made.run('gif', made.gif)
    second = folder / f'{made.path.stem}_again{made.path.suffix}'
    shutil.copyfile(made.path, second)
    made.run('join', lambda: made.join(second))
    made.run('mixed', lambda: made.join(plain))
    return made


def table(rows: list[Trial]) -> str:
    """Each row: the type and what was odd; then every action that did not simply work, listed under the table."""
    said: list[str] = []

    def cell(text: str) -> str:
        if text.startswith(OK) or text == STILLS:
            return text
        if text not in said:
            said.append(text)
        kind = ('says why' if text.startswith('says') else 'preview: ffmpeg' if text.startswith(STILLS)
                else 'WRONG' if text.startswith('WRONG') else 'CRASH' if text.startswith('CRASH') else 'fails')
        return f'{kind} [{said.index(text) + 1}]'
    lines = ['| Type | Holds | ' + ' | '.join(title for _, title in COLUMNS) + ' |',
             '|' + '---|' * (len(COLUMNS) + 2)]
    for row in rows:
        lines.append(f'| {row.one.name} | {row.one.about} | '
                     + ' | '.join(cell(row.results.get(key, '-')) for key, _ in COLUMNS) + ' |')
    lines += ['', *(f'[{number}] {text}' for number, text in enumerate(said, 1))]
    return '\n'.join(lines) + '\n'


def main(argv: list[str]) -> int:
    from PySide6.QtWidgets import QApplication

    from core.safety import OutputGuard
    app = QApplication.instance() or QApplication([])
    out, names = Path(argv[0]), argv[1:]
    with tempfile.TemporaryDirectory(prefix='video-types-', ignore_cleanup_errors=True) as temp:
        folder = Path(temp)
        os.environ['VIDEO_MULTITOOL_CONFIG'] = str(folder / 'settings.json')       # never the real settings
        guard = OutputGuard(folder / 'Output')
        plain = make(case('mp4'), folder, 'plain')
        rows = []
        for one in CASES:
            if names and one.name not in names:
                continue
            started = time.monotonic()
            try:
                row = trial(one, folder, guard, plain)
            except RuntimeError as error:                   # the clip itself could not be made
                print(f'{one.name}: {error}', flush=True)
                continue
            rows.append(row)
            bad = {key: value for key, value in row.results.items() if not value.startswith(OK)}
            print(f'{one.name} ({time.monotonic() - started:.0f} s): {bad or "all works"}', flush=True)
            for note in row.notes:
                print(note, flush=True)
            out.write_text(table(rows), 'utf-8')
    app.processEvents()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
