"""Files that go straight to one page (``--to trim``), as Explorer's right-click menu starts the app: the command line, the hand-over to the
copy that runs, a selection that stays together, and what each page does with it. Nothing here reads or writes the registry."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QDialog

from app import focus, handover, registry as pages, rightclick, single, tray, window_texts
from app.window import MainWindow
from conftest import make_clip
from core import hidden, system
from tests.pages import need, using
from tests.test_open_files import first_step, name  # noqa: F401
from tests.test_together import as_windows_reads_it

pytestmark = pytest.mark.gui
windows = pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')
ROOT = Path(__file__).resolve().parents[1]
PAGES = [loaded.spec for loaded in pages.discover() if loaded.spec and loaded.spec.accepts]
ODD = ["with spaces & more.mp4", "it's “quoted” 100%1.mp4", 'año niño.mp4', '日本 🎵.mp4', '--queue.mp4', '^caret; (1), {2}.mp4']


# ---------- the command line ----------

def test_the_page_and_its_files_are_read_from_the_command_line(tmp_path, monkeypatch):
    (tmp_path / 'a b.mp4').write_bytes(b'')
    (tmp_path / 'trim').mkdir()                             # Explorer starts the app in the files' folder: this is not one of them
    monkeypatch.chdir(tmp_path)
    args = ['--to', 'trim', 'a b.mp4', 'gone.mp4']
    assert handover.page_in(args) == 'trim'
    assert handover.files_in(args) == [str(tmp_path / 'a b.mp4'), str(tmp_path / 'gone.mp4')]       # the window says that one is gone
    assert handover.page_in(['a b.mp4']) == '' == handover.page_in(['--queue', 'a b.mp4']) and handover.page_in(['--to']) == '?'
    assert handover.files_in(['--queue', 'a b.mp4', 'gone.mp4']) == handover.files_in(['a b.mp4', 'gone.mp4']) == [str(tmp_path / 'a b.mp4')]


def test_the_message_names_the_page_as_json_would(monkeypatch):
    monkeypatch.setattr(system, 'process_started', lambda: 1766900000.5)
    data = {'files': ['C:\\ñ "x".mp4'], 'started': 1766900000.5}
    assert handover.message(data['files'], page='trim') == json.dumps({**data, 'to': 'trim'}).encode() + b'\n'
    assert handover.message(data['files']) == json.dumps(data).encode() + b'\n'            # an ordinary one is as it was


@pytest.fixture
def running(qtbot, name):  # noqa: F811
    """The copy that runs: what it is told."""
    _handed, server = single.claim([], name)
    incoming = single.Incoming(server)
    incoming.told = []
    for signal, word in ((incoming.coming, 'coming'), (incoming.sent, 'sent'), (incoming.queued, 'queued'), (incoming.ready, 'ready'),
                         (incoming.wake, 'wake')):
        signal.connect(lambda *what, word=word: incoming.told.append((word, *what)))
    yield incoming
    server.close()


@windows
@pytest.mark.parametrize('spec', PAGES, ids=lambda spec: spec.id)
def test_what_explorer_starts_reaches_the_page_with_every_kind_of_name(qtbot, running, tmp_path, spec):
    """The very command line from the registry, read as Windows reads it, once per file."""
    files = [tmp_path / one for one in (ODD if spec is PAGES[0] else ODD[:2])]
    for file in files:
        file.write_bytes(b'')
    command = rightclick.this_command(spec.id)
    assert command.endswith(f'--to {spec.id} "%1"')
    started = [hidden.popen(as_windows_reads_it(command.replace('"%1"', f'"{file}"')), env=dict(os.environ), cwd=tmp_path) for file in files]
    qtbot.waitUntil(lambda: len(running.told) == 2, timeout=30000)
    assert running.told == [('coming', spec.id), ('sent', spec.id, single.in_order(files))]
    qtbot.waitUntil(lambda: all(one.poll() is not None for one in started), timeout=20000)
    assert {one.returncode for one in started} == {0}


@windows
def test_the_packaged_programs_first_step_knows_it_and_loads_nothing_slow(qtbot, running, tmp_path):
    video = tmp_path / ODD[1]
    video.write_bytes(b'')
    copy = first_step('--to', 'trim', str(video))
    qtbot.waitUntil(lambda: copy.poll() is not None and len(running.told) == 2, timeout=30000)
    assert (copy.returncode, copy.stdout.read()) == (0, '') and running.told[1] == ('sent', 'trim', [str(video)])


@windows
def test_without_a_running_copy_the_first_step_goes_on_and_has_loaded_nothing_slow(name):  # noqa: F811
    assert first_step('--to', 'trim', str(ROOT / 'README.md')).communicate(timeout=60)[0].strip() == 'WENT ON []'


def test_files_for_a_page_wait_for_an_app_that_is_just_moving(monkeypatch):
    from types import SimpleNamespace
    from app import main
    from app.moving import note
    from app.update import where
    sent = []
    monkeypatch.setattr(where, 'this_copy', lambda: SimpleNamespace(folder=Path('x')))
    monkeypatch.setattr(note, 'under_way', lambda folder: True)
    monkeypatch.setattr(handover, 'send', lambda files, **how: sent.append((files, how)) or True)
    assert main.wait_while_moving(['a.mp4'], False, 'trim') and sent == [(['a.mp4'], {'queue': False, 'page': 'trim'})]


def test_files_for_a_page_never_ask_about_an_older_copy(monkeypatch):
    monkeypatch.setattr(handover, '_older_one_runs', lambda args: pytest.fail('asked'))
    monkeypatch.setattr(handover, 'offer', lambda files, **how: how == {'queue': False, 'page': 'trim'})
    assert handover.first(['--to', 'trim'])


# ---------- a selection stays together ----------

@pytest.mark.parametrize('count', [1, 2, 100, 130])
def test_a_selection_comes_as_one_in_name_order_and_touches_nothing_else(qtbot, count):
    incoming = single.Incoming()
    incoming._pages_timer.setInterval(50)
    told = []
    incoming.coming.connect(lambda page: told.append(page))
    incoming.sent.connect(lambda page, paths: told.append((page, paths)))
    incoming.ready.connect(lambda *_: pytest.fail('opened in the Player'))
    incoming.queued.connect(lambda *_: pytest.fail('queued'))
    for number in range(count, 0, -1):
        incoming.add_for('trim', [f'/m/{number}.mp4'])
    assert told == ['trim']                                     # said at once: the window can come forward
    qtbot.waitUntil(lambda: len(told) == 2, timeout=5000)
    qtbot.wait(120)
    assert told[1:] == [('trim', [f'/m/{number}.mp4' for number in range(1, count + 1)])]


def test_files_for_a_page_wait_for_the_window(qtbot):
    incoming = single.Incoming(held=True)
    incoming._pages_timer.setInterval(0)
    told = []
    incoming.coming.connect(told.append)
    incoming.sent.connect(lambda page, paths: told.append(paths))
    incoming.add_for('trim', ['/m/2.mp4'])
    incoming.add_for('trim', ['/m/1.mp4'])
    qtbot.wait(50)
    assert told == []
    incoming.release()
    qtbot.waitUntil(lambda: told == ['trim', ['/m/1.mp4', '/m/2.mp4']], timeout=3000)


# As tests/test_open_files.py: the whole start up to the point where the window would be built.
WHOLE_START = ('import sys, time\nsys.path.insert(0, ".")\nfrom app import handover\nif handover.first(sys.argv[2:]):\n    print("SENT"); sys.exit()\n'
               'from PySide6.QtCore import QCoreApplication, QTimer\napp = QCoreApplication([])\ntime.sleep(0.5)\nfrom app import single\n'
               'files, page = handover.files_in(sys.argv[2:]), handover.page_in(sys.argv[2:])\nhanded, server = single.claim(files, page=page)\n'
               'if handed:\n    print("HANDED"); sys.exit()\n'
               'incoming = single.Incoming(server, held=True)\ngot = []\n'
               'incoming.sent.connect(lambda page, paths: (got.append((page, len(paths))), sum(n for _, n in got) == int(sys.argv[1]) and app.quit()))\n'
               'incoming.add_for(page, files)\nincoming.release()\nQTimer.singleShot(60000, app.quit)\napp.exec()\nprint("MINE", got)\n')


@windows
def test_many_files_for_a_page_while_no_copy_runs_make_one_app_and_one_lot(name, tmp_path):  # noqa: F811
    count = 12
    copies = [hidden.popen([sys.executable, '-c', WHOLE_START, str(count), '--to', 'trim', str(tmp_path / f'{number}.mp4')], cwd=ROOT,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=dict(os.environ)) for number in range(count)]
    said = sorted(copy.communicate(timeout=90)[0].strip() for copy in copies)
    assert said == [f"MINE [('trim', {count})]", *['SENT'] * (count - 1)], said


# ---------- in the window ----------

@pytest.fixture
def window(qtbot):
    made = MainWindow()
    qtbot.addWidget(made)
    made.show()
    qtbot.waitExposed(made)
    return made


@pytest.fixture(scope='module')
def two(tmp_path_factory):
    folder = tmp_path_factory.mktemp('two')
    return [str(make_clip(folder / one, seconds=1)) for one in ('Clip 2.mp4', 'Clip 10.mp4')]


def right_click(window, page, paths):
    """As app.main connects it."""
    window.come_to(page)
    window.give_to(page, [str(path) for path in paths])


def said(window) -> str:
    return window.bottom_bar.message()


@pytest.mark.parametrize('spec', PAGES, ids=lambda spec: spec.id)
def test_every_page_opens_with_the_files_it_was_given(qtbot, window, monkeypatch, spec, two):
    given = []
    page = window.tool_widget(spec.id)
    for way in ('accept_files', 'play_files'):
        if hasattr(page, way):
            monkeypatch.setattr(page, way, lambda paths, way=way: given.append((way, paths)))
    window.show_tool('settings')
    right_click(window, spec.id, two)
    assert window.current_id() == spec.id and given == [('play_files' if hasattr(page, 'play_files') else 'accept_files', two)]


@pytest.mark.parametrize('spec', PAGES, ids=lambda spec: spec.id)
def test_what_a_page_cannot_use_ends_in_one_sentence(qtbot, window, tmp_path, spec):
    text = tmp_path / 'notes.txt'
    text.write_text('x')
    page, lines = window.tool_widget(spec.id), []
    window.bus.message.connect(lines.append)
    before = _words(page) | {said(window)}
    right_click(window, spec.id, [text])
    qtbot.waitUntil(lambda: any(len(new) > 20 for new in (_words(page) | {said(window)} | set(lines)) - before), timeout=10000)
    qtbot.waitUntil(lambda: not window.jobs.active(), timeout=10000)
    new = {one for one in (_words(page) | {said(window)}) - before if one.endswith('.')}
    assert new and all('Traceback' not in one for one in new), new


def _words(page) -> set:
    from PySide6.QtWidgets import QLabel
    return {label.text() for label in page.findChildren(QLabel) if label.isVisibleTo(page) and label.text()}


@using('trim')
def test_a_page_for_one_video_opens_the_first_and_says_so(qtbot, window, two):
    texts = need('trim.texts')
    right_click(window, 'trim', two)
    page = window.tool_widget('trim')
    qtbot.waitUntil(lambda: page.clip is not None, timeout=20000)
    assert page.clip.path.name == 'Clip 2.mp4'
    qtbot.waitUntil(lambda: texts.ONE_AT_A_TIME in _words(page) | {said(window)}, timeout=5000)


@using('trim')
def test_marks_that_are_not_saved_are_asked_about_and_stay_after_a_no(qtbot, window, two, monkeypatch):
    texts, module = need('trim.texts'), need('trim.ui')
    page = window.tool_widget('trim')
    right_click(window, 'trim', two[:1])
    qtbot.waitUntil(lambda: page.clip is not None, timeout=20000)
    monkeypatch.setattr(page, 'unsaved', lambda: True)
    asked = []
    monkeypatch.setattr(module, 'confirm', lambda *what, **_: asked.append(what[1]) or False)
    window.show_tool('settings')
    right_click(window, 'trim', two[1:])
    assert asked == [texts.OTHER_TITLE] and page.clip.path.name == 'Clip 2.mp4'
    assert window.current_id() == 'trim' and said(window) == texts.OTHER_KEPT


@using('trim')
def test_a_busy_page_says_so_and_goes_on(qtbot, window, two, monkeypatch):
    page = window.tool_widget('trim')
    monkeypatch.setattr(page, 'working', lambda: True)
    right_click(window, 'trim', two)
    assert 'busy' in said(window) and page.clip is None and window.current_id() == 'trim'


@using('convert')
def test_a_list_gets_a_hundred_files_and_keeps_what_was_in_it(qtbot, window, two, tmp_path):
    page = window.tool_widget('convert')
    right_click(window, 'convert', two[:1])
    qtbot.waitUntil(lambda: len(page._by_path) == 1, timeout=20000)
    many = [tmp_path / f'{number}.mp4' for number in range(1, 101)]
    for file in many:
        file.write_bytes(b'x')
    right_click(window, 'convert', many)
    qtbot.waitUntil(lambda: len(page._by_path) == 101, timeout=20000)
    qtbot.waitUntil(lambda: not window.jobs.active(), timeout=30000)


@using('player', 'trim')
def test_play_plays_the_first_and_keeps_the_queue(qtbot, window, two, monkeypatch):
    session = window.tool_widget('player').session
    calls = []
    monkeypatch.setattr(session, 'add', lambda paths, **how: calls.append((paths, how)))
    right_click(window, 'player', two)
    assert calls == [(two, {'play': True})] and window.current_id() == 'player'


@pytest.mark.parametrize('page', ['no_such_page', '?', '../trim'])
def test_a_page_that_is_not_there_is_said_and_nothing_changes(window, two, page):
    before = window.current_id()
    right_click(window, page, two)
    assert said(window) == window_texts.NO_SUCH_PAGE and window.current_id() == before


@using('qr')
def test_a_page_that_takes_no_files_says_so(window, two):
    right_click(window, 'qr', two)
    assert said(window) == window_texts.NO_PAGE_TAKES


@using('trim')
def test_a_file_that_is_gone_is_named(window, tmp_path):
    right_click(window, 'trim', [tmp_path / 'gone ñ.mp4'])
    assert 'gone ñ.mp4' in said(window) and window.current_id() == 'trim'


@using('trim', 'convert')
@pytest.mark.parametrize('restart', [True, False])
def test_when_the_answer_is_a_restart_the_files_wait_for_the_next_copy(qtbot, window, two, monkeypatch, restart):
    """For every page they were sent to, and once. Who just quits does not find them at the next start."""
    from app import latefiles
    from app import window as module
    for page in ('trim', 'convert'):
        monkeypatch.setattr(window.tool_widget(page), 'accept_files', lambda files: pytest.fail('the old copy took them'))
    monkeypatch.setattr(module.launch, 'start_new_copy', lambda: None)
    monkeypatch.setattr(MainWindow, '_quit_application', lambda self: None)
    question = QDialog(window)
    question.setModal(True)
    question.show()
    right_click(window, 'trim', two)
    right_click(window, 'convert', two[:1])
    qtbot.waitUntil(lambda: len(window._files_wait) == 2, timeout=5000)
    question.reject()
    assert window.restart_app() if restart else window.quit_app()
    qtbot.wait(300)
    assert latefiles.take() == ([('trim', [str(path) for path in two]), ('convert', [str(two[0])])] if restart else [])
    assert latefiles.take() == []


def test_files_that_were_kept_too_long_or_are_damaged_are_forgotten(monkeypatch):
    from app import latefiles
    latefiles.keep([('trim', ['a.mp4'])])
    monkeypatch.setattr(latefiles.time, 'time', lambda real=latefiles.time.time: real() + 3600)
    assert latefiles.take() == [] and not latefiles._path().exists()
    for broken in ('', '[]', '{"at": "x", "files": 3}', '{"at": 1}'):
        latefiles._path().write_text(broken)
        assert latefiles.take() == [] and not latefiles._path().exists()


@using('trim')
def test_files_that_come_just_before_an_update_wait_until_it_is_clear(qtbot, window, two, monkeypatch):
    given = []
    monkeypatch.setattr(window.tool_widget('trim'), 'accept_files', given.append)
    window.settings_page.updates.finishing = True
    right_click(window, 'trim', two)
    qtbot.wait(300)
    assert given == [] and len(window._files_wait) == 1
    window.settings_page.updates.finishing = False                  # it did not come to that
    qtbot.waitUntil(lambda: given == [two], timeout=5000)
    assert window._files_wait == []


@using('trim')
def test_while_a_question_is_open_the_files_wait_for_the_answer(qtbot, window, two, monkeypatch):
    given = []
    monkeypatch.setattr(window.tool_widget('trim'), 'accept_files', given.append)
    window.show_tool('settings')
    question = QDialog(window)
    question.setModal(True)
    question.show()
    assert QApplication.activeModalWidget() is question
    right_click(window, 'trim', two)
    qtbot.wait(500)
    assert given == [] and window.current_id() is None              # Settings, as it was
    question.reject()
    qtbot.waitUntil(lambda: given == [two], timeout=5000)
    assert window.current_id() == 'trim'


@using('trim')
def test_from_the_tray_and_minimized_it_comes_to_the_front(qtbot, window, monkeypatch, two):
    monkeypatch.setattr(tray, 'available', lambda: True)
    monkeypatch.setattr(window.tool_widget('trim'), 'accept_files', lambda paths: None)
    window.hide()
    right_click(window, 'trim', two)
    assert window.isVisible() and window.current_id() == 'trim'
    window.showMinimized()
    right_click(window, 'trim', two)
    assert not window.isMinimized()
    window.ctx.settings.set(focus.SETTING, False)               # "Bring the window forward when I open files" is off
    window.showMinimized()
    right_click(window, 'trim', two)
    assert window.isMinimized()
    window.hide()                                               # hidden in the tray nobody would see that anything happened
    right_click(window, 'trim', two)
    assert window.isVisible()


@using('trim', 'convert')
def test_a_start_for_a_page_builds_that_page_first(qtbot, isolated_settings, two):
    isolated_settings.set('window', {'page': 'convert'})
    made = MainWindow(lazy=True, files=two, to='trim')
    qtbot.addWidget(made)
    assert made.current_id() == 'trim' and list(made.tool_widgets) == ['trim']
    made.come_to('trim')
    assert not made.isVisible()                                 # app.main shows it, once the page is ready
    made.open_before_shown()
    lost = MainWindow(lazy=True, files=two, to='no_such_page')
    qtbot.addWidget(lost)
    assert lost.current_id() is not None
