"""The preparation of Qt's player (core/playback/warm.py)."""
import threading

import pytest
from PySide6.QtCore import QCoreApplication

from core.playback import Player, card, warm
from core.playback.player import _multimedia

pytestmark = pytest.mark.gui


def test_it_happens_once_in_the_background_and_ends(qtbot, monkeypatch):
    monkeypatch.setattr(warm, '_thread', None)
    began = []
    monkeypatch.setattr(warm, '_play_silence', lambda multimedia, real=warm._play_silence: (began.append(threading.current_thread()),
                                                                                             real(multimedia)))
    players = [Player(), Player()]
    qtbot.waitUntil(lambda: warm._thread is not None, timeout=5000)
    thread = warm._thread
    assert thread is not None and thread is not threading.main_thread() and not thread.daemon     # the program ends after it
    qtbot.waitUntil(lambda: not thread.is_alive(), timeout=10000)
    assert began == [thread]
    for player in players:
        player.close()


def test_the_graphics_driver_is_loaded_then_too_and_not_with_the_first_video(qtbot, monkeypatch):
    done = []
    monkeypatch.setattr(warm, 'prepare', lambda _multimedia: done.append('player'))
    monkeypatch.setattr(card, 'keep_ready', lambda: done.append('driver'))
    player = Player()
    qtbot.waitUntil(lambda: len(done) == 2, timeout=5000)
    assert done == ['player', 'driver'] and player.clip is None
    player.close()


def test_a_player_that_never_answers_does_not_hold_the_app(qtbot, monkeypatch):
    monkeypatch.setattr(warm, '_AT_MOST', 100)
    monkeypatch.setattr(warm, '_silence', lambda: b'no sound at all')
    thread = threading.Thread(target=warm._play_silence, args=(_multimedia,))
    thread.start()
    thread.join(5)
    assert not thread.is_alive() and QCoreApplication.instance() is not None
