"""The app moves itself to Programs (app/moving): what is seen of it, and how the window, setup and other copies take part. The work itself:
test_moving.py. The copy that "runs" here is a made-up folder of the test's own."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication

from app import handover, launch, single, startmenu, tray
from app.moving import arrive, files, meet, mover, note, panel, place, texts, work
from app.moving.mover import SAID_KEY
from app.setup import texts as setup_texts
from app.update import where
from core import __version__, language, programs, system
from core.identity import APP_NAME as NAME
from tests.test_moving import make_app, there, tried  # noqa: F401 (a fixture)
from tests.test_setup import cut_off, empty_path, windows_recipes  # noqa: F401
from tests.test_setup import window_with as made_with

pytestmark = pytest.mark.gui
windows = pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')


def window_with(qtbot, *found):
    window = made_with(qtbot, *found)
    window.resize(960, 600)
    window.show()
    return window


@pytest.fixture
def running(stand_ins, monkeypatch, tried):  # noqa: F811
    """This copy is the packaged app in Downloads. ``running(folder)``: it is somewhere else."""
    def runs(folder: Path):
        copy = make_app(folder) if not folder.exists() else where.Copy(folder, where.program_in(folder))
        monkeypatch.setattr(where, 'this_copy', lambda: copy)
        monkeypatch.setattr(launch, 'packaged', lambda: True)
        monkeypatch.setattr(launch, 'program', lambda: (copy.program, None))
        return copy
    monkeypatch.setattr(startmenu, 'turn_on', lambda: None)
    monkeypatch.setattr(startmenu, 'state', lambda: 'off')
    monkeypatch.setattr(tray, 'available', lambda: False)
    runs.copy = runs(stand_ins / 'Downloads' / NAME)
    return runs


@pytest.fixture
def closes(monkeypatch):
    """What the window does once a copy waits: the app itself is not ended here."""
    from app.window import MainWindow
    seen = []
    monkeypatch.setattr(MainWindow, '_quit_application', lambda self: seen.append('quit'))
    monkeypatch.setattr(MainWindow, '_start_again', lambda self: seen.append('again'))
    monkeypatch.setattr(mover.Mover, 'go', lambda self, **_: seen.append(('go', self.ready.version, self.then)) or True)
    return seen


def options_of(qtbot, new=True):
    window = window_with(qtbot, *programs.NEEDED)
    if new:
        window.settings.set(language.SETTING, None)
    setup = window.settings_page.open_setup()
    setup.language_continue.click()
    setup.look_step.go_on.click()
    return window, setup, setup.options_step


def test_setup_offers_it_first_and_switched_on_only_for_a_new_installation(qtbot, running, stand_ins, empty_path, windows_recipes, monkeypatch):  # noqa: F811
    _window, setup, step = options_of(qtbot)
    first = step.options[0]
    assert first.key == 'move' and step.switches['move'].isChecked() and first.title == mover.named(setup_texts.OPTION_MOVE)
    setup.close()
    _window, setup, step = options_of(qtbot, new=False)
    assert not step.switches['move'].isChecked()
    setup.close()
    monkeypatch.setattr(place, 'standing', lambda copy: place.ON_PURPOSE)       # a stick
    _window, setup, step = options_of(qtbot)
    assert 'move' in step.switches and not step.switches['move'].isChecked()
    setup.close()
    monkeypatch.setattr(place, 'standing', lambda copy: place.THERE)
    _window, _setup, step = options_of(qtbot)
    assert 'move' not in step.switches


def test_from_source_nothing_of_it_is_seen(qtbot, stand_ins, empty_path, windows_recipes):  # noqa: F811
    window, _setup, step = options_of(qtbot)
    assert 'move' not in step.switches and not window.settings_page.mover.offered
    window.settings_page.mover.startup()
    assert window.strip.line is None


@windows
def test_continue_moves_first_and_the_new_copy_does_the_rest(qtbot, running, closes, fake_run_registry, empty_path, windows_recipes):  # noqa: F811
    window, _setup, step = options_of(qtbot)
    step.switches['right_click'].click()
    step.go_on.click()
    qtbot.waitUntil(lambda: bool(closes), timeout=20000)
    assert closes == [('go', __version__, {'setup': True, 'options': {'start_menu': True, 'right_click': True}}), 'quit']
    assert fake_run_registry.values == {}                       # nothing was written that would lead to the old place
    assert window.settings.get(SAID_KEY) is True and files.whole(window.settings_page.mover.ready.new)


def test_one_that_cannot_move_says_so_once_and_the_next_continue_goes_on(qtbot, running, closes, empty_path, windows_recipes, monkeypatch):  # noqa: F811
    monkeypatch.setattr(work, 'look', lambda *_: (_ for _ in ()).throw(work.CannotMove('The drive is full.')))
    _window, setup, step = options_of(qtbot)
    step.go_on.click()
    qtbot.waitUntil(step.go_on.isEnabled, timeout=20000)
    assert setup.options_step is step and step.said.text() == 'The app was not moved. The drive is full.' and not step.switches['move'].isChecked()
    assert closes == []
    step.go_on.click()
    qtbot.waitUntil(lambda: setup.options_step is None, timeout=20000)


def test_not_while_something_is_being_made(qtbot, running, closes, empty_path, windows_recipes):  # noqa: F811
    import threading
    window, _setup, step = options_of(qtbot)
    held = threading.Event()
    window.jobs.submit('a video', 'convert', lambda job: held.wait(20))
    try:
        step.go_on.click()
        assert step.said.text() == texts.STAYS.format(reason=texts.AT_WORK) and closes == []
    finally:
        held.set()


def test_when_somebody_says_no_to_closing_the_app_stays(qtbot, running, closes, empty_path, windows_recipes, monkeypatch):  # noqa: F811
    window, _setup, step = options_of(qtbot)
    monkeypatch.setattr(type(window), 'quit_app', lambda self, again=None: False)
    step.go_on.click()
    qtbot.waitUntil(step.go_on.isEnabled, timeout=20000)
    assert closes == [] and window.settings_page.mover.ready is None and not there().folder.exists()
    qtbot.waitUntil(lambda: not [p for p in place.programs_folder().iterdir()], timeout=5000)


def test_a_failed_change_brings_this_copy_back_with_the_reason(qtbot, running, empty_path, windows_recipes, monkeypatch):  # noqa: F811
    window = window_with(qtbot, *programs.NEEDED)
    moves_ = window.settings_page.mover
    moves_.ready, moves_.then = object(), {'setup': True}

    def refuses(ready, then):
        raise work.CannotMove('Something is using this folder: X')
    monkeypatch.setattr(work, 'put_in_place', refuses)
    assert not moves_.go()
    said = mover.setup_waits()
    assert said is not None and said.step == note.FAILED
    setup = window.settings_page.open_setup(goes_on=said)
    assert setup.options_step.said.text() == 'The app was not moved. Something is using this folder: X'
    assert not setup.options_step.switches['move'].isChecked()


def test_after_the_move_setup_goes_on_with_the_downloads(qtbot, running, stand_ins, empty_path, windows_recipes, monkeypatch):  # noqa: F811
    running(place.programs_folder() / NAME)
    note.write(note.Note(note.STARTING, str(running.copy.folder), str(there().folder), version=__version__,
                         then={'setup': True, 'options': {'right_click': system.IS_WINDOWS}}))
    window = window_with(qtbot, *programs.NEEDED)
    window.offer_setup_when_checked()
    setup = window.settings_page.setup_window
    assert setup.isVisible() and setup.programs_step.isVisible() and setup.options_step is None and setup.back_button.isVisible()
    said = []
    window.settings_page.mover.said.connect(said.append)
    confirmed, confirm = [], arrive.confirm
    monkeypatch.setattr(arrive, 'confirm', lambda note_: confirm(note_) or confirmed.append(note_.marker.exists()))
    window.settings_page.mover.startup()
    assert confirmed == [True]                                  # at once: the old copy waits for it
    qtbot.waitUntil(lambda: note.read() is None, timeout=20000)
    qtbot.waitUntil(lambda: bool(said), timeout=5000)
    assert said == [mover.named(texts.MOVED)] and not running.copy.folder.exists() and len(list((stand_ins / 'Recycle Bin').iterdir())) == 1
    if system.IS_WINDOWS:
        from app import rightclick
        assert rightclick.state() == 'on'
    window.offer_setup_when_checked()


def test_a_folder_that_stayed_is_told_in_a_line_with_the_way_there(qtbot, running, empty_path, windows_recipes, monkeypatch):  # noqa: F811
    (running.copy.folder / 'film.mp4').write_text('mine')
    running(place.programs_folder() / NAME)
    note.write(note.Note(note.STARTING, str(running.copy.folder), str(there().folder), version=__version__))
    window = window_with(qtbot, *programs.NEEDED)
    window.settings_page.mover.startup()
    qtbot.waitUntil(lambda: window.strip.line is not None, timeout=20000)
    line, opened = window.strip.line, []
    assert line.words.text() == mover.named(texts.KEPT_OTHERS, folder='Downloads')
    monkeypatch.setattr(panel, 'open_folder', lambda folder, parent: opened.append(folder))
    line.buttons[0].click()
    assert opened == [running.copy.folder] and window.strip.line is None and (running.copy.folder / 'film.mp4').exists()


def line_at_start(qtbot, window):
    window.settings_page.mover.startup()
    qtbot.wait(300)
    return window.strip.line


def test_who_uses_it_from_downloads_is_told_once(qtbot, running, closes, empty_path, windows_recipes):  # noqa: F811
    window = window_with(qtbot, *programs.NEEDED)
    line = line_at_start(qtbot, window)
    assert line.words.text() == mover.named(texts.LINE_OFFER, folder='Downloads') and [key.text() for key in line.buttons] == ['Move', 'Not now']
    line.buttons[1].click()
    assert window.strip.line is None and closes == []
    assert line_at_start(qtbot, window) is None                 # not again


def test_the_line_moves_it(qtbot, running, closes, empty_path, windows_recipes):  # noqa: F811
    window = window_with(qtbot, *programs.NEEDED)
    line_at_start(qtbot, window).buttons[0].click()
    qtbot.waitUntil(lambda: bool(closes), timeout=20000)
    assert closes == [('go', __version__, {}), 'quit']


def test_a_stick_gets_no_line_but_the_row_in_settings(qtbot, running, empty_path, windows_recipes, monkeypatch):  # noqa: F811
    monkeypatch.setattr(place, 'standing', lambda copy: place.ON_PURPOSE)
    window = window_with(qtbot, *programs.NEEDED)
    assert line_at_start(qtbot, window) is None
    window.show_tool('settings')
    window.settings_page.overview.open('computer')
    assert window.settings_page.computer.move_row.isVisible()


def test_an_update_line_is_not_pushed_away_and_the_offer_comes_another_time(qtbot, running, empty_path, windows_recipes):  # noqa: F811
    from PySide6.QtWidgets import QLabel
    window = window_with(qtbot, *programs.NEEDED)
    other = QLabel('an update is ready')
    window.strip.show_line(other)
    assert line_at_start(qtbot, window) is other and window.settings.get(SAID_KEY) is not True


def test_the_row_in_settings(qtbot, running, closes, empty_path, windows_recipes):  # noqa: F811
    window = window_with(qtbot, *programs.NEEDED)
    row = window.settings_page.computer.move_row
    window.show_tool('settings')
    window.settings_page.overview.open('computer')
    assert row.isVisible() and row.note.text() == mover.named(texts.ROW_NOTE, folder='Downloads') and row.go.text() == texts.BUTTON_MOVE
    make_app(there().folder)
    row.shown()
    assert row.note.text() == mover.named(texts.ROW_NOTE_THERE, version=__version__) and row.go.text() == texts.BUTTON_OPEN
    row.go.click()
    qtbot.waitUntil(lambda: bool(closes), timeout=20000)
    assert closes[0] == ('go', __version__, {'settings': True})
    window.settings_page.mover.stay()
    window.settings_page.mover.failed.emit('The drive is full.')
    assert row.note.text() == 'The app was not moved. The drive is full.' and row.note.property('role') == 'error'


def test_a_copy_in_its_place_has_no_row(qtbot, running, empty_path, windows_recipes):  # noqa: F811
    running(place.programs_folder() / NAME)
    window = window_with(qtbot, *programs.NEEDED)
    window.show_tool('settings')
    window.settings_page.overview.open('computer')
    assert not window.settings_page.computer.move_row.isVisible()


# ----- the other copy -----

def test_a_copy_that_gave_way_can_go_or_stay(qtbot, running, stand_ins, empty_path, windows_recipes):  # noqa: F811
    running(place.programs_folder() / NAME)
    window = window_with(qtbot, *programs.NEEDED)
    window.other_started(str(running.copy.program))
    line = window.strip.line
    assert line.words.text() == texts.NOT_NEEDED.format(folder='Downloads')
    line.buttons[1].click()                                     # Keep it
    window.other_started(str(running.copy.program))
    assert window.strip.line is None and running.copy.folder.exists()
    window.settings.set(mover.KEEP_KEY, None)
    window.other_started(str(running.copy.program))
    window.strip.line.buttons[0].click()
    qtbot.waitUntil(lambda: not running.copy.folder.exists(), timeout=20000)


@pytest.mark.parametrize('what', ['newer', 'itself', 'no app', 'nothing'])
def test_only_a_copy_that_is_really_not_needed_is_spoken_of(qtbot, running, stand_ins, empty_path, windows_recipes, what):  # noqa: F811
    this = running(place.programs_folder() / NAME)
    window = window_with(qtbot, *programs.NEEDED)
    other = {'newer': lambda: make_app(stand_ins / 'Desktop' / NAME, '99.0.0').program, 'itself': lambda: this.program,
             'no app': lambda: stand_ins / 'Films' / 'x.exe', 'nothing': lambda: ''}[what]()
    window.other_started(str(other))
    assert window.strip.line is None


def test_a_running_copy_is_asked_to_leave_and_says_when_it_is_busy(qtbot, monkeypatch):
    name = f'vm-test-{os.getpid()}'
    _gone, server = single.claim([], name=name)
    incoming = single.Incoming(server)
    seen, answers = [], []
    incoming.leave.connect(lambda: seen.append('leave'))
    incoming.wake.connect(lambda: seen.append('wake'))
    incoming.came.connect(seen.append)
    import threading

    def ask():
        thread = threading.Thread(target=lambda: answers.append(handover.ask_to_leave(name)))
        thread.start()
        qtbot.waitUntil(lambda: not thread.is_alive(), timeout=10000)
        QCoreApplication.processEvents()
    ask()
    incoming.may_leave = lambda: False
    ask()
    assert answers == ['ok', 'busy'] and seen == ['leave', 'wake']
    monkeypatch.setattr(handover, 'REPLY_S', 0.3)
    monkeypatch.setattr(handover, 'CONNECT_S', 0.3)
    monkeypatch.setattr(incoming, '_read', lambda connection: None)          # a copy that hangs: it takes the message and says nothing
    server.newConnection.disconnect()
    assert handover.ask_to_leave(name) == ''                    # on this thread, so nobody reads
    incoming.stop_listening()
    assert handover.ask_to_leave(name) == ''


def test_a_start_without_files_says_which_copy_it_is(monkeypatch):
    import json
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    assert json.loads(handover.message([]))['from'] == sys.executable
    assert 'from' not in json.loads(handover.message(['a.mp4'])) and 'from' not in json.loads(handover.message([], queue=True))
    assert json.loads(handover.message([], leave=True))['leave'] is True


def test_a_window_that_makes_a_video_does_not_make_way(qtbot, empty_path, windows_recipes):  # noqa: F811
    import threading
    window = window_with(qtbot, *programs.NEEDED)
    assert window.may_make_way()
    held = threading.Event()
    window.jobs.submit('a video', 'convert', lambda job: held.wait(20))
    assert not window.may_make_way()
    held.set()


@windows
def test_the_running_copy_is_known_by_its_program_and_version(monkeypatch):
    """The program that listens here is this very Python: its number, its file and its version are real."""
    monkeypatch.setenv('VIDEO_MULTITOOL_INSTANCE', f'vm-test-meet-{os.getpid()}')
    _gone, server = single.claim([])
    assert meet._listener() == os.getpid() and Path(meet._program_of(os.getpid())).name.startswith('python')
    assert meet.version_of(sys.executable).startswith('3.') and meet.version_of(__file__) is None
    monkeypatch.setattr(meet.os, 'getpid', lambda: 1)                       # as another program sees it
    monkeypatch.setattr(sys, 'executable', r'C:\elsewhere' + '\\' + Path(meet._program_of(server.parent() and 0 or meet._listener())).name)
    assert meet.older_one('99.0.0').version.startswith('3.') and meet.older_one('0.1.0') is None
    server.close()
    assert meet.older_one('99.0.0') is None


@windows
def test_a_file_that_is_opened_never_waits_for_that_question(monkeypatch):
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(meet, 'older_one', lambda version: pytest.fail('it was asked'))
    monkeypatch.setattr(handover, 'offer', lambda *args, **options: True)
    assert handover.first([__file__]) and handover.first(['--background'])


@pytest.mark.parametrize('kind', ['offer', 'arrived', 'opened', 'stays'])
def test_no_line_is_cut_off(qtbot, running, in_language, app_look, empty_path, windows_recipes, kind):  # noqa: F811
    window = window_with(qtbot, *programs.NEEDED)
    what = {'offer': work.There(work.NOTHING), 'arrived': arrive.Result(arrive.KEPT, str(running.copy.folder), 'in use'), 'opened': running.copy.folder,
            'stays': texts.CANNOT_REPLACE.format(folder=r'D:\A folder with quite a long name\Programs\Video Multitool')}[kind]
    if kind == 'opened':
        running(place.programs_folder() / NAME)
        window = window_with(qtbot, *programs.NEEDED)
    line = panel.show(window.strip, window.settings_page.mover, kind, what)
    qtbot.wait(20)
    assert line is not None and cut_off(line) == [] and line.height() <= 64


# ----- the start -----

def test_a_second_start_waits_for_the_new_copy_and_hands_its_files_over(running, monkeypatch):
    from app import main
    answers, sent = iter([True, True, True, False]), []
    monkeypatch.setattr(note, 'under_way', lambda folder: next(answers))
    monkeypatch.setattr(handover, 'send', lambda files, queue=False, page='': sent.append((files, queue)) or len(sent) == 2)
    assert main.wait_while_moving(['a.mp4'], False) and sent == [(['a.mp4'], False)] * 2
    sent.clear()
    monkeypatch.setattr(note, 'under_way', lambda folder: False)
    assert not main.wait_while_moving([], False) and sent == []


@pytest.mark.parametrize('answer, goes_on', [('close', True), ('keep', False), ('busy', False), ('stays', False)])
def test_the_question_about_an_older_copy(qtbot, app_look, monkeypatch, answer, goes_on):
    from PySide6.QtWidgets import QMessageBox

    from app.moving import ask
    shown, sent = [], []

    def answered(box):
        shown.append(box.text())
        monkeypatch.setattr(QMessageBox, 'clickedButton', lambda self, key=box.buttons(): next(
            k for k in key if (k.text() == texts.OLDER_CLOSE) == (answer != 'keep')) if len(key) > 1 else key[0])
    monkeypatch.setattr(QMessageBox, 'exec', answered)
    monkeypatch.setattr(handover, 'send', lambda files: sent.append(files))
    monkeypatch.setattr(meet, 'ask_to_leave', lambda other: 'busy' if answer == 'busy' else 'ok')
    monkeypatch.setattr(meet, 'wait_until_gone', lambda other, between: between() and answer != 'stays')
    monkeypatch.setattr(ask, '_does_it_react', lambda: ('answered', None))           # it still talks (else: test_frozen.py)
    assert ask.go_on(meet.Other(1, 'x', '0.13.0')) == goes_on
    assert shown[0] == f'Video Multitool 0.13.0 is open. Close it and go on with {__version__}?'
    assert sent == ([[]] if answer == 'keep' else [])
    assert shown[1:] == {'busy': [texts.OLDER_BUSY.format(old='0.13.0')], 'stays': [texts.OLDER_STAYS.format(old='0.13.0')]}.get(answer, [])


@windows
def test_another_program_is_closed_by_its_x_and_seen_to_end(monkeypatch):
    """A small program with a window on this very (invisible or offscreen) desktop is not opened here: only that a program without one is noticed."""
    from core import hidden
    other = hidden.popen([sys.executable, '-c', 'import time; time.sleep(30)'])
    monkeypatch.setattr(meet, 'QUIET_S', 0.2)
    try:
        assert meet._windows_of(other.pid) == []
        assert not meet.wait_until_gone(meet.Other(other.pid, sys.executable, '0.13.0'), lambda: True, 5)       # in the tray: it stays
        assert not meet.wait_until_gone(meet.Other(other.pid, sys.executable, '0.14.0'), lambda: False, 5)      # Cancel
    finally:
        other.kill()
        other.wait()
    assert meet.wait_until_gone(meet.Other(other.pid, sys.executable, '0.13.0'), lambda: True, 5)
