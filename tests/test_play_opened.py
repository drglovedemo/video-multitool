"""Settings, App, Auto-Play in Player on Double-Click: files opened with the app play at once, or stand ready when it is off.
Nothing is heard: hidden runs open no sound device."""
import json

import pytest

from app import single
from app.window import MainWindow
from conftest import make_clip
from core import settings
from tests.pages import using

pytestmark = pytest.mark.gui


@pytest.fixture
def start(qtbot):
    """Starts the app as ``app.main`` does: with files (it was closed) or without."""
    windows = []

    def begin(*files):
        window = MainWindow(lazy=True)
        qtbot.addWidget(window)
        window.show()
        window.incoming = single.Incoming(held=True)
        window.incoming.ready.connect(window.open_paths)
        window.incoming.add(files)
        window.incoming.release()
        windows.append(window)
        return window
    yield begin
    for window in windows:
        window.close()


@pytest.fixture
def clips(tmp_path):
    return [make_clip(tmp_path / f'{name}.mp4', seconds=20) for name in 'ab']


def player(window, qtbot, name, playing):
    """Wait until this file is open in Player, and see whether it plays."""
    session = window.tool_widgets['player'].session
    qtbot.waitUntil(lambda: session.clip is not None and session.current.name == name and not session.opening
                    and session.player.playing is playing and (not playing or session.player.position > 0), timeout=20000)
    qtbot.wait(300)
    assert session.player.playing is playing and window.current_id() == 'player'
    return session


@using('player')
def test_an_opened_file_plays_when_the_app_was_closed_and_when_it_is_open(start, qtbot, clips):
    window = start(clips[0])
    session = player(window, qtbot, 'a.mp4', True)
    window.incoming.add([clips[1]], started=1.0)                # a later double-click, while the first one plays
    player(window, qtbot, 'b.mp4', True)
    session.pause()
    window.incoming.add([clips[1]], started=9.0)                # the open one once more
    player(window, qtbot, 'b.mp4', True)


@using('player')
def test_switched_off_an_opened_file_stands_ready(start, qtbot, clips):
    window = start()
    window.settings_page.player.play_opened.setChecked(False)
    window.incoming.add([clips[0]])
    player(window, qtbot, 'a.mp4', False)
    assert settings.current().get(settings.PLAY_OPENED) is False
    assert player(start(clips[1]), qtbot, 'b.mp4', False).position == 0         # the next start


@using('player')
def test_a_dropped_file_does_not_play(start, qtbot, clips):
    window = start()
    window.show_tool('player')
    window.take_files([clips[0]])
    player(window, qtbot, 'a.mp4', False)


@using('player')
def test_it_plays_once_the_setup_has_brought_the_programs(start, qtbot, clips, monkeypatch):
    window = start()
    taken = []
    monkeypatch.setattr(window, 'take_files', lambda paths, first, play, rest=False: taken.append((paths, play)))
    window._show_programs(['ffprobe'])
    window.open_paths(clips[:1])
    window._show_programs(['ffprobe'])
    assert taken == [(clips[:1], True)]
    window._show_programs([])
    window._show_programs([])
    assert taken == [(clips[:1], True)] * 2


@using('player')
def test_it_is_on_for_settings_saved_before_it_was_there(tmp_path):
    saved = tmp_path / 'old.json'
    saved.write_text(json.dumps({'appearance': 'dark'}), 'utf-8')
    assert settings.Settings(saved).get(settings.PLAY_OPENED) is True
