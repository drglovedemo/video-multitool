"""A copy of the app that is open and does not answer (app/frozen, app/handover.py). The other copy here is a small program of the test's own that really
listens and then really stops reacting; it opens no window that can be seen."""
from __future__ import annotations

import os
import sys
import threading
import time
import uuid
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

from app import handover
from app.frozen import ask, silent, texts
from core import hidden, system

pytestmark = pytest.mark.gui
windows = pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')
ROOT = Path(__file__).resolve().parents[1]

# It listens as the app does, says "ready", does not react for so many seconds, and then takes what came, as the app does. ``window``: it has one, never shown.
OTHER = '''
import os, sys, time
sys.path.insert(0, {root!r})
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QCoreApplication
from app import single
app = QCoreApplication([])
_gone, server = single.claim([], name={name!r})
incoming = single.Incoming(server)
said = lambda *what: open({log!r}, 'a', encoding='utf-8').write(repr(what) + chr(10))
incoming.ready.connect(lambda files, more: said('ready', files))
incoming.queued.connect(lambda files: said('queued', files))
incoming.sent.connect(lambda page, files: said('sent', page, files))
incoming.wake.connect(lambda: said('wake'))
if {window}:
    import ctypes
    from ctypes import wintypes
    class Kind(ctypes.Structure):
        _fields_ = [('style', wintypes.UINT), ('proc', ctypes.c_void_p), ('a', ctypes.c_int), ('b', ctypes.c_int), ('i', wintypes.HINSTANCE), ('icon', wintypes.HANDLE),
                    ('cursor', wintypes.HANDLE), ('brush', wintypes.HANDLE), ('menu', wintypes.LPCWSTR), ('name', wintypes.LPCWSTR)]
    user = ctypes.windll.user32
    kind = Kind(proc=ctypes.cast(user.DefWindowProcW, ctypes.c_void_p).value, name='Qt test window')
    assert user.RegisterClassW(ctypes.byref(kind))
    assert user.CreateWindowExW(0, 'Qt test window', {title!r}, 0, 0, 0, 10, 10, None, None, None, None)
print('ready', flush=True)
time.sleep({seconds})
sys.exit(app.exec())
'''


@pytest.fixture
def other(tmp_path, monkeypatch):
    """``other(seconds)``: another copy that does not react for so long. Its ``log``: what it was given in the end."""
    begun = []
    name = f'vm-frozen-{uuid.uuid4().hex[:10]}'
    monkeypatch.setenv(handover.NAME_ENV, name)
    for mark in ('silent', 'older', '_starting', '_asking'):
        monkeypatch.setattr(handover, mark, None)

    def start(seconds: float, window: bool = False):
        log = tmp_path / f'given {len(begun)}.txt'
        code = OTHER.format(root=str(ROOT), name=name, log=str(log), seconds=seconds, window=window, title='Video Multitool v.9')
        program = hidden.popen([sys.executable, '-c', code], stdout=-1)
        assert program.stdout.readline().strip() == b'ready'
        threading.Thread(target=program.wait, daemon=True).start()          # (a Mac counts one that has ended as running until somebody asks)
        program.log = lambda: log.read_text('utf-8').splitlines() if log.exists() else []
        begun.append(program)
        return program
    yield start
    handover.listening()
    for program in begun:
        if program.poll() is None:
            program.kill()
        program.wait()


@pytest.fixture
def quick(monkeypatch):
    """The waiting is short here, and the other copy has no window to ask."""
    monkeypatch.setattr(handover, 'REPLY_S', 0.3)
    monkeypatch.setattr(silent, 'LATE_S', 0.8)
    monkeypatch.setattr(silent, 'VERY_LATE_S', 1.2)
    monkeypatch.setattr(silent.Silent, '_reacts', lambda self: None)
    monkeypatch.setattr(ask, 'AGAIN_S', 0.5)


def answers(monkeypatch, *presses):
    """The person's answers to the question, one after the other; None: they do nothing, and the box waits as a real one does."""
    from PySide6.QtCore import QEventLoop
    asked, left = [], list(presses)

    def shown(box):
        asked.append(box.text())
        press = left.pop(0)
        if press is None:
            loop = QEventLoop()
            box.rejected.connect(loop.quit)
            loop.exec()
            return
        monkeypatch.setattr(QMessageBox, 'clickedButton', lambda self: next(key for key in self.buttons() if key.text() == press))
    monkeypatch.setattr(QMessageBox, 'exec', shown)
    monkeypatch.setattr(QMessageBox, 'reject', lambda self: self.rejected.emit())
    return asked


def test_a_healthy_copy_answers_and_nobody_is_asked(other, qapp):
    program = other(0)
    begun = time.monotonic()
    assert handover.first([__file__]) and time.monotonic() - begun < 2
    assert handover.silent is None and program.poll() is None


@pytest.mark.parametrize('args, given', [([__file__], ('ready', [__file__])), (['--queue', __file__], ('queued', [__file__])),
                                         (['--to', 'trim', __file__], ('sent', 'trim', [__file__])), ([], ('wake',))])
def test_a_copy_that_is_only_busy_gets_it_once_and_nobody_is_asked(other, monkeypatch, args, given):
    monkeypatch.setattr(handover, 'REPLY_S', 0.3)
    program = other(2.5)
    assert handover.first(args) and handover.silent is None
    end = time.monotonic() + 10
    while not program.log() and time.monotonic() < end:
        time.sleep(0.05)
    time.sleep(0.8)
    assert program.log() == [repr(given)] and program.poll() is None


@pytest.mark.parametrize('args', [[__file__], ['--queue', __file__], ['--to', 'trim', __file__], [], ['--background']])
def test_one_that_does_not_react_is_ended_only_after_a_yes(other, quick, qapp, monkeypatch, args):
    program = other(60)
    assert not handover.first(args) and handover.silent is not None and handover.silent.pid
    assert not handover.first(args)                     # ``app.main`` asks it once more: at once, and nothing is sent twice
    asked = answers(monkeypatch, texts.BUTTON_WAIT, texts.BUTTON_CLOSE)
    assert program.poll() is None
    assert ask.settle(handover.silent) is True          # this copy goes on, with the files on its own command line
    assert asked == [texts.QUESTION] * 2 and program.wait(10) is not None and program.log() == []
    from app import single
    handed_over, server = single.claim([])
    assert not handed_over and server is not None       # and listens where the other one did
    server.close()


def test_an_answer_that_comes_while_it_asks_takes_the_question_away(other, quick, qapp, monkeypatch):
    program = other(4)
    assert not handover.first(['--to', 'trim', __file__])
    asked = answers(monkeypatch, None)
    assert ask.settle(handover.silent) is False         # the other one has them: this start ends
    time.sleep(1)
    assert asked == [texts.QUESTION] and program.poll() is None and program.log() == [repr(('sent', 'trim', [__file__]))]


def test_one_that_ends_by_itself_makes_room(other, quick, qapp, monkeypatch):
    program = other(60)
    assert not handover.first([__file__])
    threading.Timer(1, program.kill).start()
    answers(monkeypatch, None)
    assert ask.settle(handover.silent) is True


def test_an_answer_in_the_last_moment_saves_it(monkeypatch, qapp):
    copy = silent.Silent(os.getpid(), lambda: True, since=-1000)            # it answers just as the button is pressed
    monkeypatch.setattr(copy, 'end', lambda: pytest.fail('it was ended'))
    answers(monkeypatch, texts.BUTTON_CLOSE)
    assert ask.settle(copy) is False


def test_enter_esc_and_the_x_all_keep_waiting(qtbot, monkeypatch, app_look):
    seen = []

    def shown(box):
        seen.extend([box.defaultButton().text(), box.escapeButton().text(), [key.text() for key in box.buttons()], box.informativeText()])
    monkeypatch.setattr(QMessageBox, 'exec', shown)
    monkeypatch.setattr(QMessageBox, 'clickedButton', lambda self: None)
    copy = silent.Silent(os.getpid(), lambda: False)
    assert ask._ask(copy) == 'wait'
    assert seen[:2] == [texts.BUTTON_WAIT] * 2 and set(seen[2]) == {texts.BUTTON_WAIT, texts.BUTTON_CLOSE} and seen[3] == texts.WHAT_THEN


# ----- when is it more than busy? -----

def test_time_alone_is_not_enough_on_windows(monkeypatch):
    """One whose window reacts is not asked about for a whole minute."""
    now = [0.0]
    monkeypatch.setattr(silent.time, 'monotonic', lambda: now[0])
    monkeypatch.setattr(system, 'IS_WINDOWS', False)
    copy = silent.Silent(os.getpid(), lambda: False)
    said = {'windows': None}
    monkeypatch.setattr(silent.Silent, '_reacts', lambda self: said['windows'])
    monkeypatch.setattr(system, 'IS_WINDOWS', True)
    assert not copy.frozen()
    for waited, reacts, frozen in ((7.9, False, False), (8.1, False, True), (50, True, False), (51, False, False), (53, False, True), (59, True, False), (61.1, True, True), (400, None, True)):
        now[0], said['windows'] = waited, reacts
        assert copy.frozen() is frozen, waited
    monkeypatch.setattr(system, 'IS_WINDOWS', False)
    now[0] = 19
    assert not copy.frozen()
    now[0] = 21
    assert copy.frozen()


@windows
@pytest.mark.alone
def test_its_window_is_asked_for_real(other):
    """No made-up answers and no short times: a program with a (never shown) window that stops reacting, and one that goes on reacting."""
    program = other(60, window=True)
    begun = time.monotonic()
    said = handover.offer([__file__])
    assert isinstance(said, silent.Silent) and said.pid and said._window()
    assert said.wait() == 'frozen' and 11.5 < time.monotonic() - begun < 18
    assert said.is_the_app() and said.end() and program.wait(5) is not None


def test_only_the_app_itself_is_ever_ended(monkeypatch):
    waits = hidden.popen(['cmd', '/c', 'pause'] if system.IS_WINDOWS else ['sleep', '60'], stdin=-1)
    try:
        assert not silent.Silent(waits.pid, None).is_the_app() and not silent.Silent(waits.pid, None).end() and waits.poll() is None
    finally:
        waits.kill()
        waits.wait()
    assert not silent.Silent(os.getpid(), None).is_the_app() and silent.Silent(waits.pid, None).end()       # gone already


@windows
def test_a_window_that_reacts_is_seen_to_react(other):
    from app.moving import meet
    other(0, window=True)
    copy = silent.Silent(meet._listener(), lambda: False, since=time.monotonic() - 30)          # (its own number: Python in a .venv starts another one)
    begun = time.monotonic()
    assert copy._window() and copy._reacts() is True and not copy.frozen() and time.monotonic() - begun < 2


# ----- many starts at once -----

@windows
def test_of_many_starts_one_asks_and_all_files_reach_the_new_copy(other, tmp_path):
    """Explorer starts a copy for each chosen file. Twelve are more than the pipe has lines."""
    program = other(60)
    films = [tmp_path / f'film {number}.mp4' for number in range(12)]
    for film in films:
        film.write_bytes(b'x')
    code = f'''
import sys, time
sys.path.insert(0, {str(ROOT)!r})
from app import handover
from app.frozen import silent
handover.REPLY_S, handover.BUSY_S, silent.LATE_S, silent.VERY_LATE_S = 0.3, 0.5, 1.0, 1.5
silent.Silent._reacts = lambda self: None
if handover.first(sys.argv[1:]):
    print("GIVEN"); sys.exit()
if handover.silent is None:
    print("STARTS"); sys.exit()
print("ASKS", flush=True)
time.sleep(1.5)                                 # the person reads
assert handover.silent.end()
from PySide6.QtCore import QCoreApplication, QTimer
from app import single
app = QCoreApplication([])
handed_over, server = single.claim([])
assert not handed_over
got = [sys.argv[-1]]
incoming = single.Incoming(server)
incoming.ready.connect(lambda files, more: got.extend(files))
incoming.queued.connect(got.extend)
QTimer.singleShot(6000, app.quit)
app.exec()
print("GOT", len(set(got)))
'''
    starts = [hidden.popen([sys.executable, '-c', code, '--queue', str(film)], stdout=-1, stderr=-1) for film in films]
    said = [start.communicate(timeout=60) for start in starts]
    words = [out.decode().split() for out, _err in said]
    assert sorted(map(tuple, words)) == [('ASKS', 'GOT', '12'), *[('GIVEN',)] * 11], said


# ----- an update that waited for it -----

def test_what_an_updates_helper_says_is_read_and_is_no_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / '123').write_bytes(b'x')                # a file of that very name
    args = ['--not-closed', '123']
    assert handover.not_closed(args) == 123 and handover.files_in(args) == [] and handover.files_in([*args, '123']) == [str(tmp_path / '123')]
    for wrong in ([], ['--not-closed'], ['--not-closed', 'x'], ['--not-closed', '-5'], ['--not-closed', '9' * 30]):
        assert handover.not_closed(wrong) == 0


def test_a_copy_that_did_not_close_for_an_update_is_asked_about(other, quick, qapp, monkeypatch):
    """It listens no more; only its number is known. It may still be putting a file in its place: so it gets a minute more, however its window behaves."""
    program = other(60)
    monkeypatch.setattr(silent, 'CLOSES_S', 1.0)
    copy = silent.Silent(program.pid)
    assert not copy.frozen() and copy.wait() == 'frozen' and not copy.answered() and copy.is_the_app()
    asked = answers(monkeypatch, texts.BUTTON_WAIT, texts.BUTTON_CLOSE)
    assert ask.settle(copy) is True and len(asked) == 2 and program.wait(5) is not None


@pytest.mark.parametrize('code', ['en', 'es-MX'])
def test_the_question_is_short_and_fits(qtbot, app_look, monkeypatch, code):
    from core import language
    from tests.test_setup import cut_off
    language.use(code)
    sizes = []

    def shown(box):
        qtbot.addWidget(box)
        box.show()
        qtbot.wait(20)
        sizes.append((box.width(), box.height(), cut_off(box)))
        box.hide()
    monkeypatch.setattr(QMessageBox, 'exec', shown)
    monkeypatch.setattr(QMessageBox, 'clickedButton', lambda self: None)
    ask._ask(silent.Silent(os.getpid(), lambda: False))
    language.use('en')
    assert sizes[0][0] < 700 and sizes[0][1] < 260 and sizes[0][2] == []


# ----- what the review found -----

@windows
def test_with_all_lines_taken_nobody_is_guessed_and_nobody_ended(other, quick, qapp, monkeypatch):
    """Fifty messages and more at a copy that does not react. The number of the program cannot be asked for then."""
    import _winapi
    monkeypatch.setattr(handover, 'BUSY_S', 0.2)
    program = other(60)
    pipe, taken = rf'\\.\pipe\{handover.server_name()}', []
    while (line := handover._open_pipe(pipe, 0, 0)) is not handover.BUSY:
        assert line is not None and len(taken) < 300
        taken.append(line)
    said = handover.offer([__file__])
    assert isinstance(said, silent.Silent) and said.pid == 0 and not said.ended() and said.wait() == 'frozen'
    assert not said.is_the_app() and not said.end() and program.poll() is None
    told = answers(monkeypatch, texts.BUTTON_OK, None)       # (closing it is not offered)
    monkeypatch.setattr(ask, '_tell', told.append)
    monkeypatch.setattr(handover, 'give_up', lambda: told.append('given up'))
    assert ask.settle(said) is False and told == [texts.QUESTION, 'given up'] and program.poll() is None
    program.kill()                                      # now the lines go, and nobody listens any more
    end = time.monotonic() + 10
    while not said.ended() and time.monotonic() < end:
        said.answered()
        time.sleep(0.05)
    assert said.ended()
    for line in taken:
        _winapi.CloseHandle(line)


def test_one_that_closes_its_line_without_reading_is_nobody(tmp_path, monkeypatch):
    """It is closing: this start opens the files itself."""
    from app import single
    monkeypatch.setenv(handover.NAME_ENV, f'vm-frozen-{uuid.uuid4().hex[:10]}')
    monkeypatch.setattr(handover, 'REPLY_S', 0.3)
    _gone, server = single.claim([])
    said, outcome = [], []
    asks = threading.Thread(target=lambda: said.append(handover.offer([__file__])))
    asks.start()
    asks.join(10)                                       # (nobody reads: this thread is the other copy's)
    assert isinstance(said[0], silent.Silent)
    server.close()
    del server
    waits = threading.Thread(target=lambda: outcome.append(said[0].wait()))
    waits.start()
    waits.join(15)
    assert outcome == ['ended']


@windows
def test_when_it_cannot_be_ended_the_others_do_not_ask_again(monkeypatch):
    monkeypatch.setenv(handover.NAME_ENV, f'vm-frozen-{uuid.uuid4().hex[:10]}')
    monkeypatch.setattr(handover, '_asks_first', lambda: False)
    copy = silent.Silent(os.getpid(), lambda: False, since=-1000)
    monkeypatch.setattr(copy, 'wait', lambda: 'frozen')
    gives_up = threading.Timer(0.5, handover.give_up)
    gives_up.start()
    assert handover._wait_for(copy) == 'answered'       # it ends, without a word
    gives_up.join()
    assert not handover._given_up()


@pytest.mark.parametrize('outcome, waits, goes_on', [('ended', ['gone'], True), ('ended', ['cancel'], False), ('answered', [], False), ('frozen', [], True)])
def test_an_older_copy_that_does_not_close_is_looked_at_once_more(monkeypatch, qapp, outcome, waits, goes_on):
    from app.moving import ask as older
    from app.moving import meet
    copy = silent.Silent(os.getpid(), lambda: False)
    monkeypatch.setattr(older, '_does_it_react', lambda: (outcome, copy))
    monkeypatch.setattr(older, '_tell', lambda words: None)
    monkeypatch.setattr(older, '_wait', lambda other: waits.pop(0))
    monkeypatch.setattr(ask, 'settle', lambda other: other is copy)
    monkeypatch.setattr(meet, 'ask_to_leave', lambda other: '')
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: None)
    monkeypatch.setattr(QMessageBox, 'clickedButton', lambda self: self.buttons()[0] if self.buttonRole(self.buttons()[0]) == QMessageBox.ButtonRole.AcceptRole else self.buttons()[1])
    assert older.go_on(meet.Other(1, 'x', '0.15.0')) is goes_on


def test_cancel_while_an_older_copy_closes_ends_this_start(monkeypatch, qapp):
    from app.moving import ask as older
    from app.moving import meet
    monkeypatch.setattr(meet, 'ask_to_leave', lambda other: 'ok')
    monkeypatch.setattr(older, '_does_it_react', lambda: pytest.fail('it was asked for once more'))
    monkeypatch.setattr(older, '_wait', lambda other: 'cancel')
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: None)
    monkeypatch.setattr(QMessageBox, 'clickedButton', lambda self: next(key for key in self.buttons() if self.buttonRole(key) == QMessageBox.ButtonRole.AcceptRole))
    assert older.go_on(meet.Other(1, 'x', '0.15.0')) is False
