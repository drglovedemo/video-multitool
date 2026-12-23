"""Speech to lines with stand-ins for whisper.cpp's programs. The real ones: ``test_real_speech.py``, with --online."""
import json
import wave
from pathlib import Path

import pytest

from conftest import ffmpeg
from core import media
from core.errors import Cancelled, ConversionError, MediaError
from core.proc import CancelToken
from tools.subtitles import engine, speech, texts

PROGRAMS = engine.Programs(Path('whisper'), Path('detector'), Path('model'), Path('silence'), 'small')


@pytest.fixture
def film(tmp_path):
    made = tmp_path / 'film.mkv'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc=s=64x64:r=10', '-f', 'lavfi', '-i', 'sine', '-t', 40, '-c:v', 'libx264', '-c:a', 'aac', made)
    return media.read(made)


@pytest.fixture
def programs(monkeypatch):
    """Speech at 5-7 s and 30-32 s; every file says "Hello there." at its beginning and "And again." 2.4 s in."""
    asked = []

    def run(args, folder, cancel, hear=None):
        if cancel:
            cancel.check()
        asked.append(args)
        if args[0] == PROGRAMS.detector:
            for line in run.speech:
                hear(line)
            return []
        names = [name for name in args if str(name).endswith('.wav')]
        if '-dl' in args:
            return [f'whisper: auto-detected language: {code} (p = 0.9)' for code in ('es', 'en', 'es')][:max(1, len(names))]
        for name in names:
            tokens = [{'text': text, 'offsets': {'from': 0, 'to': 0}, 't_dtw': at} for text, at in run.words]
            (folder / f'{name}.json').write_text(json.dumps({'transcription': [{'tokens': tokens}]}))
            hear('whisper_print_progress_callback: progress =  50%')
            hear(f"output_json: saving output to '{name}.json'")
        return []
    run.speech = ['Speech segment 0: start = 500.00, end = 700.00', 'Speech segment 1: start = 3000.00, end = 3200.00', 'noise']
    run.words = [(' Hello', 0), (' there', 60), ('.', 90), (' And', 240), (' again.', 300)]
    run.asked = asked
    monkeypatch.setattr(speech, '_run', run)
    monkeypatch.setattr(engine, 'ready', lambda model: PROGRAMS)
    return run


def test_lines_begin_where_somebody_speaks(film, programs, tmp_path):
    told = []
    words, language = speech.write(film, 'small', tmp_path, progress=lambda percent, left=None: told.append(percent))
    assert language == 'es' and [(cue.start, cue.text) for cue in words.cues] == [(5, 'Hello there.'), (30, 'And again.')]
    assert told == sorted(told) and told[-1] == 100
    with wave.open(str(tmp_path / 'piece0.wav')) as piece:
        assert piece.getnframes() == round(4.4 * speech.RATE) and piece.getframerate() == speech.RATE and piece.getnchannels() == 1


def test_a_chosen_language_is_not_looked_for(film, programs, tmp_path):
    assert speech.write(film, 'small', tmp_path, language='en')[1] == 'en'
    assert not any('-dl' in args for args in programs.asked)
    assert any(args[args.index('-l') + 1] == 'en' for args in programs.asked if '-l' in args)


def test_without_the_detector_the_whole_sound_is_heard(film, programs, tmp_path):
    words, _ = speech.write(film, 'small', tmp_path, detector=False)
    assert words.cues[0].start == 0 and not any(args[0] == PROGRAMS.detector for args in programs.asked)


def test_nobody_speaks(film, programs, tmp_path):
    programs.words = []
    with pytest.raises(MediaError, match='Nobody'):
        speech.write(film, 'small', tmp_path)
    programs.speech = []
    with pytest.raises(MediaError, match='Nobody'):
        speech.write(film, 'small', tmp_path)


def test_no_sound(programs, tmp_path):
    ffmpeg('-f', 'lavfi', '-i', 'testsrc=s=64x64:r=10', '-t', 1, tmp_path / 'mute.mp4')
    with pytest.raises(MediaError, match=texts.NO_SOUND):
        speech.write(media.read(tmp_path / 'mute.mp4'), 'small', tmp_path)


def test_stop(film, programs, tmp_path):
    token = CancelToken()
    token.cancel()
    with pytest.raises(Cancelled):
        speech.write(film, 'small', tmp_path, cancel=token)


def test_a_program_that_fails_is_said_in_words(monkeypatch, tmp_path):
    monkeypatch.setattr(speech.proc, 'stream', lambda *args, **kwargs: 3)
    with pytest.raises(ConversionError, match='code 3'):
        speech._run(['whisper'], tmp_path, None)
