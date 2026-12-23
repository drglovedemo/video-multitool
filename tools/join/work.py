"""Making the joined video. Sources are only ever read; the result gets its name after it was checked.

- Copied: ffmpeg puts the stored pictures (and sound) one after the other. Every stored picture of the result is then compared
  with those of the clips.
- Converted: every clip becomes a piece of the same shape, its picture encoded once; the pieces are then copied together. Sound is
  kept as plain samples, cut or filled up to exactly the length of its clip's pictures, and encoded once as a whole. So sound and
  picture cannot drift apart, however many clips there are.
"""
from __future__ import annotations

import math
from contextlib import nullcontext
from pathlib import Path

from core import media
from core.encode import Made, check, engine, picture
from core.encode.checks import decode
from core.encode.codecs import software, tag
from core.encode.cut import container_for
from core.encode.damage import first_damage, is_serious, lost_seconds
from core.encode.plan import counted_from_start
from core.encode.problems import TooShort, clock, in_words
from core.encode.progress import Meter
from core.encode.run import explain, run, source
from core.errors import ConversionError, FileProblem, ProcessFailed

from . import plan, texts
from .plan import CONVERT, COPY, ClipProblem, Decision, Look, Shape

FOLDER = 'Joined'
RATE = 48000                # Hz of the samples in between
_KBPS = 256                 # sound made anew, for stereo
_MUX, _CHECK, _PROOF = 0.04, 0.12, 0.15     # work beside the encoding, as a share of the length
_BITS = 0.12                # per pixel for H.264 in high quality: a guess, for the room it takes
_MATRIX = {'bt470bg': 'bt601', 'smpte170m': 'bt601', 'bt2020nc': 'bt2020', 'bt2020c': 'bt2020'}      # as ``scale`` says it
# Only the pictures themselves, in one common form, where the kind of file and so the wrapping around them changes.
_PLAIN = {'h264': 'h264_mp4toannexb,filter_units=pass_types=1-5', 'hevc': 'hevc_mp4toannexb,filter_units=pass_types=0-31'}


class NotTheSame(ConversionError):
    """Joined as they are, the clips did not come out right: they have to be converted."""


@in_words
def join(looks: list[Look], decision: Decision, guard, folder: str, name: str, *, progress=None, notice=None, cancel=None,
         publish=nullcontext, log=None) -> Made:
    """Make one video of these clips, in this order, as ``plan.decide`` said. The other arguments are those of ``encode.make``.
    ClipProblem when one clip is the reason that nothing was made; NotTheSame when a copy is no copy."""
    if len(looks) < 2:
        raise ConversionError(texts.TOO_FEW)
    for number, one in enumerate(looks):
        if not one.clip.current():
            raise ClipProblem(number, texts.CHANGED)
        if decision.how == CONVERT and (why := plan.unplayable(one.clip)):
            raise ClipProblem(number, why)
    guard.check_room(room(looks, decision))
    notes = list(decision.notes)
    for text in notes:
        if notice is not None:
            notice(text)
    with guard.workspace(folder) as workspace:
        job = _Job(looks, decision.shape, workspace, progress, cancel, log, notes)
        result, made = job.converted() if decision.how == CONVERT else job.copied(sound_too=decision.how == COPY)
        with publish():
            path = guard.finalize(result, guard.folder(folder), name + result.suffix, source=looks[0].clip.path, kind='joined',
                                  cancel=cancel)
    if progress:
        progress(100.0, 0.0)
    return Made(Path(path), made.size, made.seconds, tuple(notes))


def seconds_of(looks) -> float:
    return sum(one.seconds for one in looks)


def expected(looks, decision: Decision) -> int:
    """About how big the result will be, in bytes."""
    if decision.how != CONVERT:
        return sum(one.clip.size for one in looks)
    shape, seconds = decision.shape, seconds_of(looks)
    picture_bytes = shape.size[0] * shape.size[1] * float(shape.fps) * _BITS * (0.6 if shape.hdr else 1.0) * seconds / 8
    return round(min(picture_bytes, 1.5 * sum(one.clip.size for one in looks)) + _KBPS * 125 * seconds * shape.sounds)


def room(looks, decision: Decision) -> int:
    """The most the workspace holds at one moment: the pieces, the samples of the sound and the result."""
    samples = 0 if decision.how == COPY else seconds_of(looks) * RATE * 2 * decision.shape.channels * decision.shape.sounds
    return round(expected(looks, decision) * (2.2 if decision.how == CONVERT else 1.1) + samples) + 1_000_000


def chain(clip: media.Clip, shape: Shape, begins: float = 0.0, hold: float = 0.0) -> str:
    """The filters that bring a clip's picture to the shape. ``begins``: ``Look.begins``; ``hold``: its last picture stays so
    many seconds longer."""
    video = clip.video
    stream = next(stream for stream in clip.info['streams'] if stream['index'] == video.index)
    colours = picture.colours(video, stream, keep_wide=bool(shape.hdr))
    if colours.convert and 'zscale' not in engine().filters:
        from core.encode import texts as encode_texts
        raise ConversionError(encode_texts.NO_HDR_FILTER)
    transfer = {'pq': 'smpte2084', 'hlg': 'arib-std-b67'}.get(shape.hdr)
    wanted = picture.Colours('bt2020nc', 'bt2020', transfer) if transfer else picture.Colours('bt709', 'bt709', 'bt709')
    before = _MATRIX.get(colours.source_matrix, colours.source_matrix)
    after = before if colours.convert else _MATRIX.get(wanted.matrix, wanted.matrix)
    size = plan.fit((video.width, video.height), shape.size)
    parts = ['bwdif=mode=send_frame:parity=auto:deint=interlaced'] if video.interlaced else []
    if begins:
        parts.append(f'setpts=PTS-{begins:.6f}/TB')
    parts.append(f'fps={shape.fps}:start_time=0')
    if hold:
        parts.append(f'tpad=stop_mode=clone:stop_duration={hold:.6f}')
    parts += [f'scale={size[0]}:{size[1]}:in_color_matrix={before}:out_color_matrix={after}:out_range=tv', *colours.convert,
              f'format={"yuv420p10le" if shape.hdr else "yuv420p"}']
    if size != shape.size:
        parts.append(f'pad={shape.size[0]}:{shape.size[1]}:-1:-1:black')
    if not shape.screen:            # the encoder would write it into the head of the piece, and the heads have to be alike
        parts += ['sidedata=mode=delete:type=MASTERING_DISPLAY_METADATA', 'sidedata=mode=delete:type=CONTENT_LIGHT_LEVEL']
    return ','.join([*parts, 'setsar=1', wanted.tags()])


class _Sound:
    """The samples of one sound track of the result, clip after clip, in a file."""

    def __init__(self, path: Path, channels: int):
        self.path, self._frame, self.frames = path, 2 * channels, 0
        path.touch()

    def add(self, samples: Path | None, until: float):
        """The next clip's sound, cut or filled up with silence so that the whole now ends at ``until`` seconds."""
        wanted = (round(until * RATE) - self.frames) * self._frame
        self.frames += wanted // self._frame
        with self.path.open('ab') as target:
            if samples is not None and samples.exists():
                with samples.open('rb') as piece:
                    while wanted and (block := piece.read(min(wanted, 1 << 20))):
                        target.write(block)
                        wanted -= len(block)
                samples.unlink()
            while wanted:
                block = min(wanted, 1 << 20)
                target.write(bytes(block))
                wanted -= block


class _Job:
    def __init__(self, looks, shape: Shape, workspace: Path, progress, cancel, log, notes: list):
        self.looks, self.shape, self.workspace, self.notes = looks, shape, workspace, notes
        self.progress, self.cancel, self.log = progress, cancel, log
        self.sounds = [_Sound(workspace / f'sound-{number}.pcm', shape.channels) for number in range(shape.sounds)]

    def _run(self, args, meter, seconds, number: int | None = None):
        """One ffmpeg run; ``number``: the clip that is to blame when it fails."""
        try:
            return run(args, seconds=seconds, progress=meter, cancel=self.cancel, log=self.log, cwd=self.workspace)
        except ProcessFailed as error:
            path = self.looks[number or 0].clip.path
            problem = explain(error, path, texts.TITLE)
            if number is None or isinstance(problem, FileProblem) and path.is_file():
                raise problem from error
            raise ClipProblem(number, problem) from error

    # ----- copied -----
    def copied(self, sound_too: bool):
        lengths = [one.seconds for one in self.looks]
        whole = sum(lengths)
        meter = Meter(self.progress, [*([] if sound_too else [_MUX * length for length in lengths]), whole * _PROOF,
                                      *(_PROOF * length for length in lengths), whole * _PROOF, whole * _CHECK])
        step = 0
        if not sound_too:
            until = 0.0
            for step, one in enumerate(self.looks, 1):
                until += one.seconds
                self._samples(step - 1, until, meter.step(step - 1))
        first = self.looks[0].clip
        container = container_for(first)
        result = self.workspace / f'result.{container}'
        try:
            self._run(self._copy_args(result, container, lengths, sound_too), meter.step(step), whole)
        except FileProblem:
            raise
        except ConversionError as error:
            raise NotTheSame(texts.NOT_THE_SAME) from error
        self._prove(result, container, meter, step + 1)
        try:
            made = check(result, seconds=whole + self.looks[0].begins, picture_seconds=whole - lengths[-1] + self.looks[-1].shown,
                         size=(first.video.width, first.video.height), sound=bool(self.shape.sounds), read_through=False,
                         cancel=self.cancel, log=self.log)
        except ConversionError as error:
            raise NotTheSame(texts.NOT_THE_SAME) from error
        report = decode(made, progress=meter.step(-1), cancel=self.cancel, log=self.log)
        if report.lost_from is not None:            # it is in the clip just the same
            number = self._clip_at(report.lost_from)
            if is_serious(lost_seconds(made, report), whole):
                raise ClipProblem(number, texts.UNREADABLE)
            self._small_damage(number, None)
        return result, made

    def _clip_at(self, seconds: float) -> int:
        for number, one in enumerate(self.looks):
            seconds -= one.seconds
            if seconds < 0:
                return number
        return len(self.looks) - 1

    def _copy_args(self, result: Path, container: str, lengths, sound_too: bool) -> list:
        first = self.looks[0].clip
        # Every clip's first picture comes right after the last one of the clip before: a file that begins a moment earlier than its
        # picture is laid that moment over the end of the other.
        early = [one.begins for one in self.looks[1:]] + [0.0]
        steps = [one.begins + length - begins for one, length, begins in zip(self.looks, lengths, early)]
        self._list('pictures.txt', [(one.clip.path, step, None) for one, step in zip(self.looks, steps)])
        args = ['-copyts', '-auto_convert', 0, *_listed('pictures.txt')]     # sound from before the start stays before it
        if sound_too and first.audio:
            self._list('sounds.txt', _sound_steps(self.looks, steps))
            args += ['-auto_convert', 0, *_listed('sounds.txt'), '-map', f'0:{first.video.index}']
            for track in first.audio:
                args += ['-map', f'1:{track.index}']
            args += ['-c', 'copy', *_spoken(first.audio)]
        elif sound_too:
            args += ['-map', f'0:{first.video.index}', '-c', 'copy']
        else:
            args += [*self._sound_inputs(), '-map', f'0:{first.video.index}', *self._sound_args(container), '-c:v', 'copy']
        if container in ('mp4', 'mov'):
            args += ['-movflags', '+faststart', '-strict', 'unofficial']       # for Dolby Vision's description
            if 'mov' not in first.container.split(','):
                args += tag(first.video.codec, container)
        return [*args, *self._names(), result.name]

    def _prove(self, result: Path, container: str, meter, step: int):
        """Every stored picture of the clips is in the result, bit for bit, in order, and nothing else is."""
        first = self.looks[0].clip
        kinds = first.container.split(',')
        same = 'mov' in kinds and container in ('mp4', 'mov') or 'matroska' in kinds and container in ('mkv', 'webm')
        form = [] if same else _PLAIN.get(first.video.codec, '')
        form = ['-bsf:v:0', form] if form else []

        def hashes(path, index, number, seconds):
            self._run([*source(path), '-map', f'0:{index}', '-c', 'copy', *form, '-f', 'framehash', '-hash', 'md5', 'hashes.txt'],
                      meter.step(step + number), seconds, number if number < len(self.looks) else None)
            return [line.split(',')[5].strip() for line in (self.workspace / 'hashes.txt').read_text('utf-8').splitlines()
                    if line and line[0] != '#']
        stored = []
        for number, one in enumerate(self.looks):
            stored += hashes(one.clip.path, one.clip.video.index, number, one.seconds)
        if not stored or stored != hashes(result, 'v:0', len(self.looks), seconds_of(self.looks)):
            raise NotTheSame(texts.NOT_THE_SAME)

    # ----- converted -----
    def converted(self):
        lengths = [one.seconds for one in self.looks]
        whole = sum(lengths)
        meter = Meter(self.progress, [*lengths, whole * _MUX, whole * _CHECK])
        pieces, pictures = [], 0
        for number, one in enumerate(self.looks):
            name = f'piece-{number}.mp4'
            made = self._piece(number, one, name, meter.step(number))
            pictures += made
            for track, sound in enumerate(self.sounds):
                sound.add(self.workspace / f'raw-{track}.pcm', float(pictures / self.shape.fps))
            pieces.append((name, float(made / self.shape.fps), None))
        self._list('pictures.txt', pieces)
        result, whole = self.workspace / 'result.mp4', float(pictures / self.shape.fps)
        self._run([*_listed('pictures.txt'), *self._sound_inputs(), '-map', '0:v:0', *self._sound_args('mp4'), '-c:v', 'copy',
                   *tag(self.shape.codec, 'mp4'), '-movflags', '+faststart', *self._names(), result.name],
                  meter.step(len(lengths)), whole)
        made = check(result, seconds=whole, picture_seconds=whole, sound_seconds=whole if self.sounds else None,
                     size=self.shape.size, sound=bool(self.sounds), progress=meter.step(-1), cancel=self.cancel, log=self.log)
        stored = len(media.packets(result, made.video.index, cancel=self.cancel))
        if stored != pictures:
            raise TooShort(float(stored / self.shape.fps), whole)
        return result, made

    def _piece(self, number: int, one: Look, name: str, meter) -> int:
        """Encode one clip; how many pictures it became."""
        clip, shape = one.clip, self.shape
        used = plan.used_sounds(clip, shape.sounds)
        hold = max(0.0, one.seconds - one.shown)
        args = [*counted_from_start(clip, {clip.video.index, *(track.index for track in used)}, 0.0), *source(clip.path), '-map',
                f'0:{clip.video.index}', '-filter:v:0', chain(clip, shape, one.begins, hold), *software(shape.codec, 'high', False),
                *tag(shape.codec, 'mp4'), *(['-dolbyvision', 0] if clip.video.dolby_vision and shape.hdr else []),
                '-map_metadata', -1, '-map_chapters', -1, name, *self._raw(used, one.begins)]
        report = self._run(args, meter, one.seconds, number)
        made = len(media.packets(self.workspace / name, 0, cancel=self.cancel))
        reached = float(made / shape.fps)
        if reached < one.seconds - max(0.5, 3 / float(shape.fps)):
            raise ClipProblem(number, texts.DAMAGED.format(time=clock(reached)), reached)
        self._judge(number, report)
        return made

    def _samples(self, number: int, until: float, meter):
        """The sound of one clip as samples, when only the sound is made anew."""
        clip = self.looks[number].clip
        used = plan.used_sounds(clip, self.shape.sounds)
        if used:
            args = [*counted_from_start(clip, {track.index for track in used}, 0.0), *source(clip.path), *self._raw(used, self.looks[number].begins)]
            self._judge(number, self._run(args, meter, clip.seconds, number))
        for track, sound in enumerate(self.sounds):
            sound.add(self.workspace / f'raw-{track}.pcm' if used else None, until)

    def _raw(self, used, begins: float) -> list:
        args = []
        cut = f'atrim=start={begins:.6f},asetpts=PTS-{begins:.6f}/TB,' if begins else ''
        for number, track in enumerate(used):
            # Gaps are filled with silence and the sound begins at 0, so it stays with the picture.
            args += ['-map', f'0:{track.index}', '-filter:a:0', f'{cut}aresample={RATE}:async=1:first_pts=0,aformat=sample_fmts=s16:'
                     f'channel_layouts={self.shape.layout}', '-c:a', 'pcm_s16le', '-f', 's16le', f'raw-{number}.pcm']
        return args

    def _judge(self, number: int, report):
        """Small damage in a clip is worth a word, more stops the whole."""
        if report.lost_from is None:
            return
        clip = self.looks[number].clip
        at = first_damage(clip, report.lost_from, self.cancel)
        if at > 0 and is_serious(lost_seconds(clip, report), clip.seconds):
            raise ClipProblem(number, texts.DAMAGED.format(time=clock(at)), at)
        self._small_damage(number, at)

    def _small_damage(self, number: int, at: float | None):
        from core.encode import texts as encode_texts
        words = encode_texts.SMALL_DAMAGE if at is None else encode_texts.SMALL_DAMAGE_AT.format(time=clock(at))
        self.notes.append(texts.PROBLEM_AT.format(number=number + 1, problem=words))

    # ----- what both need -----
    def _list(self, name: str, entries):
        """What ffmpeg reads one after the other. Every file's length is said, so the next one starts right there."""
        lines = ['ffconcat version 1.0']
        for path, seconds, end in entries:
            quoted = str(path).replace('\\', '/').replace("'", "'\\''")
            lines += [f"file '{quoted}'", f'duration {seconds:.6f}', *([] if end is None else [f'outpoint {end:.6f}'])]
        (self.workspace / name).write_text('\n'.join(lines) + '\n', 'utf-8')

    def _sound_inputs(self) -> list:
        args = []
        for sound in self.sounds:
            args += ['-f', 's16le', '-ar', RATE, '-ch_layout', self.shape.layout, '-i', sound.path.name]
        return args

    def _sound_args(self, container: str) -> list:
        """Maps and encoders of the sound made anew; the inputs after the pictures."""
        spoken = next((plan.used_sounds(one.clip, self.shape.sounds) for one in self.looks if one.clip.audio), ())
        args, kbps = [], min(510, _KBPS * self.shape.channels // 2)
        for number, track in enumerate(spoken):
            args += ['-map', f'{number + 1}:a', f'-c:a:{number}', 'libopus' if container == 'webm' else 'aac', f'-b:a:{number}',
                     f'{kbps}k']
        return args + _spoken(spoken)

    def _names(self) -> list:
        """Title, chapters and the place belong to one clip, not to the whole."""
        return ['-map_metadata', -1, '-map_chapters', -1]


def _sound_steps(looks, steps) -> list[tuple]:
    """(file, seconds until the next one begins, where its sound stops) for sound that is copied. Stored pieces cannot be cut, and the
    next clip's first piece is from before its start, so each clip leaves out its last ones to make room. What is too much
    or too little (half a piece at most) is carried on to the next clip: a player that just plays piece after piece stays in step too."""
    entries, over = [], 0.0
    for number, (one, step) in enumerate(zip(looks, steps)):
        if number == len(looks) - 1 or not one.piece:
            entries.append((one.clip.path, step, None))
            continue
        space = step + one.lead - looks[number + 1].lead
        ends = min((track.start + track.seconds for track in one.clip.audio if track.seconds is not None), default=step)
        fits, stored = round((space - over) / one.piece), math.ceil((ends + one.lead) / one.piece - 0.1)
        count = max(1, min(fits, stored))
        over = min(one.piece, max(-one.piece, over + count * one.piece - space))
        entries.append((one.clip.path, step, media.clip_zero(one.clip.info) - one.lead + (count - 0.5) * one.piece))
    return entries


def _spoken(tracks) -> list:
    """The languages and names of the sound tracks."""
    return [part for number, track in enumerate(tracks) for key, words in (('language', track.language), ('title', track.title)) if words
            for part in (f'-metadata:s:a:{number}', f'{key}={words}')]


def _listed(name: str) -> list:
    return ['-protocol_whitelist', 'file,pipe', '-f', 'concat', '-safe', 0, '-i', name]
