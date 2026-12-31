"""Fetching Whisper and taking it away: with small stand-in files, never from the internet."""
import hashlib
import io
import ssl
import threading
import urllib.error
import zipfile
from types import SimpleNamespace

import pytest

from core.errors import Cancelled
from core.proc import CancelToken
from tools.subtitles import engine, texts


def archive():
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as bundle:
        for name in ('Release/whisper-cli.exe', 'Release/whisper-vad-speech-segments.exe', 'Release/whisper.dll', 'Release/ggml-base.dll',
                     'Release/whisper-server.exe', 'Release/SDL2.dll', '../../ggml-evil.dll'):
            bundle.writestr(name, name)
    return data.getvalue()


@pytest.fixture
def web(monkeypatch):
    """Small files instead of the real ones. ``web.answers``: {address: bytes, or a problem to raise}."""
    contents = {'small': b's' * 700_000, 'turbo': b't' * 900_000, 'silence': b'v' * 1000, 'programs': archive()}

    def small(file, name):
        return engine.File(file.name, file.url, len(contents[name]), hashlib.sha256(contents[name]).hexdigest(), file.exact)
    monkeypatch.setattr(engine, 'MODELS', {name: small(file, name) for name, file in engine.MODELS.items()})
    monkeypatch.setattr(engine, 'SILENCE', small(engine.SILENCE, 'silence'))
    monkeypatch.setattr(engine, 'WINDOWS', small(engine.WINDOWS, 'programs'))
    monkeypatch.setattr(engine.system, 'IS_WINDOWS', True)
    made = SimpleNamespace(asked=[], starts=SimpleNamespace(returncode=0, stdout='usage: whisper', stderr=''))
    made.answers = {engine.MODELS['small'].url: contents['small'], engine.MODELS['turbo'].url: contents['turbo'],
                    engine.SILENCE.url: contents['silence'], engine.WINDOWS.url: contents['programs']}

    def answer(url, cancel=None):
        made.asked.append(url)
        found = made.answers[url]
        if isinstance(found, Exception):
            raise found
        return io.BytesIO(found)
    monkeypatch.setattr(engine, '_open', answer)
    monkeypatch.setattr(engine.proc, 'run', lambda *args, **kwargs: made.starts)
    return made


def nothing_left():
    return not engine.folder().exists()


def test_everything_is_pinned():
    for file in (*engine.MODELS.values(), engine.SILENCE, engine.WINDOWS):
        assert file.url.startswith('https://') and '/main/' not in file.url and 'latest' not in file.url
        assert len(file.sha256) == 64 and file.size > 100_000


def test_nothing_is_fetched_by_asking(web):
    assert [file.name for file in engine.missing('small')] == [engine.MODELS['small'].name, engine.SILENCE.name, engine.WINDOWS.name]
    assert engine.models() == () and engine.size() == 0 and web.asked == [] and nothing_left()
    with pytest.raises(engine.EngineProblem, match=texts.NOT_FETCHED):
        engine.ready('small')


def test_fetch_use_and_remove(web):
    told = []
    engine.fetch('small', progress=told.append)
    ready = engine.ready('small')
    assert ready.whisper.is_file() and ready.detector.is_file() and ready.model.is_file() and ready.silence.is_file()
    assert told[-1] == 100 and told == sorted(told)
    kept = {path.name for path in ready.whisper.parent.iterdir()}
    assert {'whisper-cli.exe', 'whisper-vad-speech-segments.exe', 'whisper.dll', 'ggml-base.dll', 'ggml-evil.dll'} <= kept
    assert not kept & {'whisper-server.exe', 'SDL2.dll'}                    # (what is not needed, and no path out of the folder)
    assert not list(engine.folder().parent.parent.rglob('ggml-evil.dll'))[1:]
    assert not list(engine.folder().glob(engine.WORK + '*'))
    web.asked.clear()
    engine.fetch('small')
    assert web.asked == []
    engine.fetch('turbo')
    assert web.asked == [engine.MODELS['turbo'].url] and engine.models() == ('small', 'turbo')
    engine.remove('small')
    assert engine.models() == ('turbo',) and engine.ready('turbo')
    engine.remove('turbo')                                                  # the last one takes the programs along
    assert nothing_left()


@pytest.mark.parametrize(('trouble', 'said', 'logged'), [
    (b'x' * 1000, 'damaged or changed', 'another SHA-256'), (b'x' * 5000, 'damaged or changed', 'larger than'),
    (b'v' * 10, 'broke off', 'ended after 10 of 1000 bytes'), (urllib.error.HTTPError('', 503, '', {}, None), 'has a problem', 'answer 503'),
    (urllib.error.URLError('no'), 'broke off', 'URLError'), (ssl.SSLError(), 'broke off', 'SSLError'),
    (TimeoutError(), 'broke off', 'TimeoutError'), (ConnectionResetError(), 'broke off', 'ConnectionResetError')])
def test_a_broken_download_leaves_nothing(web, trouble, said, logged):
    """Plain words for the person; what a technician needs goes to the log."""
    web.answers[engine.SILENCE.url] = trouble
    log = []
    with pytest.raises(engine.EngineProblem, match=said):
        engine.fetch('small', log=log.append)
    assert nothing_left()
    line, = log
    assert logged in line and 'huggingface.co' in line


def test_stopping_leaves_nothing(web):
    token = CancelToken()
    with pytest.raises(Cancelled):
        engine.fetch('small', progress=lambda percent: token.cancel(), cancel=token)
    assert nothing_left()


def test_what_was_there_stays_when_the_next_download_breaks(web):
    engine.fetch('small')
    web.answers[engine.MODELS['turbo'].url] = b''
    with pytest.raises(engine.EngineProblem):
        engine.fetch('turbo')
    assert engine.models() == ('small',) and engine.ready('small') and not list(engine.folder().glob(engine.WORK + '*'))


def test_programs_that_do_not_start_are_not_kept(web):
    web.starts.returncode = 0xC0000135
    with pytest.raises(engine.EngineProblem, match='does not start'):
        engine.fetch('small')
    assert nothing_left()


def test_no_room(web, monkeypatch):
    monkeypatch.setattr(engine.shutil, 'disk_usage', lambda _path: SimpleNamespace(free=1000))
    with pytest.raises(engine.EngineProblem, match='free space'):
        engine.fetch('small')
    assert web.asked == []


def test_leftovers_of_a_crash_are_swept_away_and_half_a_folder_is_replaced(web):
    engine.fetch('small')
    (engine.folder() / (engine.WORK + 'old')).mkdir()
    ready = engine.ready('small')
    ready.whisper.unlink()
    assert engine.missing('small') == (engine.WINDOWS,)
    engine.fetch('small')
    assert engine.ready('small').whisper.is_file() and not list(engine.folder().glob(engine.WORK + '*'))


def test_a_mac_without_the_programs_says_so(web, monkeypatch, tmp_path):
    monkeypatch.setattr(engine.system, 'IS_WINDOWS', False)
    monkeypatch.setattr(engine, 'MAC_PROGRAMS', tmp_path / 'mac')
    assert not engine.can_run()
    (tmp_path / 'mac').mkdir()
    for name in (engine.WHISPER, engine.DETECTOR):
        (tmp_path / 'mac' / name).touch()
    assert engine.can_run() and engine.WINDOWS not in engine.missing('small')


def test_two_that_want_it_at_once_fetch_it_once(web, monkeypatch):
    """The setup window and "Write from speech": the second one waits and finds it there. Nothing is removed meanwhile."""
    begun, go, answer, ended = threading.Event(), threading.Event(), engine._open, []

    def slow(url, cancel=None):
        begun.set()
        assert go.wait(10)
        return answer(url)
    monkeypatch.setattr(engine, '_open', slow)
    both = [threading.Thread(target=lambda: ended.append(engine.fetch('small'))) for _ in range(2)]
    both[0].start()
    assert begun.wait(10)
    both[1].start()
    token = CancelToken()
    token.cancel()
    with pytest.raises(Cancelled):                          # who waits can be stopped
        engine.fetch('small', cancel=token)
    with pytest.raises(engine.EngineProblem, match='being downloaded right now'):
        engine.remove()
    go.set()
    for thread in both:
        thread.join(10)
    assert len(ended) == 2 and len(web.asked) == 3 and engine.ready('small')
