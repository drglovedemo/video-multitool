"""A video left without a file in its place because the app was stopped while replacing it (app/lostfiles.py)."""
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from app import lostfiles
from core import language, safety


class Killed(BaseException):
    """The app ends here: nothing after it runs."""


@pytest.fixture
def guard():
    return safety.current_guard()


def stop_halfway(guard, video: Path, bin_folder: Path, monkeypatch, when='before'):
    """Replace ``video`` and end the app ``when`` the new version is about to take, or has just taken, its place."""
    bin_folder.mkdir(exist_ok=True)

    def trash(path):
        where = bin_folder / path.name
        os.replace(path, where)
        return where

    real = safety._move_into_place

    def killed(staged, target):
        if when == 'after':
            real(staged, target)
        raise Killed()

    with guard.workspace('Convert') as workspace, monkeypatch.context() as patch:
        temp, stamp = guard.copy_original_in(video, workspace)
        temp.write_bytes(b'new version')
        patch.setattr(safety, '_move_into_place', killed)
        # a killed program tidies nothing up: no file is removed and no line is added
        patch.setattr(Path, 'unlink', lambda *a, **k: None)
        patch.setattr(guard, '_forget_own', lambda path: None)
        log, steps = guard._log_change, []

        def log_until_started(entry):
            if 'started' not in steps:
                steps.append(entry.get('step'))
                log(entry)
        patch.setattr(guard, '_log_change', log_until_started)
        with pytest.raises(Killed):
            guard.replace_original(temp, stamp, kind='convert', trash=trash)


def make_video(tmp_path, name='video.mp4'):
    folder = tmp_path / 'Videos'
    folder.mkdir(exist_ok=True)
    video = folder / name
    video.write_bytes(b'old version')
    return video


def age_the_log(guard, minutes=10):
    """The replacement began a while ago (one that began just now may still be running)."""
    log = guard.root / safety.CHANGES_LOG
    entries = [json.loads(line) for line in log.read_text('utf-8').splitlines()]
    for entry in entries:
        entry['time'] = (datetime.now() - timedelta(minutes=minutes)).isoformat(timespec='seconds')
    log.write_bytes(''.join(json.dumps(e) + '\n' for e in entries).encode())


def test_a_half_replaced_video_is_found_with_both_versions(guard, tmp_path, monkeypatch):
    video = make_video(tmp_path)
    stop_halfway(guard, video, tmp_path / 'Bin', monkeypatch)
    assert not video.exists()
    [entry] = guard.lost_originals()
    assert Path(entry['path']) == safety.resolve(video)
    assert Path(entry['backup']).read_bytes() == b'old version'
    assert Path(entry['new_version']).read_bytes() == b'new version'
    text = lostfiles.details([entry])
    assert entry['backup'] in text and entry['new_version'] in text and str(video.parent) in text
    assert lostfiles.summary([entry]) == '“video.mp4” is missing from its folder.'


def test_nothing_is_said_when_the_video_is_back_moved_or_on_a_missing_drive(guard, tmp_path, monkeypatch):
    video = make_video(tmp_path)
    stop_halfway(guard, video, tmp_path / 'Bin', monkeypatch)
    entry = guard.lost_originals()[0]
    os.rename(video.parent, tmp_path / 'Unplugged')
    assert guard.lost_originals() == []                 # its folder cannot be looked into
    os.rename(tmp_path / 'Unplugged', video.parent)
    video.write_bytes(Path(entry['backup']).read_bytes())
    assert guard.lost_originals() == []                 # the user copied the old version back

    # replaced again later, and then moved by the user: the old line must not come back
    with guard.workspace('Convert') as workspace:
        temp, stamp = guard.copy_original_in(video, workspace)
        temp.write_bytes(b'third version')
        guard.replace_original(temp, stamp, trash=lambda path: os.replace(path, tmp_path / 'Bin' / 'again.mp4'))
    video.rename(tmp_path / 'elsewhere.mp4')
    assert Path(entry['new_version']).exists() and guard.lost_originals() == []


def test_stopped_just_after_the_new_version_took_its_place_is_not_lost(guard, tmp_path, monkeypatch):
    video = make_video(tmp_path)
    stop_halfway(guard, video, tmp_path / 'Bin', monkeypatch, when='after')
    for leftover in video.parent.glob('.videomultitool-*'):
        leftover.unlink()                               # (the stand-in "kill" above kept it)
    assert video.read_bytes() == b'new version' and guard.lost_originals() == []
    video.rename(tmp_path / 'moved.mp4')                 # the user moves it weeks later
    assert guard.lost_originals() == []


def test_a_damaged_line_in_the_list_hides_nothing(guard, tmp_path, monkeypatch):
    video = make_video(tmp_path)
    stop_halfway(guard, video, tmp_path / 'Bin', monkeypatch)
    log = guard.root / safety.CHANGES_LOG
    log.write_bytes(b'{"step": "done", "path": "caf\xc3\n[1]\n{"path": 5}\n' + log.read_bytes() + b'{"id": "cut o')
    assert len(guard.lost_originals()) == 1
    assert [entry['step'] for entry in guard.changes() if 'step' in entry] == ['started']


def test_a_replacement_that_is_still_running_is_given_time(tmp_path):
    class Guard:
        answers = [[{'time': datetime.now().isoformat(timespec='seconds')}], []]

        def lost_originals(self):
            return self.answers.pop(0)
    slept = []
    assert lostfiles.find(Guard(), sleep=slept.append) == []        # another copy of the app was just closing
    assert len(slept) == 1 and lostfiles.SETTLE_S - 5 < slept[0] <= lostfiles.SETTLE_S

    class Old(Guard):
        answers = [[{'time': '2026-01-01T10:00:00'}, {'time': 'damaged'}, {}]]
    assert len(lostfiles.find(Old(), sleep=slept.append)) == 3 and len(slept) == 1


@pytest.mark.gui
def test_the_window_says_it_once_it_is_shown_and_moves_nothing(qtbot, guard, tmp_path, monkeypatch):
    from app import window as window_module
    video = make_video(tmp_path)
    stop_halfway(guard, video, tmp_path / 'Bin', monkeypatch)
    age_the_log(guard)
    before = sorted(p for p in tmp_path.rglob('*') if p.is_file() and 'settings' not in p.parts)
    shown = []
    monkeypatch.setattr(window_module.lostfiles, 'show', lambda parent, lost: shown.append(lost))
    window = window_module.MainWindow()
    qtbot.addWidget(window)
    lines = []
    window.sink.line.connect(lines.append)
    window.sweep_temp_folders()
    qtbot.waitUntil(lambda: window._lost_when_shown is not None, timeout=5000)
    assert shown == []                                              # started hidden in the tray: nothing pops up
    window.show()
    qtbot.waitUntil(lambda: len(shown) == 1, timeout=5000)
    assert Path(shown[0][0]['path']).name == 'video.mp4'
    [line] = [line for line in lines if 'not in their place' in line]           # also in the log, without names
    assert line.startswith('1 ') and 'video.mp4' not in line
    assert sorted(p for p in tmp_path.rglob('*') if p.is_file() and 'settings' not in p.parts) == before


@pytest.mark.gui
def test_the_message_fits_in_both_languages(qtbot, in_language):
    lost = [{'path': f'C:/Videos/video {n}.mp4', 'new_version': f'C:/Videos/.videomultitool-{n}.mp4', 'backup': None}
            for n in range(2)]
    dialog = lostfiles.show(None, lost)
    qtbot.addWidget(dialog)
    text = dialog.text()
    assert 'video 0.mp4' in text and '.videomultitool-1.mp4' in text and '{' not in text
    assert ('Papelera' in text) == (in_language == language.SPANISH)
    dialog.close()
