"""Opening video files with the app from Explorer or Finder. One running copy (other copies hand their files over and
quit), files gathered in a sensible order, the Windows registration (a fake registry everywhere; the real one, under
test-only names, only on Windows), the Mac app's video types, and the Settings row. No default app is ever changed:
tests use test-only names and made-up extensions."""
from __future__ import annotations

import json
import os
import plistlib
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtGui import QFileOpenEvent
from PySide6.QtWidgets import QApplication

from app import fileassoc, handover, single
from core import hidden, media, system
from core.errors import MultitoolError

pytestmark = pytest.mark.gui
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def name(monkeypatch):
    """A socket name of this test's own, so no real running copy of the app is ever reached."""
    value = f'vmt-test-{uuid.uuid4().hex[:10]}'
    monkeypatch.setenv(single.NAME_ENV, value)
    return value


# ----- order -----

def test_a_selection_is_put_in_folder_then_natural_name_order_without_repeats():
    given = ['/m/b/10 c.mkv', '/m/b/02 b.mkv', '/m/a/Z.mp4', '/m/b/1 a.mkv', '/m/b/02 b.mkv', '/m/a/y.mp4']
    assert single.in_order(given) == ['/m/a/y.mp4', '/m/a/Z.mp4', '/m/b/1 a.mkv', '/m/b/02 b.mkv', '/m/b/10 c.mkv']


def test_the_socket_name_is_per_user_and_can_be_changed_for_tests(monkeypatch):
    monkeypatch.delenv(single.NAME_ENV, raising=False)
    assert single.server_name().startswith('VideoMultitool-')
    monkeypatch.setenv(single.NAME_ENV, 'a b/c')
    assert single.server_name() == 'a_b_c'


# ----- one running copy -----

# As app.main does: first the hand-over without Qt, then the Qt way under the lock. Prints which one worked.
HAND_OVER = ('import sys\nfrom app import handover\nif handover.send(sys.argv[1:]):\n    print("SENT"); sys.exit()\n'
             'assert "PySide6" not in sys.modules\n'
             'from PySide6.QtCore import QCoreApplication\napp = QCoreApplication([])\n'
             'from app import single\nhanded, server = single.claim(sys.argv[1:])\nprint("HANDED" if handed else "MINE")\n')


def start_copy(*files):
    """Another start of the app, as Explorer makes one per selected file (only the hand-over part)."""
    return hidden.popen([sys.executable, '-c', HAND_OVER, *files], cwd=ROOT, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, text=True, env=dict(os.environ))


def test_copies_started_together_hand_their_files_to_the_running_one_in_order(qtbot, name):
    handed, server = single.claim([], name)
    assert not handed and server is not None
    incoming = single.Incoming(server)
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    files = [f'/videos/{n} video.mp4' for n in (7, 3, 12, 1, 5)]
    copies = [start_copy(file) for file in files]                 # all at once, like Explorer with five files
    qtbot.waitUntil(lambda: all(c.poll() is not None for c in copies), timeout=30000)
    # None became a second window. Normally all go the fast way; a Windows pipe busy for over a second uses Qt's.
    assert all(c.stdout.read().strip() in ('SENT', 'HANDED') for c in copies)
    qtbot.waitUntil(lambda: sum(len(paths) for paths, _ in batches) == 5, timeout=10000)
    # Usually one batch in name order. On a slow computer (GitHub's Windows machine) the copies can arrive in parts:
    # then each part is in order and every part after the first says it belongs to the same selection.
    assert sorted(p for paths, _ in batches for p in paths) == sorted(files)
    assert all(paths == single.in_order(paths) for paths, _ in batches)
    assert [more for _, more in batches] == [False] + [True] * (len(batches) - 1)
    server.close()


def test_a_copy_delayed_before_handover_still_joins_its_selection(qtbot, name, tmp_path):
    _, server = single.claim([], name)
    incoming = single.Incoming(server)
    incoming._timer.setInterval(0)
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    marker = tmp_path / 'ready'
    code = ('import sys; from pathlib import Path; from PySide6.QtCore import QCoreApplication; '
            'app = QCoreApplication([]); from app import single; from core import system; '
            'part = Path(sys.argv[1] + ".part"); part.write_text(repr(system.process_started())); part.rename(sys.argv[1]); '
            'input(); sys.exit(0 if single.claim(["late.mp4"])[0] else 1)')
    clicked = time.time()                       # both files were opened now, however long this copy takes to load
    with hidden.popen([sys.executable, '-c', code, str(marker)], cwd=ROOT, stdin=subprocess.PIPE) as copy:
        try:
            qtbot.waitUntil(marker.exists, timeout=15000)
            if not system.IS_WINDOWS:           # only Windows tells when a program really started (core.system)
                clicked = float(marker.read_text())
            incoming.add(['first.mp4'], started=clicked)
            qtbot.waitUntil(lambda: len(batches) == 1)
            copy.stdin.write(b'go\n')
            copy.stdin.flush()
            qtbot.waitUntil(lambda: copy.poll() is not None, timeout=15000)
            assert copy.returncode == 0
            qtbot.waitUntil(lambda: len(batches) == 2)
            assert batches == [(['first.mp4'], False), (['late.mp4'], True)]
        finally:
            if copy.poll() is None:
                copy.terminate()


def test_a_start_without_files_only_brings_the_window_forward(qtbot, name):
    handed, server = single.claim([], name)
    incoming = single.Incoming(server)
    woken = []
    incoming.wake.connect(lambda: woken.append(True))
    copy = start_copy()
    qtbot.waitUntil(lambda: copy.poll() is not None and bool(woken), timeout=30000)
    assert copy.stdout.read().strip() == 'SENT'
    server.close()


def test_a_copy_hands_over_without_loading_qt(qtbot, name):
    """Python's own socket (Mac) or named pipe (Windows) reaches Qt's server."""
    handed, server = single.claim([], name)
    incoming = single.Incoming(server)
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    copy = start_copy('/videos/x video.mp4')
    qtbot.waitUntil(lambda: copy.poll() is not None and bool(batches), timeout=30000)
    assert copy.stdout.read().strip() == 'SENT'
    assert batches == [(['/videos/x video.mp4'], False)]
    server.close()


# The packaged Windows program's first step: the script PyInstaller runs before its own preparations.
FIRST_STEP = ('import sys\nsys.path.insert(0, ".")\n'
              'exec(compile(open("packager/hooks/first_hand_over.py", encoding="utf-8").read(), "first", "exec"))\n'
              'slow = {"json", "re", "logging", "pathlib", "getpass", "socket", "inspect", "shutil", "secrets", "PySide6"} & set(sys.modules)\n'
              'print("WENT ON", sorted(slow))\n')


def first_step(*args, code=FIRST_STEP, cwd=ROOT):
    return hidden.popen([sys.executable, '-I', '-c', code, *args], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                        env=dict(os.environ))


def test_the_packaged_programs_first_step_hands_the_files_over_and_quits(qtbot, name, tmp_path):
    video = tmp_path / "Süß 'é' 日本.mp4"
    video.write_bytes(b'')
    _handed, server = single.claim([], name)
    incoming = single.Incoming(server)
    batches, queued = [], []
    incoming.ready.connect(lambda paths, more: batches.append(paths))
    incoming.queued.connect(queued.append)
    copy = first_step(str(video), '--background')
    qtbot.waitUntil(lambda: copy.poll() is not None and bool(batches), timeout=30000)
    assert (copy.returncode, copy.stdout.read(), batches) == (0, '', [[str(video)]])      # it quit before going on
    copy = first_step('--queue', str(video))
    qtbot.waitUntil(lambda: copy.poll() is not None and bool(queued), timeout=30000)
    assert (copy.returncode, copy.stdout.read(), queued, len(batches)) == (0, '', [[str(video)]], 1)
    server.close()


@pytest.mark.skipif(not system.IS_WINDOWS, reason='only the Windows program has this step')
def test_the_first_step_goes_on_without_a_running_copy_and_loads_nothing_slow(name):
    copy = first_step(str(ROOT / 'README.md'))
    assert copy.communicate(timeout=60)[0].strip() == 'WENT ON []' and copy.returncode == 0


def test_an_error_in_the_first_step_leaves_the_normal_start_alone(name):
    broken = 'import sys\nsys.path.insert(0, ".")\nfrom app import handover\nhandover.send = None\n' + FIRST_STEP
    copy = first_step(code=broken)
    assert copy.communicate(timeout=60)[0].startswith('WENT ON') and copy.returncode == 0


def test_the_message_is_what_json_would_write(monkeypatch):
    monkeypatch.setattr(system, 'process_started', lambda: 1766900000.1234567)
    files = ['C:\\Filme\\Süß "live".mp4', '/m/日本 🎵.mkv', '/m/odd \udce9 \n.avi', '']
    data = {'files': files, 'started': 1766900000.1234567}
    assert handover.message(files) == json.dumps(data).encode() + b'\n'
    assert handover.message([], queue=True) == json.dumps({**data, 'files': [], 'queue': True}).encode() + b'\n'


def test_the_user_in_the_name_is_pythons_own_answer(monkeypatch):
    import getpass
    monkeypatch.delenv(single.NAME_ENV, raising=False)
    monkeypatch.setenv('LOGNAME', '')
    monkeypatch.setenv('USER', 'Jörg M.²')
    assert getpass.getuser() == 'Jörg M.²' and single.server_name() == 'VideoMultitool-J_rg_M._'
    monkeypatch.delenv('USER')
    monkeypatch.delenv('LOGNAME')
    assert handover._user() == getpass.getuser()


def test_files_are_handed_over_with_their_whole_path(monkeypatch, tmp_path):
    (tmp_path / 'a.mp4').write_bytes(b'')
    monkeypatch.chdir(tmp_path)
    assert handover.files_in(['--queue', 'a.mp4', 'gone.mp4']) == [str(tmp_path / 'a.mp4')]


# As the packaged program and app.main do it together, up to the point where the window would be built. A pause where Qt is loaded.
WHOLE_START = ('import sys, time\nsys.path.insert(0, ".")\nfrom app import handover\nif handover.first(sys.argv[1:]):\n    print("SENT"); sys.exit()\n'
               'from PySide6.QtCore import QCoreApplication, QTimer\napp = QCoreApplication([])\ntime.sleep(0.5)\nfrom app import single\n'
               'files = handover.files_in(sys.argv[1:])\nhanded, server = single.claim(files, queue=True)\n'
               'if handed:\n    print("HANDED"); sys.exit()\n'
               'incoming = single.Incoming(server)\ngot = []\n'
               'incoming.queued.connect(lambda paths: (got.append(len(paths)), len(paths) and sum(got) == int(sys.argv[2]) and app.quit()))\n'
               'incoming.add(files, queue=True)\nQTimer.singleShot(60000, app.quit)\napp.exec()\nprint("MINE", sum(got), len(got))\n')


@pytest.mark.skipif(not system.IS_WINDOWS, reason='only Explorer starts one copy per file')
def test_many_files_queued_at_once_while_no_copy_runs_make_one_app(name, tmp_path):
    """The others wait for the first one without loading Qt, and nothing gets lost."""
    count = 12
    files = [tmp_path / f'{number}.mp4' for number in range(count)]
    for file in files:
        file.write_bytes(b'')
    copies = [hidden.popen([sys.executable, '-c', WHOLE_START, '--queue', str(count), str(file)], cwd=ROOT, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, env=dict(os.environ)) for file in files]
    said = sorted(copy.communicate(timeout=90)[0].strip() for copy in copies)
    assert said[0].startswith(f'MINE {count}') and set(said[1:]) == {'SENT'}, said


@pytest.mark.skipif(not system.IS_WINDOWS, reason='a Windows matter')
def test_the_mark_of_a_starting_copy_goes_when_it_listens(name):
    assert handover._starts_first() and handover._starts_first()            # it is this copy's own
    ask = 'import sys\nsys.path.insert(0, ".")\nfrom app import handover\nprint(handover._starts_first())\n'
    another = lambda: hidden.run([sys.executable, '-c', ask], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.strip()   # noqa: E731
    assert another() == 'False'
    _handed, server = single.claim([], name)
    assert handover._starting is None and another() == 'True'
    server.close()


@pytest.mark.alone
def test_the_fast_hand_over_gives_up_when_no_copy_runs(name):
    t = time.perf_counter()
    assert handover.send(['/videos/a.mp4'], name) is False
    assert time.perf_counter() - t < 0.5                          # a failed attempt costs a cold start nothing


@pytest.mark.skipif(system.IS_WINDOWS, reason='a crashed copy leaves a socket file only on a Mac')
def test_the_fast_hand_over_gives_up_on_a_crashed_copys_socket(name):
    import socket
    path = handover.socket_path(name)
    left = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    left.bind(path)
    left.close()                                                  # the file stays, nobody answers
    try:
        assert handover.send(['/videos/a.mp4'], name) is False
    finally:
        os.unlink(path)


def test_the_fast_hand_over_finds_qts_socket(qtbot, name):
    if system.IS_WINDOWS:
        pytest.skip('Windows pipes have fixed names')
    handed, server = single.claim([], name)
    assert Path(server.fullServerName()) == Path(handover.socket_path(name))
    server.close()


# GitHub's Mac tests crashed when a test's Incoming was gone but one of its connections was still being deleted.
# Run in its own Python, so the bug coming back fails this test instead of crashing the whole run.
OUTLIVE = '''
import gc, sys
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication
from app import single
app = QApplication([])
server = QLocalServer()
assert server.listen(sys.argv[1])
incoming = single.Incoming(server)
del server
client = QLocalSocket()
client.connectToServer(sys.argv[1])
assert client.waitForConnected(2000)
client.write(b'{"files": []}\\n')
client.flush()
client.waitForBytesWritten(2000)
for _ in range(200):
    app.processEvents()
    if client.waitForReadyRead(10):
        break
assert bytes(client.readAll()) == b'ok\\n'
del incoming                       # only the open connection is left: deleting it must not free anything twice
gc.collect()
client.disconnectFromServer()
for _ in range(200):
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
print('done')
'''


def test_a_connection_closing_after_its_receiver_is_gone_does_not_crash(name):
    done = hidden.run([sys.executable, '-c', OUTLIVE, name], cwd=ROOT, capture_output=True, text=True, timeout=60,
                      env=dict(os.environ, QT_QPA_PLATFORM='offscreen'))
    assert done.returncode == 0 and done.stdout.strip() == 'done', (done.returncode, done.stderr[-2000:])


def test_connection_handlers_do_not_keep_their_receiver_alive(qtbot):
    import gc
    import weakref
    calls = []
    incoming = single.Incoming()
    incoming.wake.connect(lambda: calls.append('woken'))
    handler = single.weakly(incoming._closed)
    gone = weakref.ref(incoming)
    handler(SimpleNamespace(deleteLater=lambda: calls.append('deleted')))
    assert calls == ['deleted']                          # works while the receiver exists
    del incoming
    gc.collect()
    assert gone() is None                                # the handler did not keep it alive
    handler(SimpleNamespace(deleteLater=lambda: calls.append('again')))
    assert calls == ['deleted']                          # and does nothing once it is gone


def test_a_copy_that_crashed_does_not_block_the_next_start(qtbot, name):
    handed, server = single.claim([], name)
    server.close()                                                # nobody answers any more
    handed, again = single.claim(['/videos/a.mp4'], name)
    assert not handed and again is not None and again.isListening()
    again.close()


def test_the_macs_open_file_events_are_gathered_too(qtbot):
    incoming = single.Incoming()
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    for path in ('/m/2.mp4', '/m/1.mp4'):                         # Finder sends one event per file
        assert incoming.eventFilter(QApplication.instance(), QFileOpenEvent(path))
    qtbot.waitUntil(lambda: len(batches) == 2, timeout=3000)
    assert batches == [(['/m/2.mp4'], False), (['/m/1.mp4'], True)]     # the first goes at once, the second belongs to it
    assert not incoming.eventFilter(QApplication.instance(), QEvent(QEvent.Type.Show))


# ----- what opened files do -----

@pytest.fixture
def window(qtbot, monkeypatch):
    from app.window import MainWindow
    win = MainWindow()
    qtbot.addWidget(win)
    win.taken = []
    monkeypatch.setattr(win, 'take_files', lambda paths, first, play, rest: win.taken.append(paths))        # which page takes them: tests/test_handoffs.py
    return win


def test_opened_files_reach_the_window_and_the_rest_of_a_selection_too(qtbot, window):
    incoming = single.Incoming()
    incoming.ready.connect(window.open_paths)                       # as app.main does
    incoming.add(['/m/2.mp4'], started=time.time())
    assert window.taken == [['/m/2.mp4']]
    incoming.add(['/m/3.mp4', '/m/1.mp4'], started=time.time())
    qtbot.waitUntil(lambda: len(window.taken) == 2, timeout=3000)
    assert window.taken[1] == ['/m/1.mp4', '/m/3.mp4']


def test_opening_files_brings_a_minimized_window_back_unless_the_setting_is_off(window):
    from app import focus
    window.show()
    window.showMinimized()
    assert window.isMinimized() and focus.enabled(window.ctx.settings)         # on without ever being switched
    window.open_paths(['/m/a.mp4'])
    assert not window.isMinimized() and window.taken[-1] == ['/m/a.mp4']
    window.showMinimized()
    window.open_paths(['/m/b.mp4'], True)                       # the rest of a selection does not pull it up once more
    assert window.isMinimized() and window.taken[-1] == ['/m/b.mp4']
    window.settings_page.computer.bring_forward.setChecked(False)                        # the Settings switch
    assert window.ctx.settings.get(focus.SETTING) is False
    window.open_paths(['/m/c.mp4'])                                             # still opened, but the window stays put
    assert window.isMinimized() and window.taken[-1] == ['/m/c.mp4']
    window.settings_page.computer.bring_forward.setChecked(True)
    window.open_paths(['/m/d.mp4'])
    assert not window.isMinimized()


def test_a_copy_started_by_explorer_lets_the_running_one_take_the_front(monkeypatch):
    from app import focus, handover
    calls = []
    monkeypatch.setattr(focus, 'allow_foreground', lambda: calls.append(True))
    handover.send(['a.mp4'], name='no-such-copy-running')       # nobody listens: only the permission matters here
    assert calls == [True]


def test_delayed_copies_join_and_a_new_open_later_is_its_own(qtbot, monkeypatch):
    now = 100.0
    monkeypatch.setattr(single, 'time', SimpleNamespace(time=lambda: now))
    incoming = single.Incoming()
    incoming._timer.setInterval(0)
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))

    incoming.add(['/m/3.mp4'], started=99)
    qtbot.waitUntil(lambda: not incoming._timer.isActive())
    now += 10
    incoming.add(['/m/12.mp4'], started=99)                     # started with the selection: belongs to it
    qtbot.waitUntil(lambda: len(batches) == 2)
    now += 1
    incoming.add(['/m/new.mp4'], started=now)                   # a later, separate open: its own
    qtbot.waitUntil(lambda: len(batches) == 3 and not incoming._timer.isActive())
    incoming.add(['/m/finder.mp4'])  # Finder events have no sender process
    qtbot.waitUntil(lambda: batches[-1][0] == ['/m/finder.mp4'])
    assert batches == [(['/m/3.mp4'], False), (['/m/12.mp4'], True), (['/m/new.mp4'], False),
                       (['/m/finder.mp4'], False)]


@pytest.mark.parametrize('seconds_later', [1.0, 1.5, 2.0])
def test_a_second_double_click_soon_after_the_first_is_opened_at_once(qtbot, monkeypatch, seconds_later):
    """Another double-click in Explorer a second or two later is a new selection, even when its copy started
    before the first file reached the running app (the first copy is slow to start) or within a second of it."""
    now = 100.0
    monkeypatch.setattr(single, 'time', SimpleNamespace(time=lambda: now))
    incoming = single.Incoming()
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    incoming.add(['/m/one.mp4'], started=98.0)                  # its copy took 2 s to reach the running app
    incoming.add(['/m/two.mp4'], started=98.0 + seconds_later)  # clicked a moment later, before that (or just after)
    assert batches[0] == (['/m/one.mp4'], False)
    assert batches[1] == (['/m/two.mp4'], False)                # on its own, not added


def test_a_selection_whose_copies_start_close_together_still_belongs_together(qtbot, monkeypatch):
    now = 100.0
    monkeypatch.setattr(single, 'time', SimpleNamespace(time=lambda: now))
    incoming = single.Incoming()
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    for number in range(40):                                    # 40 copies, 50 ms apart: 2 s from first to last
        incoming.add([f'/m/{number:02}.mp4'], started=98.0 + number * 0.05)
    qtbot.waitUntil(lambda: len(batches) == 2, timeout=3000)
    assert batches[0] == (['/m/00.mp4'], False)
    assert batches[1][1] is True and len(batches[1][0]) == 39   # all the others belong to it


def test_windows_creation_time_conversion_and_fallback(monkeypatch):
    import ctypes

    ticks = (11644473600 + 1234) * 10_000_000
    available = True

    def get_process_times(handle, creation, *unused):
        assert handle == 42
        creation._obj.dwHighDateTime = ticks >> 32
        creation._obj.dwLowDateTime = ticks & 0xffffffff
        return available

    kernel = SimpleNamespace(GetCurrentProcess=lambda: 42, GetProcessTimes=get_process_times)
    monkeypatch.setattr(ctypes, 'windll', SimpleNamespace(kernel32=kernel), raising=False)
    monkeypatch.setattr(system, 'IS_WINDOWS', True)
    assert system.process_started() == 1234
    available = False
    assert system.process_started() == system._FIRST_IMPORTED


@pytest.mark.skipif(os.name != 'nt', reason='Explorer uses the Windows process creation time')
def test_windows_reports_the_creation_time_even_when_python_starts_late():
    before = time.time()
    code = ('import time; observed = time.time(); time.sleep(0.05); from core import system; '
            'print(system.process_started(), observed)')
    started, observed = map(float, hidden.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, check=True).stdout.split())
    assert before <= started <= observed


def test_only_video_types_are_offered():
    assert {'.mp4', '.mkv', '.mov', '.webm', '.avi', '.m4v'} <= media.VIDEO
    assert not media.VIDEO & {'.mp3', '.flac', '.wav', '.jpg', '.png', '.gif', '.srt'}
    assert fileassoc.video_extensions() == sorted(media.VIDEO)


# ----- Windows: the registry, as values (checked everywhere) -----

class FakeRegistry:
    """A registry in a dict: {key: {name: (data, kind)}}."""

    def __init__(self, seed=None):
        self.keys = {key: dict(values) for key, values in (seed or {}).items()}

    def set(self, value):
        self.keys.setdefault(value.key, {})[value.name] = (value.data, value.kind)

    def get(self, key, name):
        return self.keys.get(key, {}).get(name, (None,))[0]

    def delete_value(self, key, name):
        self.keys.get(key, {}).pop(name, None)

    def delete_if_empty(self, key):
        if self.keys.get(key) == {} and not any(other.startswith(key + '\\') for other in self.keys):
            del self.keys[key]

    def delete_tree(self, key):
        for other in [k for k in self.keys if k == key or k.startswith(key + '\\')]:
            del self.keys[other]


PATHS = (Path(r'C:\Video Tools\video-multitool\.venv\Scripts\pythonw.exe'),
         Path(r'C:\Video Tools\video-multitool\run.pyw'), Path(r'C:\Video Tools\video-multitool\assets\a.ico'))


def test_the_windows_registration_is_per_user_and_never_sets_a_default():
    values = fileassoc.windows_values(*PATHS)
    by = {(v.key, v.name): v for v in values}
    prog = r'Software\Classes\VideoMultitool.VideoFile.1'
    command = by[(prog + r'\shell\open\command', '')].data
    assert command == rf'"{PATHS[0]}" "{PATHS[1]}" "%1"'                       # quoted: the folder has a space
    assert by[(prog + r'\shell\open', 'MultiSelectModel')].data == 'Player'      # a selection of up to 100 files
    assert by[(prog, 'AllowSilentDefaultTakeOver')].kind == fileassoc.NONE      # Windows never makes it default itself
    assert by[(prog + r'\Application', 'ApplicationName')].data == 'Video Multitool'
    assert by[(r'Software\RegisteredApplications', 'Video Multitool')].data == r'Software\VideoMultitool\Capabilities'
    for extension in fileassoc.video_extensions():
        assert by[(rf'Software\Classes\{extension}\OpenWithProgids', 'VideoMultitool.VideoFile.1')].kind == 'none'
        assert by[(r'Software\VideoMultitool\Capabilities\FileAssociations', extension)].data == fileassoc.PROG_ID
    assert not any('.mp3' in v.key or v.name in ('.mp3', '.jpg') for v in values)
    for value in values:              # nothing that decides a default: an extension key itself, UserChoice, the machine
        key = value.key.lower()
        if key.startswith('software\\classes\\.'):
            assert key.endswith('\\openwithprogids'), value
        assert 'userchoice' not in key and not key.startswith(('hkey_local', 'software\\microsoft'))


def test_setting_up_and_removing_leaves_other_apps_alone():
    other = {r'Software\Classes\.mp4\OpenWithProgids': {'VLC.mp4': ('', 'none')},
             r'Software\RegisteredApplications': {'VLC': ('Software\\VideoLAN\\Capabilities', 'sz')},
             r'Software\Classes\.mp4': {'': ('VLC.mp4', 'sz')}}
    registry = FakeRegistry(other)
    fileassoc.set_up_windows(registry, paths=PATHS)
    assert fileassoc.windows_state(registry, pythonw=Path(r'C:\elsewhere\pythonw.exe')) == 'moved'
    assert registry.get(r'Software\Classes\.mp4', '') == 'VLC.mp4'                      # the default is untouched
    fileassoc.remove_windows(registry)
    assert all(registry.keys.get(key) == values for key, values in other.items())     # other apps exactly as before
    assert not any('VideoMultitool' in key or any('VideoMultitool' in n or 'Video Multitool' in n for n in values)
                   for key, values in registry.keys.items())
    assert fileassoc.windows_state(registry) == 'off'


def test_the_state_says_when_it_is_set_up_for_this_folder():
    registry = FakeRegistry()
    fileassoc.set_up_windows(registry, paths=(PATHS[0], fileassoc.ROOT / 'run.pyw', PATHS[2]))
    assert fileassoc.windows_state(registry, pythonw=PATHS[0]) == 'on'


def test_the_default_apps_link():
    assert fileassoc.default_apps_link() == 'ms-settings:defaultapps?registeredAppUser=Video%20Multitool'


@pytest.mark.skipif(not system.IS_WINDOWS, reason='the real registry exists only on Windows')
def test_the_real_registry_under_test_only_names_is_written_and_removed():
    names = fileassoc.test_names(f'Pytest{uuid.uuid4().hex[:6]}')
    extensions = ['.vmtestvideo']                                   # a made-up type: no real file type is touched
    real = fileassoc.WindowsRegistry()
    try:
        fileassoc.set_up_windows(real, names, extensions, PATHS)
        prog = fileassoc.CLASSES + names.prog_id
        assert real.get(prog + r'\shell\open\command', '') == fileassoc.open_command(PATHS[0], PATHS[1])
        assert real.get(prog + r'\shell\open', 'MultiSelectModel') == 'Player'
        assert real.get(fileassoc.REGISTERED, names.app_name) == names.app_key + r'\Capabilities'
        assert real.get(r'Software\Classes\.vmtestvideo\OpenWithProgids', names.prog_id) in ('', None, b'')
        assert fileassoc.windows_state(real, names, PATHS[0]) == 'moved'
    finally:
        fileassoc.remove_windows(real, names, extensions)
        real.delete_tree(r'Software\Classes\.vmtestvideo')
    assert real.get(fileassoc.CLASSES + names.prog_id + r'\shell\open\command', '') is None
    assert real.get(fileassoc.REGISTERED, names.app_name) is None


# ----- macOS -----

def test_the_mac_app_declares_videos_as_a_viewer_that_takes_no_default():
    types = fileassoc.document_types()
    assert all(t['CFBundleTypeRole'] == 'Viewer' and t['LSHandlerRank'] == 'Alternate' for t in types)
    assert types[0]['LSItemContentTypes'] == ['public.movie']
    extensions = types[1]['CFBundleTypeExtensions']
    assert {'mp4', 'mkv', 'mov'} <= set(extensions) and not {'mp3', 'flac'} & set(extensions)
    bundle = Path('/x/A.app')
    assert fileassoc.lsregister_command(bundle) == [system.LSREGISTER, '-f', str(bundle)]


@pytest.mark.skipif(not system.IS_MAC, reason='the .app is made only on a Mac (iconutil)')
def test_the_made_mac_app_has_the_video_types(tmp_path):
    from app.shortcut import create_mac
    bundle = create_mac(tmp_path)
    info = plistlib.loads((bundle / 'Contents' / 'Info.plist').read_bytes())
    assert info['CFBundleDocumentTypes'] == fileassoc.document_types()


def test_registering_with_launch_services_is_checked(tmp_path):
    ran = []
    good = fileassoc.set_up_mac(tmp_path / 'A.app', run=lambda args, **k: ran.append(args) or
                                subprocess.CompletedProcess(args, 0, '', ''))
    assert good == tmp_path / 'A.app' and ran == [fileassoc.lsregister_command(tmp_path / 'A.app')]
    with pytest.raises(MultitoolError) as problem:
        fileassoc.set_up_mac(tmp_path / 'A.app', run=lambda args, **k: subprocess.CompletedProcess(args, 1, '', 'nope'))
    assert 'did not accept' in str(problem.value) and 'nope' in str(problem.value)


# ----- the Settings group -----

@pytest.fixture
def settings_page(qtbot, isolated_settings):
    from app.settings.page import SettingsPage
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    page = SettingsPage(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(page)
    return page


def test_settings_set_up_on_a_mac_makes_it_the_app_for_videos(qtbot, settings_page, monkeypatch, stand_ins):
    from app.settings.computer import section as module
    monkeypatch.setattr(module.system, 'IS_MAC', True)
    monkeypatch.setattr(module.system, 'IS_WINDOWS', False)
    done = []
    def make(stop):
        done.append(True)
        stand_ins.mkdir()
        (stand_ins / 'opens.json').write_text('[".mp4", ".mkv", ".mov"]')          # what macOS says afterwards
    monkeypatch.setattr(module.fileassoc, 'make_standard_mac', make)
    settings_page.computer.open_with_setup.click()
    qtbot.waitUntil(lambda: settings_page.computer.open_with_note.text() == 'MP4, MKV and 1 more type open with Video Multitool.', timeout=5000)
    assert done == [True] and settings_page.computer.now()[0].startswith('Opens videos')


@pytest.mark.skipif(not system.IS_WINDOWS, reason='it asks Windows')
def test_settings_set_up_on_windows_opens_windows_page_and_remove_undoes_it(qtbot, settings_page, monkeypatch, stand_ins):
    from app.settings.computer import section as module
    from app.openwith import beside
    before = {r'Software\Classes\.mp4': {'': ('VLC.mp4', 'sz')}, r'Software\Classes\.mkv\OpenWithProgids': {'VLC.mkv': ('', 'none')},
              fileassoc.REGISTERED: {'VLC': (r'Software\VLC\Capabilities', 'sz')}}
    registry = FakeRegistry(before)
    monkeypatch.setattr(fileassoc, 'windows_state', lambda: 'on' if any(fileassoc.PROG_ID in key for key in registry.keys) else 'off')
    set_up, remove = fileassoc.set_up_windows, fileassoc.remove_windows          # the real ones, on a fake registry
    monkeypatch.setattr(module.fileassoc, 'set_up_windows', lambda: set_up(registry, paths=PATHS))
    monkeypatch.setattr(module.fileassoc, 'remove_windows', lambda: remove(registry))
    opened = []
    monkeypatch.setattr(beside, '_open_windows_page', lambda: opened.append(True))
    settings_page.computer.open_with_setup.click()
    qtbot.waitUntil(lambda: bool(opened), timeout=5000)
    window = beside._open
    assert window.isVisible() and settings_page.computer.open_with_note.text() == 'No video type opens with Video Multitool yet.'
    stand_ins.mkdir()
    (stand_ins / 'opens.json').write_text('[".mp4", ".mkv"]')
    window.refresh()
    window.close()
    assert settings_page.computer.open_with_note.text() == 'MP4 and MKV open with Video Multitool.' and beside._open is None
    settings_page.computer.open_with_remove.click()
    assert 'Removed' in settings_page.computer.open_with_note.text()
    assert registry.keys == before                              # every key and value as it stood there before


def test_settings_says_plainly_when_setting_up_fails(qtbot, settings_page, monkeypatch):
    from app.settings.computer import section as module
    monkeypatch.setattr(module.system, 'IS_MAC', True)

    def refuse(stop):
        raise MultitoolError('macOS did not accept the app as a choice for video files.')
    monkeypatch.setattr(module.fileassoc, 'make_standard_mac', refuse)
    settings_page.computer.open_with_setup.click()
    qtbot.waitUntil(lambda: settings_page.computer.open_with_note.text().startswith('That did not work'), timeout=5000)
    assert settings_page.computer.open_with_note.property('role') == 'error' and settings_page.computer.open_with_setup.isEnabled()


def test_the_first_file_is_handed_on_at_once_and_the_rest_of_the_selection_follows(qtbot, monkeypatch):
    """No waiting before the first file; copies started together (even arriving much later) belong together."""
    now = 100.0
    monkeypatch.setattr(single, 'time', SimpleNamespace(time=lambda: now))
    incoming = single.Incoming()
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    incoming.add(['/m/3.mp4'], started=99.6)
    assert batches == [(['/m/3.mp4'], False)]                  # at once, before any timer
    incoming.add(['/m/12.mp4'], started=99.7)
    incoming.add(['/m/1.mp4'], started=100.4)                  # started after the handover, but with the selection
    qtbot.waitUntil(lambda: len(batches) == 2, timeout=3000)
    assert batches[1] == (['/m/1.mp4', '/m/12.mp4'], True)
    now = 130.0
    incoming.add(['/m/later.mp4'], started=129.9)              # a new open much later is its own
    assert batches[2] == (['/m/later.mp4'], False)


def test_files_wait_while_held_and_go_together_on_release(qtbot):
    incoming = single.Incoming(held=True)
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    incoming.add(['/m/2.mp4'])
    incoming.add(['/m/1.mp4'])
    assert batches == []
    incoming.release()
    assert batches == [(['/m/1.mp4', '/m/2.mp4'], False)]


# ----- files that only join the queue (--queue) -----

def test_a_hundred_queued_files_come_as_one_and_touch_no_selection(qtbot):
    """Explorer starts one copy per file; each says so, and some come while a video is being opened."""
    incoming = single.Incoming()
    incoming._queue_timer.setInterval(50)
    batches, queued = [], []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    incoming.queued.connect(queued.append)
    incoming.add(['/m/film.mp4'], started=time.time())
    for number in range(100, 0, -1):
        incoming.add([f'/m/{number}.mp4'], started=time.time(), queue=True)
    qtbot.waitUntil(lambda: bool(queued), timeout=5000)
    qtbot.wait(120)
    assert queued == [[f'/m/{number}.mp4' for number in range(1, 101)]] and batches == [(['/m/film.mp4'], False)]


def test_queued_files_wait_for_the_window_too(qtbot):
    incoming = single.Incoming(held=True)
    incoming._queue_timer.setInterval(0)
    queued, batches = [], []
    incoming.queued.connect(queued.append)
    incoming.ready.connect(lambda paths, more: batches.append(paths))
    incoming.add(['/m/2.mp4'], queue=True)
    incoming.add(['/m/1.mp4'], queue=True)
    qtbot.wait(50)
    assert queued == []
    incoming.release()
    qtbot.waitUntil(lambda: queued == [['/m/1.mp4', '/m/2.mp4']], timeout=3000)
    assert batches == []


def test_a_queue_order_without_files_does_not_bring_the_window_forward(qtbot, name):
    _handed, server = single.claim([], name)
    incoming = single.Incoming(server)
    woken = []
    incoming.wake.connect(lambda: woken.append(1))
    copy = first_step('--queue', 'gone.mp4')
    qtbot.waitUntil(lambda: copy.poll() is not None, timeout=30000)
    qtbot.wait(100)
    assert copy.stdout.read() == '' and woken == []
    server.close()


def test_a_copy_that_only_queues_leaves_the_front_alone(monkeypatch):
    from app import focus
    calls = []
    monkeypatch.setattr(focus, 'allow_foreground', lambda: calls.append(True))
    handover.send(['a.mp4'], name='no-such-copy-running', queue=True)
    assert calls == []


def test_only_the_macs_open_file_events_watch_the_whole_app():
    """docs/speed.md: such a filter puts every event of every widget through Python."""
    found = []
    for package in ('app', 'core', 'tools'):
        for path in (ROOT / package).rglob('*.py'):
            if 'tests' not in path.parts:
                found += [f'{path.relative_to(ROOT).as_posix()}: {line.strip()}' for line in path.read_text('utf-8').splitlines()
                          if re.search(r"(?:\bapp|\bqApp|instance\(\))\.installEventFilter\(", line)]
    assert found == ['app/single.py: app.installEventFilter(incoming)']
