"""Start-up timing log (core/startlog.py) and the Python that "Open with" and the shortcut start."""
import sys
from pathlib import Path

import pytest

from app import shortcut
from conftest import make_clip
from core import settings, startlog
from tests.pages import need


def reset(monkeypatch):
    monkeypatch.setattr(startlog, '_started', None)
    monkeypatch.setattr(startlog, '_steps', [])
    monkeypatch.setattr(startlog, '_done', False)
    monkeypatch.setattr(startlog, '_waiting', [])


def test_nothing_is_written_unless_begun(monkeypatch):
    reset(monkeypatch)
    startlog.note('Qt loaded')
    assert startlog.finish('first picture') is None
    assert not (settings.config_path().parent / startlog.FILE_NAME).exists()


def test_one_line_per_start_in_order_and_kept_short(monkeypatch):
    log = settings.config_path().parent / startlog.FILE_NAME
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_bytes(b''.join(b'old %d\n' % i for i in range(startlog.KEEP + 5)))
    reset(monkeypatch)
    startlog.begin()
    startlog.note('Qt loaded')
    startlog.note('Qt loaded')                  # a step is noted once
    startlog.finish('first picture').join()
    assert startlog.finish('no picture') is None                # only the first finish counts
    startlog.note('late')
    lines = log.read_bytes().decode().splitlines()
    assert len(lines) == startlog.KEEP
    last = lines[-1]
    assert last.count('Qt loaded') == 1 and 'first picture' in last
    assert 'no picture' not in last and 'late' not in last
    assert last.index('Python running') < last.index('Qt loaded') < last.index('first picture')
    assert b'\r\n' not in log.read_bytes()


def test_who_waits_for_the_first_picture_is_told_once(monkeypatch):
    reset(monkeypatch)
    told = []
    assert not startlog.when_finished(lambda: told.append('never'))         # nothing is being noted
    startlog.begin()
    assert startlog.when_finished(lambda: told.append(1)) and startlog.when_finished(lambda: told.append(2))
    startlog.finish('first picture').join()
    startlog.finish('again')
    assert told == [1, 2] and not startlog.when_finished(lambda: told.append('late'))


@pytest.mark.gui
def test_a_start_with_a_video_is_followed_to_its_first_picture(monkeypatch, qtbot, ctx, tmp_path):
    """What the app itself does on the way there notes every step."""
    PlayerPage = need('player.ui').PlayerPage
    clip = make_clip(tmp_path / 'clip.mp4')
    page = PlayerPage(ctx)
    qtbot.addWidget(page)
    page.resize(900, 600)
    page.show()
    reset(monkeypatch)
    startlog.begin()
    loaded = 'PySide6.QtMultimedia' in sys.modules                      # by an earlier test: it is loaded once in a program
    page.play_files([str(clip)])
    log = settings.config_path().parent / startlog.FILE_NAME
    qtbot.waitUntil(lambda: log.exists() and log.read_text('utf-8').endswith('\n'), timeout=15000)
    steps = [step.rsplit(' ', 2)[0] for step in log.read_text('utf-8').strip().split('  ', 1)[1].split(' | ')]
    wanted = ['ffprobe ready', 'file read', *([] if loaded else ['multimedia loaded']), 'first picture']
    assert [step for step in steps if step in wanted] == wanted and steps[-1] == 'first picture'


def test_pythonw_prefers_the_projects_own_python(monkeypatch, tmp_path):
    venv = tmp_path / '.venv' / 'Scripts'
    venv.mkdir(parents=True)
    (venv / 'pythonw.exe').write_bytes(b'')
    monkeypatch.setattr(shortcut, 'ROOT', tmp_path)
    assert shortcut.pythonw() == venv / 'pythonw.exe'
    monkeypatch.setattr(shortcut, 'ROOT', tmp_path / 'elsewhere')
    assert shortcut.pythonw() != venv / 'pythonw.exe'
    assert isinstance(shortcut.pythonw(), Path)
