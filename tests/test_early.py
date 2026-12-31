"""What a start does beside loading Qt (core/early.py), and that nobody depends on it."""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from conftest import make_clip
from core import early, hidden, media, proc
from core.errors import ToolMissing

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def nothing_read(monkeypatch):
    monkeypatch.setattr(early, '_reading', None)


def test_the_opened_file_is_read_once_and_ffmpeg_woken_after_it(tmp_path, monkeypatch):
    clip, other = make_clip(tmp_path / 'b 2.mp4'), make_clip(tmp_path / 'b 10.mp4')
    started, real = [], proc.run
    monkeypatch.setattr(proc, 'run', lambda args, **more: started.append(Path(args[0]).stem) or real(args, **more))
    thread = early.programs([str(other), str(clip)])                    # the first one in the order they are opened in
    assert early.take(other) is None, 'another file'
    found = early.take(clip)
    thread.join()
    assert found.path == clip and found.seconds == media.read(clip).seconds and started[:2] == ['ffprobe', 'ffmpeg']
    assert early.take(clip) is None, 'a second time it is read anew'


def test_a_changed_file_or_a_late_question_is_read_anew(tmp_path, monkeypatch):
    clip = make_clip(tmp_path / 'a.mp4')
    early.programs([str(clip)]).join()
    os.utime(clip, (1, 1))
    assert early.take(clip) is None
    early.programs([str(clip)]).join()
    monkeypatch.setattr(early, '_WORTH', 0)
    assert early.take(clip) is None


def test_what_goes_wrong_is_left_to_the_usual_way(tmp_path, monkeypatch):
    broken = tmp_path / 'broken.mp4'
    broken.write_bytes(b'nothing')
    early.programs([str(broken), str(tmp_path)]).join()
    assert early.take(broken) is None
    monkeypatch.setattr(proc, 'exe', lambda _name: (_ for _ in ()).throw(ToolMissing('gone')))
    early.programs([str(broken)]).join()
    early.programs([str(tmp_path)]).join()                               # only a folder
    assert early.take(broken) is None


def test_giving_up_the_file_ends_the_wait(tmp_path, monkeypatch):
    clip, go = make_clip(tmp_path / 'a.mp4'), threading.Event()
    monkeypatch.setattr(media, 'read', lambda _path: go.wait(20) and None)
    thread, cancel = early.programs([str(clip)]), proc.CancelToken()
    threading.Timer(0.1, cancel.cancel).start()
    began = time.monotonic()
    assert early.take(clip, cancel) is None and time.monotonic() - began < 10
    go.set()
    thread.join()


def test_a_hidden_run_does_not_look_at_the_graphics_card(monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM', 'offscreen')
    assert early.graphics() is None


@pytest.mark.skipif(os.name != 'nt', reason='Direct3D is a Windows thing')
def test_the_graphics_card_is_looked_at_beside_everything_else():
    code = ("import sys; sys.path.insert(0, '.')\nfrom core import early\nthread = early.graphics()\nthread.join(60)\n"
            "import ctypes\nk = ctypes.WinDLL('kernel32'); k.GetModuleHandleW.restype = ctypes.c_void_p\n"
            "print(thread.is_alive(), bool(k.GetModuleHandleW('d3d9.dll')), 'PySide6' in sys.modules)\n")
    env = {name: value for name, value in os.environ.items() if name != 'QT_QPA_PLATFORM'}
    done = hidden.run([sys.executable, '-c', code], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
    assert done.stdout.split() == ['False', 'True', 'False'] and done.returncode == 0
