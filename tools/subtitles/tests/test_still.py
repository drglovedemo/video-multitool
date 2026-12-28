"""The picture of the chosen line: one goes over into the next."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from core import motion
from tools.subtitles.lines import Still

pytestmark = pytest.mark.gui


def plain(grey: int):
    return SimpleNamespace(rgb=bytes([grey]) * (64 * 36 * 3), width=64, height=36)


@pytest.fixture
def still(qtbot, app_look):
    made = Still()
    qtbot.addWidget(made)
    made.resize(400, 300)
    made.show()
    qtbot.wait(20)
    return made


def test_one_still_fades_into_the_next(still, qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    still.show_picture(plain(0))
    qtbot.waitUntil(motion.at_rest, timeout=5000)
    still.show_picture(plain(200))
    motion.running(still, 'comes').setCurrentTime(20)
    assert still.image.pixelColor(5, 5).red() == 200 and 0 < still.grab().toImage().pixelColor(10, 10).red() < 200
    qtbot.waitUntil(motion.at_rest, timeout=5000)
    assert still.grab().toImage().pixelColor(10, 10).red() == 200 and still._before is None


def test_with_animations_off_it_is_there_at_once(still, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'off')
    still.show_picture(plain(200))
    assert motion.at_rest() and still._before is None and still.grab().toImage().pixelColor(10, 10).red() == 200
