"""Shared test fixtures.

The clips are made with ffmpeg in a temporary folder: tiny, and with a picture that changes every second, so a test can
tell which part of a clip it got. Tests never touch the real settings or output folder, never open a window or a sound
device, and never use the internet (except those marked ``online``, with ``--online``).
"""
from __future__ import annotations

import hashlib
import importlib
import itertools
import os
import shutil
import socket
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

# Tests never show windows or take over the mouse/keyboard.
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
# No animations in tests (core.motion): layout and timing tests stay exact. Animation tests switch them on.
os.environ.setdefault('VIDEO_MULTITOOL_MOTION', 'off')        # core.identity.ENV_MOTION

ROOT = Path(__file__).resolve().parent
# Stand-in programs (a few bytes named ffprobe.exe) are started by the pages' own checks: Windows must hand that error
# back instead of opening a box on the screen and holding the test. Importing core.proc does it.
sys.path.insert(0, str(ROOT))
import core.proc  # noqa: E402,F401
from core import hidden  # noqa: E402

if os.name == 'nt':
    # Everything the tests start ends with them, however they end (a time limit, Task Manager): nothing is left behind.
    from core import winjob
    _everything = winjob.Job.new()
    if _everything is not None:
        _everything.add_this_program()
    from packager import share
    share.as_in_front()             # the tests' hidden windows are as quick as the app's real ones


def pytest_addoption(parser):
    parser.addoption('--online', action='store_true', help='also run tests that use the internet')


@pytest.fixture(scope='session', autouse=True)
def _graphics_card():
    """``TESTS_WITHOUT_GRAPHICS_CARD=1``: the card is busy (a game is running), so no test may use it."""
    if os.environ.get('TESTS_WITHOUT_GRAPHICS_CARD'):
        os.environ['QT_FFMPEG_DECODING_HW_DEVICE_TYPES'] = ','          # playback on the processor
        engine = importlib.import_module('core.encode.engine')
        try_it = engine.Engine._try
        engine.Engine._try = lambda self, encoder: encoder in engine.SOFTWARE.values() and try_it(self, encoder)
    yield


def pytest_collection_modifyitems(config, items):
    if share := os.environ.pop('TESTS_SHARE', ''):              # packager/run_tests.py runs a long file in several pieces: "2/5" is the third of five
        mine, pieces = map(int, share.split('/'))
        config.hook.pytest_deselected(items=[item for number, item in enumerate(items) if number % pieces != mine])
        items[:] = items[mine::pieces]
    if config.getoption('--online'):
        return
    skip = pytest.mark.skip(reason='needs --online')
    for item in items:
        if 'online' in item.keywords:
            item.add_marker(skip)


# these send signals to a window
WINDOW_THREADS = ('job:', 'check-programs', 'sweep-temp-folders', 'save-settings', 'frames')


def _stop_loading_pictures():
    """What the app does when it closes: the pictures a page still waits for would hold up every test's end."""
    for module, stop in (('core.strip', 'stop_all'), ('core.playback.errands', 'close')):
        if module in sys.modules:
            getattr(sys.modules[module], stop)()


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_teardown(item):
    """Wait for the background threads before pytest-qt deletes the test's windows. A job counts as ended a
    moment before its last signals are sent; deleting its window in that moment can crash the whole run without a message."""
    _stop_loading_pictures()
    threads = [thread for thread in threading.enumerate() if thread.name.startswith(WINDOW_THREADS)]
    for thread in threads:
        job = getattr(thread, 'job', None)
        if job is not None and job.active:
            job.token.cancel()                  # closing the window would do the same
    for thread in threads:
        thread.join(2)
    result = yield
    _delete_closed_windows()
    return result


_held: dict = {}
_numbers = itertools.count()


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_pyfunc_call(pyfuncitem):
    """Hold the test's windows from its last line on, as the app holds its own, until the next test has ended. pytest-qt remembers them only
    weakly: Python could take one apart while Qt was drawing it, and the whole run ended without a message. One that Qt deletes is let go."""
    try:
        return (yield)
    finally:
        widgets = sys.modules.get('PySide6.QtWidgets')
        if widgets is not None and widgets.QApplication.instance() is not None:
            _held.clear()
            for window in widgets.QApplication.topLevelWidgets():
                number = next(_numbers)
                _held[number] = window
                window.destroyed.connect(lambda *_, number=number: _held.pop(number, None))


def _delete_closed_windows():
    """pytest-qt closes a test's windows and asks Qt to delete them, but Qt waits for the next event loop. Until then each
    one is styled again with every theme switch, which made later tests several times slower."""
    widgets = sys.modules.get('PySide6.QtWidgets')
    if widgets is not None and widgets.QApplication.instance() is not None:
        from PySide6.QtCore import QCoreApplication, QEvent
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


class FakeRegistry:
    """A registry in a dict ({(key, name): data}), so no test writes the real one (Start with Windows)."""

    def __init__(self):
        self.values = {}

    def set(self, value):
        self.values[(value.key, value.name)] = value.data

    def get(self, key, name):
        return self.values.get((key, name))

    def delete_value(self, key, name):
        self.values.pop((key, name), None)

    def delete_if_empty(self, key):
        pass

    def delete_tree(self, key):
        for found in [k for k in self.values if k[0] == key or k[0].startswith(key + '\\')]:
            del self.values[found]


@pytest.fixture(params=['en', 'es-MX'])
def in_language(request):
    """The window built in English and in Spanish (Spanish text runs ~30% longer; both must fit)."""
    from core import language

    def use(code):
        language.use(code)
        for name in [name for name in sys.modules if name.startswith('tools.') and name.endswith('.tool')]:
            importlib.reload(sys.modules[name])         # a page's name is read once, when the app starts
    use(request.param)
    yield request.param
    use(language.ENGLISH)


@pytest.fixture(autouse=True)
def fake_run_registry(monkeypatch):
    """Start with Windows, "Open with" and Explorer's right-click entry use a fake registry in every test."""
    from app import autostart, fileassoc, rightclick
    fake = FakeRegistry()
    for module in (autostart, fileassoc, rightclick):
        monkeypatch.setattr(module, 'default_registry', lambda: fake)
    return fake


@pytest.fixture(autouse=True)
def stand_ins(tmp_path, monkeypatch):
    """Programs, Downloads, the desktop and the Recycle Bin of every test are folders of its own (``app/trial.py``), also for a program it starts."""
    monkeypatch.setenv('VIDEO_MULTITOOL_TRIAL', str(tmp_path / 'trial'))
    return tmp_path / 'trial'


@pytest.fixture(autouse=True)
def never_the_real_app(monkeypatch):
    """The person's own copy may be open while the tests run. No test, and no program a test starts, can find it: here the app has another name, and a new
    one each time."""
    from core import identity
    monkeypatch.setenv(identity.ENV_INSTANCE, f'vm-test-{os.getpid()}-{next(_numbers)}')


@pytest.fixture(autouse=True)
def fake_start_menu(tmp_path, monkeypatch):
    """The Start menu of every test is a folder of its own."""
    from app import startmenu
    folder = tmp_path / 'Start menu'
    monkeypatch.setattr(startmenu, 'folder', lambda: folder)
    return folder


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Every test gets its own settings file and output folder, with English chosen as the language (as after the
    first start; tests of the language step clear it) and in use."""
    from core import language, settings
    monkeypatch.setenv('VIDEO_MULTITOOL_CONFIG', str(tmp_path / 'settings' / 'settings.json'))
    settings.reset()
    assert settings.config_path().is_relative_to(tmp_path), 'tests would write into the real settings'
    settings.current().set('output_root', str(tmp_path / 'Output'))
    settings.current().set(language.SETTING, language.ENGLISH)
    assert settings.current().flush()
    yield settings.current()
    settings.reset()
    if language.current() != language.ENGLISH or language._apart:
        language.use(language.ENGLISH)


@pytest.fixture(autouse=True)
def the_look_goes_back(isolated_settings):
    """A test that chose dark leaves the next one what the tests begin with: light, and no style sheet. (Asked for
    after ``isolated_settings`` and before a test's own fixtures, so it is the last to put things back.)"""
    yield
    theme = sys.modules.get('core.theme')
    if theme is not None and theme.is_dark():
        theme.apply('light', restyle=False)
        theme.plain()


@pytest.fixture(autouse=True)
def no_internet(request, monkeypatch):
    """A test that reaches for the internet fails (only this computer itself may be asked)."""
    if 'online' in request.keywords:
        return
    real = socket.getaddrinfo

    def local_only(host, *args, **kwargs):
        if host not in (None, '', 'localhost', '127.0.0.1', '::1', b'localhost'):
            raise OSError(f'no internet in tests: {host}')
        return real(host, *args, **kwargs)
    monkeypatch.setattr(socket, 'getaddrinfo', local_only)


def two_look_alikes(folder: Path, content: bytes, suffix='.mp4') -> list[Path]:
    """Masse and Maße as two files. A Mac's usual drive takes these names for one and the same file: then there is
    nothing to tell apart, and the test is skipped."""
    folder.mkdir(exist_ok=True)
    pair = [folder / f'Masse{suffix}', folder / f'Maße{suffix}']
    for path in pair:
        path.write_bytes(content)
    if pair[0].samefile(pair[1]):
        pytest.skip('this drive takes both names for the same file')
    return pair


def ffmpeg(*args):
    program = shutil.which('ffmpeg')
    if program is None:
        pytest.fail('These tests need ffmpeg and ffprobe on PATH (see README.md).')
    done = hidden.run([program, '-hide_banner', '-v', 'error', '-nostdin', '-y', *map(str, args)], capture_output=True)
    if done.returncode:
        raise RuntimeError(f'ffmpeg {args}: {done.stderr.decode("utf-8", "replace")[-1500:]}')


CODECS = {
    '.mp4': ['-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac'],
    '.mov': ['-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac'],
    '.mkv': ['-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac'],
    '.webm': ['-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8', '-c:a', 'libopus'],
    '.avi': ['-c:v', 'mpeg4', '-c:a', 'mp3'],
}
# The picture's colour in each second of a test clip (then again from the start): which second is this frame from?
SECOND_COLOURS = ('red', 'lime', 'blue', 'yellow', 'magenta', 'cyan', 'white', 'gray')


def make_clip(path: Path, *, seconds=2, size=(160, 90), fps=10, sound=True, key_every=1.0, extra=()) -> Path:
    """A small clip: one plain colour per second (``SECOND_COLOURS``), a 440 Hz tone, a key frame every ``key_every`` s.
    ``extra``: more output options, placed last."""
    whole = int(-(-seconds // 1))
    inputs = []
    for second in range(whole):
        colour = SECOND_COLOURS[second % len(SECOND_COLOURS)]
        inputs += ['-f', 'lavfi', '-i', f'color=c={colour}:s={size[0]}x{size[1]}:r={fps}:d=1']
    joined = ''.join(f'[{number}:v]' for number in range(whole)) + f'concat=n={whole}:v=1[v]'
    if sound:
        inputs += ['-f', 'lavfi', '-i', f'sine=frequency=440:sample_rate=48000:duration={seconds}']
    ffmpeg(*inputs, '-filter_complex', joined, '-map', '[v]', *(['-map', f'{whole}:a'] if sound else []),
           '-t', seconds, *CODECS[path.suffix.lower()], '-g', max(1, round(fps * key_every)), *extra, path)
    return path


@pytest.fixture(scope='session')
def fixture_dir(tmp_path_factory):
    folder = tmp_path_factory.mktemp('fixtures')
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda suffix: make_clip(folder / f'clip{suffix}'), CODECS))
    return folder


@pytest.fixture
def sources(fixture_dir, tmp_path):
    """A private copy of one small clip per file type (clip.mp4, clip.mov, clip.mkv, clip.webm, clip.avi)."""
    target = tmp_path / 'Clips'
    shutil.copytree(fixture_dir, target)
    return target


def snapshot(folder: Path) -> dict[str, str]:
    result = {}
    for path in sorted(Path(folder).rglob('*')):
        if path.is_file():
            result[str(path.relative_to(folder))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


@pytest.fixture
def guard(isolated_settings):
    from core.safety import current_guard
    return current_guard()


@pytest.fixture
def ctx(isolated_settings):
    """What the window gives a page: for tests of one page without the window. Its jobs are stopped afterwards."""
    from core import safety, settings
    from core.bus import Bus
    from core.jobs import JobManager
    from core.toolkit import Context
    jobs = JobManager()
    yield Context(settings=settings.current(), jobs=jobs, bus=Bus(), log=print, guard=safety.current_guard)
    for job in jobs.active():
        job.cancel()


@pytest.fixture
def app_look(qapp):
    """The app's own fonts, sizes and colours, for tests that measure. Switched back afterwards."""
    from core import fonts, theme
    from core.style import AppStyle
    font, sheet, style = qapp.font(), qapp.styleSheet(), qapp.style().objectName()
    fonts.load()
    qapp.setStyle(AppStyle())
    theme.apply('dark')
    yield
    theme.apply('dark', restyle=False)
    qapp.setStyleSheet(sheet)
    qapp.setFont(font)
    qapp.setStyle(style or 'fusion')
