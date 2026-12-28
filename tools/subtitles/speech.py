"""Speech to subtitles, on this computer: the video's sound, the silence detector, then Whisper. No Qt.

Both programs are whisper.cpp's own (``engine.py`` fetches them). Nothing here uses the internet.
"""
from __future__ import annotations

import os
import re
import wave
from pathlib import Path

from core import encode, proc
from core.encode.progress import Meter
from core.encode.run import explain, source
from core.errors import ConversionError, MediaError, ProcessFailed, any_file_problem
from core.subtitles.cues import Words

from . import engine, heard, texts
from .heard import Stretch

RATE = 16000                        # what Whisper listens to
THREADS = max(1, min(6, (os.cpu_count() or 4) - 2))
AGAIN = 4                           # times a piece with a gap is heard again, in ever smaller parts
SOUND_SHARE, DETECT_SHARE = 6, 10   # percent of the bar, before Whisper begins
FIRST_SHARE = 80                    # and when it has heard everything once; each time it hears something again takes half of the rest
_SEGMENT = re.compile(r'^Speech segment \d+: start = ([\d.]+), end = ([\d.]+)')
_SAVED = re.compile(r"saving output to '.*\.json'")
_PERCENT = re.compile(r'progress =\s*(\d+)%')
_LANGUAGE = re.compile(r'auto-detected language: (\w+)')


def write(clip, model: str, folder: Path, *, language: str = '', detector: bool = True, track: int = 0, progress=None,
          cancel=None, log=None) -> tuple[Words, str]:
    """The lines of what is said in ``clip`` and the language ('en'). ``language``: '' lets Whisper find out. ``detector``: look for
    speech first. ``track``: which of the sound tracks. ``folder``: a workspace for the sound; an hour takes about 200 MB there while this runs."""
    if not clip.audio:
        raise MediaError(texts.NO_SOUND)
    tell = progress or (lambda percent, left=None: None)
    programs = engine.ready(model)
    try:
        sound = _sound(clip, track, folder, lambda percent, left=None: tell(percent * SOUND_SHARE / 100), cancel, log)
        if detector:
            stretches = find(programs, sound, cancel)
            if not stretches:
                raise MediaError(texts.NOBODY_SPEAKS)
            tell(DETECT_SHARE)
            pieces = heard.pack(stretches)
            files = _cut(sound, pieces, folder, 'piece', cancel)
        else:
            pieces, files = None, [sound]
        language = language or _language(programs, files, cancel)
        listened = _listen(programs, files, language, tell, cancel, DETECT_SHARE, FIRST_SHARE if pieces else 99)
        said = _placed(programs, sound, pieces, listened, language, tell, cancel) if pieces else [listened[0]]
    except OSError as error:
        raise any_file_problem(error) from error
    found = heard.lines([word for words in said for word in words])
    if not found:
        raise MediaError(texts.NOBODY_SPEAKS)
    tell(100)
    return Words('srt', found), language


class _Heard:
    """A piece, its words in the seconds of the video, and the two parts it was heard again in."""

    def __init__(self, piece, words):
        self.piece, self.words, self.parts = piece, heard.place(words, piece), []

    def best(self) -> list:
        """What gives more words: the piece as a whole, or its parts."""
        parts = [word for part in self.parts for word in part.best()]
        return parts if heard.letters(parts) > heard.letters(self.words) else self.words


def _placed(programs, sound: Path, pieces, listened, language: str, tell, cancel) -> list:
    """The words of every piece in the seconds of the video. Whisper sometimes stops in the middle of a piece, mostly after something that
    sounds like a goodbye. The detector knows that somebody still speaks there: such a piece is heard again in two parts, and
    these too if need be, also when the first division gave nothing more (Whisper may stop at the same words again)."""
    whole = look = [_Heard(piece, words) for piece, words in zip(pieces, listened)]
    begin = FIRST_SHARE
    for turn in range(AGAIN):
        gaps = [(one, heard.gap(one.piece, one.words)) for one in look if len(one.piece) > 1]
        halves = [(one, half) for one, at in gaps if at is not None for half in heard.divide(one.piece, at)]
        if not halves:
            break
        files = _cut(sound, [half for _, half in halves], sound.parent, f'again{turn}-', cancel)
        look, end = [], (begin + 100) / 2
        for (one, half), words in zip(halves, _listen(programs, files, language, tell, cancel, begin, end)):
            one.parts.append(_Heard(half, words))
            look.append(one.parts[-1])
        begin = end
    return [one.best() for one in whole]


def _sound(clip, track: int, folder: Path, progress, cancel, log) -> Path:
    """One sound track, as Whisper wants it. It begins with the picture: a sound that starts late has silence before it."""
    file = folder / 'sound.wav'
    try:
        encode.run([*source(clip.path), '-map', f'0:{clip.audio[track].index}', '-vn', '-af', f'aresample={RATE}:async=1:first_pts=0', '-ac', '1', '-c:a', 'pcm_s16le',
                    file.name], seconds=clip.seconds, progress=progress, cancel=cancel, log=log, cwd=folder)
    except ProcessFailed as error:
        raise explain(error, clip.path, file.name) from error
    return file


def _run(args, folder: Path, cancel, hear=None) -> list[str]:
    """One of whisper.cpp's programs, below normal priority. Every line it writes is heard, from both of its outputs."""
    said: list[str] = []

    def line(text):
        said.append(text)
        del said[:-4000]
        if hear:
            hear(text)
    if code := proc.stream(args, on_stdout=line, on_stderr=line, cancel=cancel, cwd=folder, gentle=True):
        raise ConversionError(texts.SPEECH_FAILED.format(code=code))
    return said


def find(programs, sound: Path, cancel=None) -> list[Stretch]:
    """Where somebody speaks."""
    found = []

    def hear(line):
        if match := _SEGMENT.match(line):
            start, end = (float(value) / 100 for value in match.groups())
            if end > start:
                found.append(Stretch(start, end))
    _run([programs.detector, '-f', sound.name, '-vm', programs.silence, '-t', '1', '-vmsd', str(heard.PIECE - 1), '-np'], sound.parent, cancel, hear)
    return found


def _cut(sound: Path, pieces, folder: Path, name: str, cancel) -> list[Path]:
    """One small sound file per piece."""
    files = []
    with wave.open(str(sound), 'rb') as whole:
        length = whole.getnframes()
        for number, piece in enumerate(pieces):
            if cancel:
                cancel.check()
            file = folder / f'{name}{number}.wav'
            with wave.open(str(file), 'wb') as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(RATE)
                for stretch in piece:
                    missing = round(stretch.at * RATE) - out.tell()
                    out.writeframes(bytes(2 * max(0, missing)))
                    begin, end = round(stretch.start * RATE), min(round(stretch.end * RATE), length)
                    whole.setpos(min(begin, length))
                    out.writeframes(whole.readframes(max(0, end - begin)))
            files.append(file)
    return files


def _language(programs, files, cancel) -> str:
    """Of the longest pieces, so that one unclear sentence cannot turn a whole film into another language."""
    longest = sorted(files, key=lambda file: -file.stat().st_size)[:3]
    said = _run([programs.whisper, '-m', programs.model, '-t', str(THREADS), '-ng', '-l', 'auto', '-dl', *(file.name for file in longest)],
                longest[0].parent, cancel)
    found = [match[1] for line in said if (match := _LANGUAGE.search(line))]
    if not found:
        raise ConversionError(texts.SPEECH_FAILED.format(code='-'))
    return max(found, key=found.count)


def _listen(programs, files, language: str, tell, cancel, begin: float, end: float) -> list:
    """The words of every file, in its own seconds. The model is loaded once for all of them. ``begin``, ``end``: its part of the bar;
    the time left counts the rest of the bar in."""
    done, exact = 0, ['-nfa', '-dtw', programs.exact] if programs.exact else []

    def report(percent, left):
        at = begin + percent * (end - begin) / 100
        tell(at, left * (100 - at) / (end - at) if left is not None and at < end else None)
    listened = Meter(report).step(0)

    def hear(line):
        nonlocal done
        part = 0
        if _SAVED.search(line):
            done += 1
        elif match := _PERCENT.search(line):
            part = int(match[1]) / 100
        else:
            return
        listened(min(done + part, len(files)) / len(files) * 100)
    # (the names go into a file of their own when there are many: Windows allows 32767 letters for a whole command)
    for first in range(0, len(files), 1000):
        some = files[first:first + 1000]
        _run([programs.whisper, '-m', programs.model, '-t', str(THREADS), '-ng', '-l', language, '-ojf', '-pp', *exact,
              *(file.name for file in some)], files[0].parent, cancel, hear)
    return [heard.words_of(file.with_name(file.name + '.json').read_bytes(), bool(exact))[0] for file in files]
