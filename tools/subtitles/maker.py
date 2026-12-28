"""The work: taking a track out, putting words in, burning them in. No Qt."""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from pathlib import Path

from core import encode, frames, media, proc, safety
from core.encode import tracks
from core.encode.damage import stops_at
from core.encode.progress import Meter
from core.encode.run import explain, source
from core.errors import ConversionError, MediaError, ProcessFailed, any_file_problem
from core.subtitles import cues
from core.subtitles.cues import Cue, Words
from core.words import clock

from . import drawn, fonts, languages, texts

_SAME = 0.05                    # s; how far a moment may be off after a file has counted it its own way
_CUT = 1.0                      # s; less than this gone at the end is not worth a word
_FONT_KINDS = ('.ttf', '.otf', '.ttc')
BURNED = encode.Settings(format='mp4', codec='h264', quality='high', sound='copy')


@dataclass(frozen=True)
class Taken:
    """One track, read. ``carried``: the fonts the video brings along for it."""
    words: Words
    carried: tuple[fonts.Font, ...] = ()


def take(clip, track, folder: Path, *, progress=None, cancel=None, log=None) -> Taken:
    """Read a track of the video. The whole file is gone through, since its words are spread over all of it. ``folder``: a
    workspace; the fonts stay there."""
    if not track.text:
        raise MediaError(texts.MADE_OF_PICTURES)
    kind, codec = ('ass', 'copy') if track.codec in ('ass', 'ssa') else ('vtt', 'copy') if track.codec == 'webvtt' else ('srt', 'copy' if track.codec == 'subrip' else 'subrip')
    name = f'track{track.index}.{kind}'
    dumps, files = [], []
    if kind == 'ass':
        for stream in clip.info.get('streams', ()):
            suffix = Path(str((stream.get('tags') or {}).get('filename', ''))).suffix.lower()
            if stream.get('codec_type') == 'attachment' and suffix in _FONT_KINDS:
                # (never under the name the video states: it could point anywhere)
                file = f'font{stream["index"]}{suffix}'
                dumps += [f'-dump_attachment:{stream["index"]}', file]
                files.append(folder / file)
    try:
        encode.run([*dumps, *source(clip.path), '-map', f'0:{track.index}', '-c:s', codec, name], seconds=clip.seconds,
                   progress=progress, cancel=cancel, log=log, cwd=folder)
        text = (folder / name).read_text('utf-8', 'replace')
    except ProcessFailed as error:
        raise explain(error, clip.path, name) from error
    except OSError as error:
        raise any_file_problem(error) from error
    try:
        words = cues.parse(text, kind)
    except ValueError as error:
        raise MediaError(texts.EMPTY_TRACK) from error
    return Taken(words, tuple(_fonts(files)))


def _fonts(files):
    for file in files:
        try:
            yield fonts.read(file)
        except (OSError, ValueError):           # not a font after all: the app's own takes its place
            continue


# ----- take out -----

def save(clip, words: Words, kind: str, language: str, guard, folder: str) -> Path:
    """Save a track as a file, named so that players find it beside the video."""
    code = languages.short(language)
    name = f'{clip.path.stem}{f".{code}" if code else ""}.{cues.ENDINGS[kind]}'
    with guard.workspace(folder) as workspace:
        file = workspace / f'words.{cues.ENDINGS[kind]}'
        try:
            file.write_bytes(cues.write(words, kind))
        except OSError as error:
            raise any_file_problem(error) from error
        return guard.finalize(file, guard.folder(folder), name, source=clip.path, kind='subtitles')


# ----- a video that was cut off -----

def ends(clip, cancel=None) -> float | None:
    """Where half a download really ends (it still names its whole length); None for a whole video, or when it cannot be told.
    ``stops_at`` leaves short videos and changing frame rates to the encoder, which would come upon the end; here nothing is encoded."""
    if (stop := stops_at(clip, cancel)) is not None:
        return stop
    if not clip.jumps or clip.video.seconds is None:
        return None
    end, zero = clip.video.start + clip.video.seconds, media.clip_zero(clip.info)

    def reached(track, begin=None) -> float | None:
        """The end of the last thing stored from ``begin`` on, or in the whole file."""
        around = None if begin is None else (max(0.0, begin) + zero, end + zero)
        found = [one for one in media.packets(clip.path, track.index, around=around, cancel=cancel) if one.time is not None]
        if clip.video.variable and any(not one.seconds for one in found):
            return None                                 # nobody knows how long its last picture stays
        return max((one.time + one.seconds for one in found), default=0.0)
    near = reached(clip.video, end - 2 * _CUT)
    if near is None or near > end - _CUT:
        return None
    last = reached(clip.video)
    return last if last and last <= end - _CUT else None


def _still_there(clip):
    if not clip.current():
        raise media.gone(clip.path) or MediaError(texts.VIDEO_CHANGED)


# ----- put in -----

_CONTAINERS = {'.mp4': 'mp4', '.m4v': 'mp4', '.mov': 'mov', '.webm': 'webm'}
_NO_COMMANDS = str.maketrans('{}\\', '()/')
_FAMILY = {'mp4': 'mov', 'mov': 'mov', 'webm': 'matroska', 'mkv': 'matroska'}


def container_of(clip) -> str:
    """The same kind of file where it can hold words that can be switched on, else MKV."""
    wanted = _CONTAINERS.get(clip.path.suffix.lower(), 'mkv')
    return wanted if _FAMILY[wanted] in clip.container.split(',') else 'mkv'


def fitting(clip, words: Words, container: str) -> tuple[Words, tuple[str, ...]]:
    """The words as this file can hold them, and what the user should know."""
    notes, last = [], clip.seconds or float('inf')
    late = sum(cue.start >= last for cue in words.cues)
    if late == len(words.cues):
        raise MediaError(texts.ALL_LATE)
    if late:
        notes.append(texts.SOME_LATE.format(count=late))
    if words.kind == 'ass' and container == 'mkv' and not late:
        return words, tuple(notes)
    if words.kind == 'ass':
        notes.append(texts.LOOK_LOST)
    kept = [Cue(cue.start, min(cue.end, last), cue.text) for cue in words.cues if cue.start < last]
    if container in ('mp4', 'mov'):
        kept = drawn.together(kept)
    if container != 'mkv':                  # ffmpeg would take these for commands and leave them out
        kept = [replace(cue, text=cue.text.translate(_NO_COMMANDS)) for cue in kept]
    return replace(words, kind='srt', source='', cues=tuple(kept)), tuple(notes)


def put(clip, words: Words, language: str, guard, folder: str, *, progress=None, cancel=None, log=None) -> encode.Made:
    """The video with the words as one more track, switched on. Picture and sound are the source's, bit for bit."""
    _still_there(clip)
    stop = ends(clip, cancel)
    if stop is not None:
        clip = replace(clip, seconds=stop)
    container = container_of(clip)
    held, notes = fitting(clip, words, container)
    if stop is not None:
        notes = texts.PUT_STOPS.format(time=clock(stop)), *notes
    chosen = tracks.choose(clip, container)
    guard.check_room(round(clip.size * 1.02) + 1_000_000)
    meter = Meter(progress, [0.5, 0.5])
    name = f'{texts.PUT_NAME.format(name=clip.path.stem)}.{container}'
    with guard.workspace(folder) as workspace:
        file = f'words.{held.kind}'
        try:
            (workspace / file).write_bytes(cues.write(held, held.kind))
        except OSError as error:
            raise any_file_problem(error) from error
        result = workspace / f'result.{container}'
        try:
            encode.run(_put_args(clip, chosen, held, file, language, container, result.name), seconds=clip.seconds,
                       progress=meter.step(0), cancel=cancel, log=log, cwd=workspace)
        except ProcessFailed as error:
            raise explain(error, clip.path, name) from error
        made = encode.check(result, sound=bool(chosen.audio), size=(clip.video.width, clip.video.height), read_through=False, cancel=cancel)
        _same_pictures(clip, made, chosen, cancel, log)
        meter.step(1)(60.0)
        _same_words(made, held, workspace, cancel, log)
        path = guard.finalize(result, guard.folder(folder), name, source=clip.path, kind='video', cancel=cancel)
    if progress:
        progress(100.0, 0.0)
    return encode.Made(path, made.size, made.seconds, (*notes, *chosen.notes))


def _put_args(clip, chosen, held: Words, file: str, language: str, container: str, result: str) -> list:
    args = ['-fflags', '+genpts', *source(clip.path), '-i', file, '-map', f'0:{clip.video.index}']
    for track in chosen.audio:
        args += ['-map', f'0:{track.index}']
    args += ['-c', 'copy', *tracks.other_args(chosen, container)]
    number = len(chosen.subtitles)
    codec = {'mp4': 'mov_text', 'mov': 'mov_text', 'webm': 'webvtt'}.get(container, 'copy')
    args += ['-map', '1:0', f'-c:s:{number}', codec, f'-metadata:s:s:{number}', f'language={languages.long(language)}']
    for other in range(number):
        args += [f'-disposition:s:{other}', '0']
    args += [f'-disposition:s:{number}', 'default']
    if container in ('mp4', 'mov'):
        args += ['-movflags', '+faststart', '-strict', 'unofficial']
    return [*args, '-max_interleave_delta', '0', result]


def _hashes(path, clip, log, cancel) -> list[str]:
    """One for the picture and one for each sound, over what is stored."""
    wanted = [clip.video.index, *(track.index for track in clip.audio)]
    found = media.stream_hashes(path, cancel=cancel)
    return [found.get(index, '') for index in wanted]


def _same_pictures(clip, made, chosen, cancel, log):
    """Bit for bit where the kind of file stays the same; else everything is played through once."""
    before = replace(clip, audio=chosen.audio)
    if _FAMILY[container_of(clip)] in clip.container.split(','):
        if _hashes(clip.path, before, log, cancel) != _hashes(made.path, made, log, cancel):
            raise ConversionError(texts.PUT_DIFFERS)
    else:
        encode.check(made.path, seconds=clip.seconds, sound=bool(chosen.audio), may_be_longer=True, tolerance=0.5, cancel=cancel, log=log)


def _same_words(made, held: Words, workspace: Path, cancel, log):
    """The words are read back: all there, at their moments."""
    found = take(made, made.subtitles[-1], workspace, cancel=cancel, log=log).words.cues
    wanted = [cue for cue in held.cues if cue.end - cue.start >= 0.001]

    def plain(text):
        return re.sub(r'</?[ibu]>|\s', '', text)
    if len(found) != len(wanted) or any(abs(a.start - b.start) > _SAME or abs(a.end - b.end) > _SAME or plain(a.text) != plain(b.text)
                                        for a, b in zip(found, wanted)):
        raise ConversionError(texts.PUT_DIFFERS)


# ----- burn in -----

def burn(clip, taken: Taken, style: drawn.Style, guard, folder: str, *, progress=None, cancel=None, log=None) -> encode.Made:
    """The video with the words in its picture. Its own subtitles are left out: they would be shown over them."""
    _still_there(clip)
    if missing := fonts.lacking(drawn.spoken(taken.words), taken.carried):
        raise MediaError(texts.NO_LETTERS.format(letters=' '.join(missing[:12])))
    if clip.seconds and min(cue.start for cue in taken.words.cues) >= clip.seconds:
        raise MediaError(texts.ALL_LATE)
    with guard.workspace(folder) as workspace:
        try:
            wanted = drawn.prepare(workspace, taken.words, style, (clip.video.width, clip.video.height), taken.carried)
        except OSError as error:
            raise any_file_problem(error) from error
        settings = replace(BURNED, filters=(wanted,))
        return encode.make(replace(clip, subtitles=()), settings, guard, folder, texts.BURNED_NAME.format(name=clip.path.stem),
                           progress=progress, cancel=cancel, log=log)


# ----- the still on the page -----

def still(picture: frames.Picture, size: tuple[int, int], taken: Taken, style: drawn.Style, seconds: float, *, cancel=None) -> frames.Picture:
    """``picture``, the frame at this moment, with the words the video would have there. ``size``: the video's."""
    words = taken.words
    if words.kind != 'ass' or style.look != drawn.OWN:          # only what is up now: a film has thousands of lines
        words = replace(words, cues=tuple(cue for cue in words.cues if cue.start <= seconds < cue.end))
        if not words.cues:
            return picture
    with safety.local_workspace() as folder:
        (folder / 'frame.ppm').write_bytes(b'P6 %d %d 255\n' % (picture.width, picture.height) + picture.rgb)
        wanted = drawn.prepare(folder, words, style, size, taken.carried)
        done = proc.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-i', folder / 'frame.ppm', '-vf',
                         f'setpts={seconds + 0.0005:.4f}/TB,{wanted},format=rgb24', '-frames:v', '1', '-f', 'rawvideo', '-'],
                        cancel=cancel, text=False)
    if len(done.stdout) != len(picture.rgb):
        raise ConversionError(texts.PUT_DIFFERS)
    return frames.Picture(picture.width, picture.height, done.stdout)
