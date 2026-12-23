"""The real Whisper, fetched as the app fetches it (190 MB), on sentences the computer itself speaks into a file (nothing is heard).

    python -m pytest --online -s tools/subtitles/tests/test_real_speech.py

``SPEECH_FOLDER=<folder>`` keeps what was fetched there, so that a second run needs no download."""
import difflib
import os
import re
import sys
import threading
import time
import wave
from pathlib import Path

import pytest

from conftest import ffmpeg
from core import media, proc
from core.errors import Cancelled, MediaError
from core.proc import CancelToken
from tools.subtitles import engine, heard, speech

pytestmark = pytest.mark.online
SENTENCES = ('The last bus to the harbour leaves at ten.', 'Did you bring the blue umbrella?', 'She painted the kitchen door green on Sunday.',
             'We should buy bread, butter and two lemons.', 'Nobody answered the phone this morning.')
PAUSES = (1.5, 3.0, 0.8, 6.0, 1.2)              # seconds before each


def speak(folder: Path) -> list[Path]:
    files = [folder / f'said{number}.wav' for number in range(len(SENTENCES))]
    if sys.platform == 'darwin':
        for file, text in zip(files, SENTENCES):
            proc.run(['/usr/bin/say', '-o', file, '--data-format=LEI16@16000', text], timeout=120)
    elif os.name == 'nt':
        steps = ["$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Speech; $v = New-Object System.Speech.Synthesis.SpeechSynthesizer",
                 "$v.SelectVoiceByHints('NotSet', 'NotSet', 0, 'en-US')",
                 "$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, 'Sixteen', 'Mono')"]
        for file, text in zip(files, SENTENCES):
            steps.append(f"$v.SetOutputToWaveFile('{file}', $f); $v.Speak('{text}')")
        proc.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', '; '.join([*steps, '$v.Dispose()'])], timeout=300)
    else:
        pytest.skip('no voice on this system')
    return files


def loud(data: bytes) -> tuple[int, int]:
    """The first and the last sample that can be heard: voices put silence around what they say."""
    samples = memoryview(data).cast('h')
    heard_ = [at for at in range(0, len(samples), 16) if abs(samples[at]) > 300]
    return heard_[0], heard_[-1]


@pytest.fixture(scope='module')
def film(tmp_path_factory):
    """(the clip, when each sentence begins)"""
    folder = tmp_path_factory.mktemp('spoken')
    begins, sound = [], bytearray()
    for file, pause in zip(speak(folder), PAUSES):
        with wave.open(str(file), 'rb') as said:
            assert (said.getframerate(), said.getsampwidth(), said.getnchannels()) == (speech.RATE, 2, 1)
            data = said.readframes(said.getnframes())
        sound += bytes(2 * round(pause * speech.RATE))
        begins.append((len(sound) // 2 + loud(data)[0]) / speech.RATE)
        sound += data
    with wave.open(str(folder / 'all.wav'), 'wb') as out:
        out.setparams((1, 2, speech.RATE, 0, 'NONE', 'not compressed'))
        out.writeframes(bytes(sound))
    ffmpeg('-f', 'lavfi', '-i', 'color=c=gray:s=160x90:r=10', '-i', folder / 'all.wav', '-t', len(sound) / 2 / speech.RATE,
           '-c:v', 'libx264', '-c:a', 'pcm_s16le', folder / 'film.mkv')
    return media.read(folder / 'film.mkv'), begins


@pytest.fixture(scope='module')
def place(tmp_path_factory):
    return Path(os.environ.get('SPEECH_FOLDER') or tmp_path_factory.mktemp('whisper'))


@pytest.fixture(autouse=True)
def fetched(place, monkeypatch):
    monkeypatch.setattr(engine, 'folder', lambda: place / 'speech')
    engine.fetch('small', log=print)


def plain(text):
    return re.findall(r"[\w']+", text.lower())


def test_the_sentences_are_written_down_at_their_time(film, tmp_path):
    clip, begins = film
    began = time.monotonic()
    words, language = speech.write(clip, 'small', tmp_path)
    print(f'\n{clip.seconds:.0f} s of film in {time.monotonic() - began:.0f} s')
    for cue in words.cues:
        print(f'{cue.start:7.2f} {cue.end:7.2f}  {cue.text!r}')
    said, wanted = plain(' '.join(cue.text for cue in words.cues)), plain(' '.join(SENTENCES))
    assert language == 'en' and difflib.SequenceMatcher(None, wanted, said).ratio() > 0.85
    for begin in begins:
        assert min(abs(cue.start - begin) for cue in words.cues) < 0.3, begin
    assert max(len(row) for cue in words.cues for row in cue.text.split('\n')) <= heard.LETTERS


def test_nothing_is_made_up_where_nobody_speaks(tmp_path):
    ffmpeg('-f', 'lavfi', '-i', 'sine=f=220:d=40', '-f', 'lavfi', '-i', 'anoisesrc=c=pink:a=0.05:d=40', '-filter_complex', 'amix', tmp_path / 'music.wav')
    with pytest.raises(MediaError):
        speech.write(media.read(tmp_path / 'music.wav'), 'small', tmp_path)


def test_stop_ends_the_program_at_once(film, tmp_path):
    token = CancelToken()
    threading.Timer(4, token.cancel).start()
    began = time.monotonic()
    with pytest.raises(Cancelled):
        while True:
            speech.write(film[0], 'small', tmp_path, language='en', cancel=token)
    assert time.monotonic() - began < 8
