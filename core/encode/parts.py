"""Several parts of one video as one new video, for Trim. Sources are only ever read; the result gets its name after it was checked.

Every part becomes a piece whose picture is encoded once, by the plan of an exact cut; the pieces are then copied together. The sound is kept as
plain samples, cut or filled up to exactly the length of each piece's pictures, and encoded once as a whole: so sound and picture cannot
drift apart, however many parts there are.
"""
from __future__ import annotations

from contextlib import nullcontext
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

from .. import media
from ..errors import ConversionError, ProcessFailed
from . import codecs, fit, picture, texts, tracks
from .checks import check
from .damage import stops_at
from .engine import engine
from .make import Made, _Job, inside, with_ending
from .plan import Plan, Run, _fit, _part, _Part, _plain, _read_args, begins_reading, plan
from .problems import Damaged, TooShort, in_words, megabytes
from .progress import Meter
from .run import Report, explain, run, source
from .settings import Settings

RATE = 48000                                # Hz of the samples in between
_SOUND, _MUX, _CHECK = 0.03, 0.04, 0.12     # work beside the pictures, as a share of the length
_FEW = 3                                    # pictures that may be missing at the end of a part
_A_WHILE = 0.5                              # s; or so much of it
_BLOCK = 1 << 20


@in_words
def make_parts(clip: media.Clip, parts, settings: Settings, guard, folder: str | tuple[str, ...], name: str, *, progress=None, notice=None,
               cancel=None, publish=nullcontext, log=None) -> Made:
    """One video of these ``parts`` ((start, end) in seconds), in this order. ``settings`` without ``start`` and ``end``; ``fit_bytes`` is for the
    whole. Subtitles and chapters are left out, with a note; parts too short
    for a single picture without one. The other arguments and problems are those of ``encode.make``."""
    if not clip.current():
        clip = media.read(clip.path, cancel=cancel)
    if settings.stay or settings.graphics_card or settings.sound_filters:
        settings = replace(settings, stay='', graphics_card=False, sound_filters=())
    if clip.video is None:
        raise ConversionError(texts.NO_PICTURE)
    parts = [(max(0.0, start), end) for start, end in parts]
    stop = stops_at(clip, cancel)
    if stop is not None and any(end > stop for _start, end in parts):
        raise Damaged(stop)
    notes = []

    def tell(text: str):
        if text not in notes:
            notes.append(text)
            if notice is not None:
                notice(text)
    with guard.workspace(*inside(folder)) as workspace:
        job = _Parts(clip, parts, settings, workspace, name, tell, progress, cancel, log)
        guard.check_room(job.room())
        made, result = job.make()
        with publish():
            path = guard.finalize(result, guard.folder(*inside(folder)), with_ending(name, settings.format), source=clip.path, kind='video',
                                  cancel=cancel)
    if progress:
        progress(100.0, 0.0)
    return Made(Path(path), made.size, made.seconds, tuple(notes))


class _Samples:
    """The samples of one sound track of the result, part after part, in a file."""

    def __init__(self, path: Path, track: media.AudioTrack, settings: Settings):
        count = tracks.channels(track, settings)
        self.track, self.path = track, path
        self.layout, self.channels = next((name, most) for name, most in (('mono', 1), ('stereo', 2), ('5.1', 6), ('7.1', 8)) if count <= most)
        self._frame, self.frames = 2 * self.channels, 0
        path.touch()

    def add(self, samples: Path, until: float):
        """The next part's sound, cut or filled up with silence so that the whole now ends at ``until`` seconds."""
        wanted = (round(until * RATE) - self.frames) * self._frame
        self.frames += wanted // self._frame
        with self.path.open('ab') as target:
            if samples.exists():
                with samples.open('rb') as piece:
                    while wanted > 0 and (block := piece.read(min(wanted, _BLOCK))):
                        target.write(block)
                        wanted -= len(block)
                samples.unlink()
            while wanted > 0:
                block = min(wanted, _BLOCK)
                target.write(bytes(block))
                wanted -= block


class _Parts:
    def __init__(self, clip, parts, settings: Settings, workspace: Path, name: str, tell, progress, cancel, log):
        self.whole_clip, self.settings, self.workspace, self.name = clip, settings, workspace, name
        self.tell, self.progress, self.cancel, self.log = tell, progress, cancel, log
        self.clip = replace(clip, subtitles=(), chapters=0, info={**clip.info, 'chapters': []})        # neither can be cut in several places
        self.chosen = tracks.choose(self.clip, settings.format, sound=settings.sound != 'none', one_sound=settings.only_main_sound)
        rate = picture.steady_rate(clip.video)
        self.kbps, self.sound_kbps, self.fitted = None, settings.sound_kbps, ''
        piece = replace(settings, fit_bytes=None, sound='none',
                        format='mp4' if settings.codec in ('h264', 'hevc') else settings.format)
        parts = [(start, end) for start, end in parts if self._has_pictures(replace(piece, start=start, end=end), rate)]
        if not parts:
            raise ConversionError(texts.NOTHING_BETWEEN)
        if settings.fit_bytes:
            shown = settings.filtered_size or (clip.video.width, clip.video.height)
            lasts = sum(part.seconds for part in (_part(self.clip, replace(piece, start=start, end=end), rate) for start, end in parts))
            found = _fit(self.clip, settings, self.chosen, _Part(0.0, lasts, 1, 0.0), shown, rate)
            self.kbps, self.sound_kbps = found.video_kbps, found.sound_kbps
            if (found.size, found.fps) != (picture.fitted(shown, settings.box), picture.limited_rate(rate, settings.fps)):
                self.fitted = texts.MADE_SMALLER.format(width=found.size[0], height=found.size[1], fps=_plain(found.fps))
            piece = replace(piece, box=(max(found.size), min(found.size)), fps=float(found.fps))
        self.pieces: list[tuple[Settings, Plan]] = []
        for start, end in parts:
            wanted = replace(piece, start=start, end=end)
            planned = plan(self.clip, wanted, engine(), read_from=begins_reading(self.clip, wanted, cancel))
            if planned.picture_seconds is not None and planned.picture_seconds < 0.5 / float(planned.fps):
                continue                            # the sound goes on a little after the last picture: nothing to see there
            self.pieces.append((wanted, planned))
        if not self.pieces:
            raise ConversionError(texts.NOTHING_BETWEEN)
        self.fps: Fraction = self.pieces[0][1].fps
        self.size = self.pieces[0][1].size
        self.sounds = [_Samples(workspace / f'sound-{number}.pcm', track, settings) for number, track in enumerate(self.chosen.audio)]

    def _has_pictures(self, wanted: Settings, rate: Fraction) -> bool:
        """False for what is shorter than one picture, such as what is left between two cuts: the others are made without it."""
        try:
            _part(self.clip, wanted, rate)
        except ConversionError:
            return False
        return True

    @property
    def seconds(self) -> float:
        return sum(planned.seconds for _settings, planned in self.pieces)

    def room(self) -> int:
        """The most the workspace holds at one moment: the pieces, the samples of the sound and the result."""
        samples = sum(self.seconds * RATE * 2 * sound.channels for sound in self.sounds)
        pictures = self.settings.fit_bytes or sum(planned.bytes for _settings, planned in self.pieces)
        return round(2.2 * pictures + samples) + 1_000_000

    def make(self) -> tuple[media.Clip, Path]:
        for text in (self.fitted, *self.pieces[0][1].notes, *self.chosen.notes):
            if text:
                self.tell(text)
        if self.whole_clip.subtitles or self.whole_clip.chapters:
            self.tell(texts.SUBTITLES_CHAPTERS_LEFT)
        lengths = [planned.seconds for _settings, planned in self.pieces]
        whole, limit = self.seconds, self.settings.fit_bytes
        ways = self._ways(self.kbps)
        weights = [run_.weight * length for length, runs in zip(lengths, ways) for run_ in runs]
        meter = Meter(self.progress, [*weights, _SOUND * whole, _MUX * whole, _CHECK * whole])
        counts = self._pictures(ways, meter, 0)
        until = self._sound(counts, meter.step(-3))
        result = self._together(counts, until, meter.step(-2))
        if limit and result.stat().st_size > limit:         # once more, with fewer bits for the pictures
            made = result.stat().st_size
            kbps = fit.corrected(self.kbps, made, limit, whole)
            if fit.hopeless(kbps, self.size, self.fps, self.settings.codec):
                raise ConversionError(texts.CHECK_TOO_BIG.format(made=megabytes(made), wanted=megabytes(limit)))
            counts = self._pictures(self._ways(kbps), None, 0)
            result = self._together(counts, until, None)
        shown = float(sum(counts) / self.fps)
        made = check(result, seconds=until, picture_seconds=shown, sound_seconds=until if self.sounds else None, size=self.size,
                     sound=bool(self.sounds), most_bytes=limit, part=True, progress=meter.step(-1), cancel=self.cancel, log=self.log)
        stored = len(media.packets(result, made.video.index, cancel=self.cancel))
        if stored != sum(counts):
            raise TooShort(float(stored / self.fps), shown)
        return made, result

    def _ways(self, kbps: int | None) -> list[tuple[Run, ...]]:
        return [planned.rebuild(kbps) if kbps else planned.runs for _settings, planned in self.pieces]

    def _pictures(self, ways, meter: Meter | None, step: int) -> list[int]:
        """Encode every piece; how many pictures each became."""
        counts = []
        for number, runs in enumerate(ways):
            planned = self.pieces[number][1]
            made = self._piece(number, runs, meter, step)
            step += len(runs)
            wanted = planned.seconds if planned.picture_seconds is None else planned.picture_seconds
            if made / self.fps < wanted - max(_A_WHILE, _FEW / float(self.fps)) or not made:
                raise Damaged(planned.start + float(made / self.fps))
            counts.append(made)
        return counts

    def _piece(self, number: int, runs, meter: Meter | None, step: int) -> int:
        """Encode one piece; how many pictures it became."""
        wanted, planned = self.pieces[number]
        job, report = _Job(self.clip, wanted, self.workspace, self.name, self.tell, None, self.cancel, self.log), Report()
        for turn, one in enumerate(runs):
            report = job._run(one, planned, meter.step(step + turn) if meter else None)
        job._judge_damage(report, planned)
        piece = self.workspace / f'piece-{number}.{planned.format}'
        (self.workspace / planned.result).replace(piece)
        return len(media.packets(piece, 0, cancel=self.cancel))

    def _sound(self, counts: list[int], advance) -> float:
        """The samples of all parts; how long the whole lasts. Only at the very end the sound may go on after the last picture."""
        until, last, pictures, done = 0.0, len(counts) - 1, 0, 0.0
        for number, ((wanted, planned), count) in enumerate(zip(self.pieces, counts)):
            begins = until
            pictures += count
            until = float(pictures / self.fps)
            if number == last and self.sounds and planned.picture_seconds is not None and planned.picture_seconds < planned.seconds:
                heard = [sound.track.start + sound.track.seconds - planned.start for sound in self.sounds if sound.track.seconds is not None]
                until = max(until, begins + min(planned.seconds, max(heard, default=0.0)))
            self._samples(wanted, planned)
            for index, sound in enumerate(self.sounds):
                sound.add(self.workspace / f'raw-{index}.pcm', until)
            done += planned.seconds
            advance(done / self.seconds * 100)
        return until

    def _samples(self, wanted: Settings, planned: Plan):
        """The sound of one part, as it is heard with its pictures: gaps become silence, and it begins at 0."""
        part = _part(self.clip, wanted, picture.steady_rate(self.clip.video))
        there = [(index, sound) for index, sound in enumerate(self.sounds)
                 if sound.track.start < part.start + planned.seconds
                 and (sound.track.seconds is None or sound.track.start + sound.track.seconds > part.start)]
        if not there:
            return
        begin = part.start - part.read_from
        args = _read_args(self.clip, part, {sound.track.index for _index, sound in there}, part.read_from)
        for index, sound in there:
            cut = f'atrim=start={begin:.6f},asetpts=PTS-{begin:.6f}/TB,' if begin else ''
            args += ['-map', f'0:{sound.track.index}', '-filter:a:0', f'{cut}aresample={RATE}:async=1:first_pts=0,aformat=sample_fmts=s16:'
                     f'channel_layouts={sound.layout}', '-t', f'{planned.seconds:.6f}', '-c:a', 'pcm_s16le', '-f', 's16le', f'raw-{index}.pcm']
        self._ffmpeg(args, planned.seconds)

    def _together(self, counts: list[int], until: float, advance) -> Path:
        lines = ['ffconcat version 1.0']
        for number, ((_wanted, planned), count) in enumerate(zip(self.pieces, counts)):         # every length is said: the next one starts there
            lines += [f'file piece-{number}.{planned.format}', f'duration {float(count / self.fps):.6f}']
        (self.workspace / 'pieces.txt').write_text('\n'.join(lines) + '\n', 'utf-8')
        container = self.settings.format
        args = ['-protocol_whitelist', 'file,pipe', '-f', 'concat', '-safe', 0, '-i', 'pieces.txt']
        for sound in self.sounds:
            args += ['-f', 's16le', '-ar', RATE, '-ch_layout', sound.layout, '-i', sound.path.name]
        args += [*source(self.clip.path), '-map', '0:v:0', '-c:v', 'copy', *codecs.tag(self.settings.codec, container)]
        first = next((number for number, sound in enumerate(self.sounds) if sound.track.default), 0)       # the one that plays by itself
        for number, sound in enumerate(self.sounds):
            kind = 'opus' if self.settings.sound == 'opus' or container == 'webm' else 'aac'
            args += ['-map', f'{number + 1}:a', *tracks.encoder(kind, sound.channels, tracks.kbps(sound.channels, self.sound_kbps), number)]
            args += [f'-disposition:a:{number}', 'default' if number == first else 0]
            for key, words in (('language', sound.track.language), ('title', sound.track.title)):
                args += [f'-metadata:s:a:{number}', f'{key}={words}'] if words else []
        result = self.workspace / f'whole.{container}'
        args += [*tracks.other_args(tracks.Tracks((), (), (), ()), container, source=len(self.sounds) + 1), '-map_chapters', -1,
                 *(['-movflags', '+faststart'] if container in ('mp4', 'mov') else []), result.name]
        self._ffmpeg(args, until, advance)
        return result

    def _ffmpeg(self, args, seconds: float, advance=None):
        try:
            run(args, seconds=seconds, progress=advance, cancel=self.cancel, log=self.log, cwd=self.workspace)
        except ProcessFailed as error:
            raise explain(error, self.clip.path, with_ending(self.name, self.settings.format)) from error
