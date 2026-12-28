"""Saving: every change in one ffmpeg run from the original, in a workspace, checked, then published. No Qt.

When only the sound changes, or only the turn where a mark in the file can say it, the picture is copied
and loses nothing. Sources are only ever read.
"""
from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

from core import media, proc
from core.encode import picture, texts as encode_texts
from core.encode.checks import check
from core.encode.codecs import software, tag
from core.encode.damage import first_damage, is_serious, lost_seconds, stops_at
from core.encode.engine import engine
from core.encode.make import Made, with_ending
from core.encode.plan import counted_from_start
from core.encode.problems import Damaged, TooShort, clock, in_words
from core.encode.progress import Meter
from core.encode.run import explain, run, source
from core.encode.settings import Settings
from core.encode import tracks
from core.errors import ConversionError, FileProblem, ProcessFailed

from . import logic, texts

SOUND_KBPS = 192
QUALITY = 'high'                # an edit should look like its source
CHECK_WEIGHT, MEASURE_WEIGHT, COPY_WEIGHT = 0.12, 0.15, 0.1
_BITS = 0.15                    # per pixel: only to see whether the drive has room
_SAMPLE_RATE = 48000
_CHAPTERS = 'chapters.txt'
_LISTENED = 600                 # s of each sound that are listened to for the balance of the music
_LOUD = re.compile(r'^\s*I:\s*(-?[\d.]+|-?inf|nan) LUFS', re.M)
_TOLERANCE = 0.5                # s: a new sound this much longer or shorter than the video is said


def listen(clip: media.Clip, song: media.Clip, cancel=None) -> logic.Balance:
    """How loud the video's own sound and the music are."""
    own = tracks.choose(clip, logic.file_format(clip.path)).audio
    main = next((track for track in own if track.default), own[0]) if own else None
    return logic.Balance(None if main is None else _loudness(clip, main, cancel), _loudness(song, song.sound, cancel))


def louder_copy(song: media.Clip, gain: float, seconds: float, folder: Path, cancel=None) -> tuple[media.Clip, float | None]:
    """The song (``seconds`` of it at most) in two channels and ``gain`` times as loud, for the page to play; and how loud that is."""
    path = folder / 'song.flac'
    chain = ['aresample=48000', *logic.both_sides(song.sound.channels), 'aformat=channel_layouts=stereo', *logic.made_louder(gain)]
    run([*source(song.path), '-map', f'0:{song.sound.index}', '-t', f'{seconds:.3f}', '-af', ','.join(chain), '-c:a', 'flac', '-sample_fmt',
         's16', path.name], seconds=min(seconds, song.seconds or seconds), cancel=cancel, cwd=folder)
    copy = media.read(path, cancel=cancel)
    return copy, _loudness(copy, copy.sound, cancel)


def _loudness(clip: media.Clip, track, cancel) -> float | None:
    said: list[str] = []

    def on_stderr(line):
        said.append(line)
        del said[:-40]                      # the figures come last
    code = proc.stream([proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-nostats', '-v', 'info', '-t', _LISTENED, *source(clip.path),
                        '-map', f'0:{track.index}', '-vn', '-sn', '-dn', '-af',
                        ','.join([*logic.both_sides(track.channels), 'ebur128=framelog=quiet']), '-f', 'null', '-'],
                       on_stderr=on_stderr, cancel=cancel, gentle=True)
    text = '\n'.join(said)
    if code:
        raise explain(ProcessFailed(text[-600:]), clip.path, clip.path.name)
    found = _LOUD.findall(text)
    loud = float(found[-1]) if found else -70.0
    return loud if loud > -70 else None


@in_words
def save(clip: media.Clip, choices: logic.Choices, guard, name: str, *, balance: logic.Balance | None = None, progress=None,
         cancel=None, log=None, before_anew=lambda: None) -> Made:
    """Make the adjusted video and put it in the output folder as ``name`` (without the file type). ``balance``: from ``listen``, when
    the page has it already. ``before_anew``: called when the picture could not be copied, before it is made anew instead."""
    if not clip.current():
        clip = media.read(clip.path, cancel=cancel)
    video = clip.video
    if video is None:
        raise ConversionError(encode_texts.NO_PICTURE)
    new = None
    if choices.sound in logic.WITH_FILE:
        new = media.read(choices.new_sound, cancel=cancel)
        if new.sound is None:
            raise ConversionError(texts.NO_SOUND_IN.format(name=Path(choices.new_sound).name))
    if choices.sound == 'music' and balance is None:
        balance = listen(clip, new, cancel)
    stop = stops_at(clip, cancel)
    if stop is not None:
        raise Damaged(stop)
    container = logic.file_format(clip.path)
    with guard.workspace(logic.FOLDER) as workspace:
        job = _Job(clip, choices, new, balance, container, workspace, guard, name, progress, cancel, log)
        # Copying keeps the picture untouched; a file that cannot be copied faultlessly is encoded instead.
        if logic.copied(clip, choices):
            try:
                made, result, notes = job.build(copy=True)
            except FileProblem:
                raise
            except ConversionError:
                before_anew()
                made, result, notes = job.build(copy=False)
        else:
            made, result, notes = job.build(copy=False)
        if cancel is not None:
            cancel.check()
        path = guard.finalize(result, guard.folder(logic.FOLDER), with_ending(name, container), source=clip.path,
                              kind='video', cancel=cancel)
    if progress:
        progress(100.0, 0.0)
    return Made(path, made.size, made.seconds, tuple(notes))


class _Job:
    def __init__(self, clip, choices, new, balance, container, workspace, guard, name, progress, cancel, log):
        self.clip, self.choices, self.new, self.balance, self.container = clip, choices, new, balance, container
        self.workspace, self.guard, self.name = workspace, guard, name
        self.progress, self.cancel, self.log = progress, cancel, log
        video = clip.video
        self.end = (video.start + video.seconds) if video.seconds is not None else clip.seconds

    def build(self, *, copy: bool) -> tuple[media.Clip, Path, list[str]]:
        if not copy:
            self.choices = replace(self.choices, anew=True)     # also after a copy that did not go well
        clip, choices = self.clip, self.choices
        video = clip.video
        chosen = tracks.choose(clip, self.container, sound=choices.sound not in ('mute', 'replace'))
        notes = list(chosen.notes)
        length = logic.result_seconds(self.end, choices)        # of the picture in the result
        size = logic.turned_size(clip, choices.turn) if copy else logic.result_size(clip, choices)
        self.guard.check_room(self._room(copy, size, length))
        level = choices.sound == 'level' and bool(chosen.audio)
        weights = [*([MEASURE_WEIGHT] * len(chosen.audio) if level else []), COPY_WEIGHT if copy else 1.0,
                   1.0 if copy else CHECK_WEIGHT]
        meter = Meter(self.progress, weights)
        measured = [self._measure(track, meter.step(number)) for number, track in enumerate(chosen.audio)] if level else []
        if level and None in measured:
            notes.append(texts.TOO_QUIET)
        codec = video.codec if copy else logic.codec(clip)
        args = self._arguments(chosen, codec, copy, measured, notes)
        result = self.workspace / f'result.{self.container}'
        report = self._run([*args, result.name], length, meter.step(len(weights) - 2))
        made = self._check(result, size, length, chosen, meter.step(len(weights) - 1))
        if copy and made.video.rotation != (video.rotation + choices.turn) % 360:       # half a turn does not show in the size
            raise ConversionError(encode_texts.CHECK_SHAPE)
        if not copy:
            self._judge_damage(report, notes)
        return made, result, notes

    # ----- the command -----
    def _arguments(self, chosen: tracks.Tracks, codec: str, copy: bool, measured: list, notes: list[str]) -> list:
        clip, choices, container = self.clip, self.choices, self.container
        video = clip.video
        used = {video.index, *(track.index for track in (*chosen.audio, *chosen.subtitles)), *chosen.attachments}
        turned = [f'-display_rotation:{video.index}', logic.mark(clip, choices)] if copy and choices.turn % 360 else []
        args = [*counted_from_start(clip, used, 0.0), *turned, *source(clip.path)]
        inputs = 1
        if self.new is not None:
            if choices.sound == 'music':
                args += ['-stream_loop', -1]            # again and again until the video ends
            args += source(self.new.path)
            inputs += 1
        chapters = choices.speed != 1 and clip.chapters
        if chapters:
            (self.workspace / _CHAPTERS).write_text(logic.chapter_file(clip.info.get('chapters') or [], choices.speed),
                                                    encoding='utf-8')
            args += ['-f', 'ffmetadata', '-protocol_whitelist', 'file,pipe', '-i', _CHAPTERS]
        args += ['-map', f'0:{video.index}']
        if copy:
            args += ['-c:v:0', 'copy', *tag(codec, container),
                     *(['-strict', 'unofficial'] if video.dolby_vision else [])]        # for its description
        else:
            args += self._picture(codec, notes)
        args += self._sound(chosen, logic.codec(clip), measured, notes)
        args += tracks.other_args(chosen, container)
        if choices.speed != 1:
            for number in range(len(chosen.subtitles)):
                speed = f'{choices.speed:g}'
                args += [f'-bsf:s:{number}', f'setts=pts=PTS/{speed}:dts=DTS/{speed}:duration=DURATION/{speed}']
        if chapters:
            args += ['-map_chapters', inputs]
        args += ['-max_muxing_queue_size', 4096]
        if container in ('mp4', 'mov'):
            args += ['-movflags', '+faststart']
        return args

    def _picture(self, codec: str, notes: list[str]) -> list:
        clip = self.clip
        video = clip.video
        stream = next(one for one in clip.info['streams'] if one['index'] == video.index)
        if picture.only_dolby_vision(stream):
            raise ConversionError(encode_texts.DOLBY_VISION_ONLY)
        if video.bits > 8:
            engine().deep(codec)                    # asked here once, away from the window: ``logic.deep`` goes by it
        colours = picture.colours(video, stream, keep_wide=logic.deep(clip))
        if colours.convert and 'zscale' not in engine().filters:
            raise ConversionError(encode_texts.NO_HDR_FILTER)
        if video.hdr and colours.convert:
            notes.append(encode_texts.HDR_TO_NORMAL)
        elif video.dolby_vision:
            notes.append(encode_texts.DOLBY_VISION_LEFT)
        # Dolby Vision's extra layer no longer matches a new picture.
        plain = ['-dolbyvision', 0] if video.dolby_vision and logic.deep(clip) and codec == 'hevc' else []
        return ['-filter:v:0', logic.video_chain(clip, self.choices, colours), *software(codec, QUALITY, False),
                *plain, *tag(codec, self.container)]

    def _sound(self, chosen: tracks.Tracks, codec: str, measured: list, notes: list[str]) -> list:
        choices, container = self.choices, self.container
        if choices.sound == 'music':
            return self._music(chosen)
        if self.new is not None:
            return self._new_sound(notes)
        filters = logic.sound_filters(choices)
        as_is = not filters and not measured
        settings = Settings(format=container, codec=codec, sound='copy' if as_is else 'aac', sound_filters=filters)
        args = tracks.sound_args(chosen, settings, SOUND_KBPS, 0.0, None)
        for number, found in enumerate(measured):
            if found is not None:
                place = args.index(f'-filter:a:{number}') + 1
                args[place] += ',' + logic.loudness_apply(found)
        return args

    def _music(self, chosen: tracks.Tracks) -> list:
        """The song under every sound track of the video, or alone where there is none."""
        choices, clip = self.choices, self.clip
        kind = 'opus' if self.container == 'webm' else 'aac'
        count = max((min(8, track.channels or 2) for track in chosen.audio), default=2)
        count = count if count in (6, 8) else 2
        gain = logic.music_gain(self.balance, choices.music)
        args = ['-filter_complex', logic.mix([(track.index, track.channels) for track in chosen.audio],
                                             (self.new.sound.index, self.new.sound.channels), count, choices, gain,
                                             logic.result_seconds(clip.seconds, choices))]
        for number in range(max(1, len(chosen.audio))):
            args += ['-map', f'[mixed{number}]', *tracks.encoder(kind, count, tracks.kbps(count, SOUND_KBPS), number),
                     f'-ar:a:{number}', _SAMPLE_RATE, f'-ac:a:{number}', count]
            if kind == 'opus' and count > 2:
                args += [f'-mapping_family:a:{number}', 1]
        for number, track in enumerate(chosen.audio):       # what ffmpeg does not take along through a mix
            stream = next(one for one in clip.info['streams'] if one['index'] == track.index)
            for key in ('language', 'title'):
                if value := (stream.get('tags') or {}).get(key):
                    args += [f'-metadata:s:a:{number}', f'{key}={value}']
            args += [f'-disposition:a:{number}', 'default' if track.default else 0]
        return args

    def _new_sound(self, notes: list[str]) -> list:
        """The other file's sound, cut at the picture's end or followed by silence up to it."""
        track = self.new.sound
        length = logic.result_seconds(self.end, self.choices)
        opus = self.container == 'webm'
        count = min(2, max(1, track.channels or 2))
        chain = ['aresample=async=1:first_pts=0']
        args = ['-map', f'1:{track.index}', *tracks.encoder('opus' if opus else 'aac', count, tracks.kbps(count, SOUND_KBPS), 0),
                '-ar:a:0', _SAMPLE_RATE, '-ac:a:0', count]
        if length is None:
            args += ['-shortest']
        else:
            chain += ['apad', f'atrim=end={length:.6f}']
            heard = track.seconds or self.new.seconds
            if heard is not None and heard > length + _TOLERANCE:
                notes.append(texts.NEW_SOUND_CUT)
            elif heard is not None and heard < length - _TOLERANCE:
                notes.append(texts.NEW_SOUND_SHORT)
        return [*args, '-filter:a:0', ','.join(chain)]

    # ----- running -----
    def _run(self, args, seconds, advance):
        try:
            return run(args, seconds=seconds, progress=advance, cancel=self.cancel, log=self.log, cwd=self.workspace)
        except ProcessFailed as error:
            raise explain(error, self.clip.path, with_ending(self.name, self.container)) from error

    def _measure(self, track, advance) -> dict | None:
        """How loud a track is (as it will be, after the change of speed). None: silent."""
        chain = ['aresample=async=1:first_pts=0', *logic.sound_filters(self.choices), logic.loudness_measure()]
        seconds = logic.result_seconds(self.clip.seconds, self.choices)
        said: list[str] = []

        def on_stdout(line):
            value = line.partition('out_time_us=')[2]
            if value.isdigit() and seconds:
                advance(min(99.0, int(value) / 1_000_000 / seconds * 100))

        def on_stderr(line):
            said.append(line)
            del said[:-40]                  # the figures come last
        args = [proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-nostats', '-v', 'info', '-progress', 'pipe:1',
                *source(self.clip.path), '-map', f'0:{track.index}', '-vn', '-sn', '-dn', '-af', ','.join(chain),
                '-f', 'null', '-']
        code = proc.stream(args, on_stdout=on_stdout, on_stderr=on_stderr, cancel=self.cancel, gentle=True)
        text = '\n'.join(said)
        begin = text.rfind('{')
        try:
            if code:
                raise ValueError(code)
            found = json.loads(text[begin:text.index('}', begin) + 1])
            float(found['input_i']), float(found['target_offset'])
        except (ValueError, KeyError) as error:
            raise explain(ProcessFailed(text[-600:]), self.clip.path, self.name) from error
        advance(100.0)
        return found if float(found['input_i']) > -70 else None

    # ----- checking -----
    def _check(self, result, size, length, chosen, advance) -> media.Clip:
        clip, choices = self.clip, self.choices

        def lasts(track):
            return None if track is None or track.seconds is None else (track.start + track.seconds) / choices.speed
        if choices.sound == 'music':
            whole = sound_seconds = logic.result_seconds(clip.seconds, choices)
            sound = True
        elif self.new is not None:
            whole, sound_seconds, sound = length, length, True
        else:
            whole = logic.result_seconds(clip.seconds, choices)
            sound_seconds = lasts(chosen.audio[0]) if chosen.audio else None
            sound = bool(chosen.audio)
        try:
            return check(result, seconds=whole, picture_seconds=lasts(clip.video), sound_seconds=sound_seconds,
                         size=size, sound=sound, may_be_longer=choices.speed == 1 and self.new is None, progress=advance,
                         cancel=self.cancel, log=self.log)
        except TooShort as error:
            raise Damaged(error.made * choices.speed) from error        # the source ended before it should

    def _judge_damage(self, report, notes: list[str]):
        if report.lost_from is None:
            return
        at = first_damage(self.clip, report.lost_from * self.choices.speed, self.cancel)
        if at > 0 and is_serious(lost_seconds(self.clip, report), self.clip.seconds):
            raise Damaged(at)
        notes.append(encode_texts.SMALL_DAMAGE_AT.format(time=clock(at)))

    def _room(self, copy: bool, size, length) -> int:
        if copy:
            return round(self.clip.size * 1.1)
        fps = float(logic.output_rate(self.clip))
        return round((size[0] * size[1] * fps * _BITS / 8 + SOUND_KBPS * 125) * (length or 0)) + 1_000_000
