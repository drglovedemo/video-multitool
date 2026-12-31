"""The log on disk (core/applog.py) and the Log tab's times and buttons."""
import re
import sys
import threading
import time

import pytest

from app import window_texts
from core import applog
from core.applog import AppLog


@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.setattr(applog.faulthandler, 'enable', lambda file: None)       # pytest's own stays in place
    monkeypatch.setattr(applog.faulthandler, 'disable', lambda: None)
    monkeypatch.setattr(applog, 'GATHER_S', 0.01)
    made = AppLog(tmp_path / 'settings')
    made.start()
    yield made
    made.stop()


def test_lines_are_kept_with_date_and_time_across_runs(log, tmp_path):
    log.write('first')
    log.write('two\nlines: ñ')
    log.stop()
    again = AppLog(tmp_path / 'settings')
    again.start()
    again.write('next day')
    again.stop()
    text = (tmp_path / 'settings' / applog.LOG).read_text('utf-8')
    assert re.fullmatch(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)  first\n\d.{18}  two\nlines: ñ\n\d.{18}  next day\n', text)


def test_two_files_of_limited_size(log, monkeypatch):
    monkeypatch.setattr(applog, 'MAX_BYTES', 300)
    for number in range(40):
        log.write(f'line {number:02d} ' + 'x' * 20)
        log.flush()
    new, old = log.path, log.path.with_name(applog.OLD)
    assert new.stat().st_size <= 300 and old.stat().st_size <= 300
    assert 'line 39' in new.read_text('utf-8')
    assert sorted(p.name for p in new.parent.glob('*.log')) == [applog.LOG, applog.OLD, applog.CRASH]


@pytest.mark.alone
def test_a_locked_file_holds_nobody_up_and_loses_nothing(log, monkeypatch):
    real, blocked = AppLog._append, [True]
    monkeypatch.setattr(AppLog, '_append', lambda self, lines: False if blocked[0] else real(self, lines))
    begun = time.monotonic()
    for number in range(200):
        log.write(f'line {number}')
    assert time.monotonic() - begun < 1
    assert log.flush(0.05) is False
    blocked[0] = False
    assert log.flush(5)
    lines = log.path.read_text('utf-8').splitlines()
    assert [line.split('  ')[1] for line in lines] == [f'line {n}' for n in range(200)]


def test_what_a_crash_left_is_in_the_log_of_the_next_start(tmp_path, monkeypatch):
    monkeypatch.setattr(applog.faulthandler, 'enable', lambda file: None)
    monkeypatch.setattr(applog.faulthandler, 'disable', lambda: None)
    (tmp_path / applog.CRASH).write_text('Fatal Python error: Segmentation fault', 'utf-8')
    log = AppLog(tmp_path)
    log.start()
    log.stop()
    text = log.path.read_text('utf-8')
    assert applog.CRASH_NOTE in text and 'Segmentation fault' in text
    assert (tmp_path / applog.CRASH).read_bytes() == b''


@pytest.mark.parametrize('path', [r'D:\Videos\Summer trip.mp4', r"D:\Videos\It's Summer (2).mp4", r'\\nas\share\Summer trip.mp4',
                                  r"\\nas\It's Summer\a.mp4", '//nas/share/Summer trip.mp4', '/Users/me/Summer trip.mp4', "/Volumes/It's Summer/a.mp4"])
def test_no_name_of_a_file_stays_in_an_error(path):
    for text in (str(PermissionError(13, 'denied', path)), f'denied: "{path}": 5', f'denied: {path}: 5'):
        cleaned = applog.without_paths(text)
        assert 'Summer' not in cleaned and 'nas' not in cleaned and 'denied' in cleaned and '<file>' in cleaned


def test_what_is_no_path_stays():
    for text in ('a\\b', 'https://github.com/a/b', 'a // b', "it's there", 'x \\\\ y', 'frame=3 time=00:00:01.20', 'line 5, in run'):
        assert applog.without_paths(text) == text
    assert applog.without_paths('File "C:\\It\'s here\\core\\jobs.py", line 5, in run') == 'File "jobs.py", line 5, in run'


def test_nothing_is_written_until_the_app_starts_it(isolated_settings):
    applog.write('from a test')
    assert applog.file() is None and not list(isolated_settings.path.parent.glob('*.log'))


@pytest.mark.gui
def test_the_window_and_jobs_write_to_it_and_background_errors_too(qtbot, log, monkeypatch):
    from app.window import MainWindow, install_excepthook
    monkeypatch.setattr(applog, '_current', log)
    monkeypatch.setattr(sys, 'excepthook', sys.excepthook)
    monkeypatch.setattr(threading, 'excepthook', threading.excepthook)
    window = MainWindow()
    qtbot.addWidget(window)
    install_excepthook(window)
    window.jobs.submit('Read', 'Convert', lambda job: job.log('one video'), ask_before_close=False).thread.join(5)

    def broken():
        raise PermissionError(13, 'nobody saw this before', 'D:\\Videos\\Summer.mp4' if sys.platform == 'win32' else '/Users/me/Summer.mp4')
    thread = threading.Thread(target=broken, name='reader')
    thread.start()
    thread.join(5)
    assert log.flush(5)
    text = log.path.read_text('utf-8')
    assert '[Read] one video' in text and 'background (reader)' in text and 'nobody saw this before' in text
    assert 'Summer' not in text and 'test_applog.py' in text        # no file names; of the program's own files they stay
    late = window.jobs.submit('Late', 'Convert', lambda job: None, start=False, ask_before_close=False)
    window.jobs.stop(1)
    late.log('said while closing')
    assert log.flush(5) and '[Late] said while closing' in log.path.read_text('utf-8')


@pytest.mark.gui
def test_the_log_tab_has_times_and_its_two_buttons(qtbot, log, monkeypatch):
    from app import activity
    from app.activity import ActivityDrawer, LogView
    from core.jobs import JobManager
    drawer = ActivityDrawer(JobManager(), LogView())
    qtbot.addWidget(drawer)
    drawer.show()
    assert drawer.copy_log.isHidden() and drawer.open_log.isHidden()
    drawer.tabs.setCurrentWidget(drawer.log_view)
    assert drawer.copy_log.isVisible() and drawer.open_log.isVisible()
    drawer.log_view.append_line('hello')
    copied = []
    monkeypatch.setattr(activity.QGuiApplication, 'clipboard',
                        lambda: type('Clip', (), {'setText': lambda self, text: copied.append(text)})())
    drawer.copy_log.click()
    assert re.fullmatch(r'\d\d:\d\d:\d\d  hello', copied[0]) and drawer.copy_log.text() == window_texts.LOG_COPIED

    opened = []
    monkeypatch.setattr(activity.QDesktopServices, 'openUrl', lambda url: opened.append(url.toLocalFile()) or True)
    drawer.open_log.click()
    assert opened == [] and window_texts.LOG_NO_FILE in drawer.log_view.toPlainText()
    monkeypatch.setattr(applog, '_current', log)
    log.write('x')
    drawer.open_log.click()
    assert [path.rsplit('/', 1)[-1] for path in opened] == [applog.LOG]
    drawer.tabs.setCurrentWidget(drawer.panel)
    assert drawer.copy_log.isHidden()


@pytest.mark.parametrize('text, cleaned', [
    (r"denied: D:\V\The dogs' party.mp4: 5", 'denied: <file>: 5'),
    (r"denied: D:\V\Rock 'n roll secret.mkv", 'denied: <file>'),
    ('gone: /Users/me/Part 2: the end.mp4', 'gone: <file>'),
    ("[Errno 13] denied: '/Applications/Secret/x y'", "[Errno 13] denied: '<file>'"),
    ('no room in /mnt/films and /opt/x', 'no room in <file><file>'),
    ('~/Movies/Secret and file:///Users/me/Secret.mp4', '<file><file>'),
    (r'D:\v\Secret.mp4 failed in foo.py', '<file>'),
    ('File "C:\\a b\\foo.py", line 5, in x', 'File "foo.py", line 5, in x'),
    ('from https://github.com/x/releases/a.zip, 16:9, 3/4', 'from https://github.com/x/releases/a.zip, 16:9, 3/4')])
def test_the_end_of_a_name_goes_too(text, cleaned):
    assert applog.without_paths(text) == cleaned


def test_every_way_into_the_log_takes_the_paths_out(log, monkeypatch, qtbot):
    """The callers used to have to think of it, and seven did not."""
    from app.window import LogSink
    from core.jobs import JobManager
    monkeypatch.setattr(applog, '_current', log)
    sink, shown = LogSink(), []
    sink.line.connect(shown.append)
    sink.write(r'one: D:\V\Secret one.mp4')
    jobs = JobManager(log=sink.show)
    job = jobs.submit('Convert 1 video', 'Convert', lambda job: job.log(r'two: D:\V\Secret two.mp4'))
    qtbot.waitUntil(lambda: len(shown) == 2, timeout=5000)
    log.flush()
    assert 'Secret' not in ' '.join([*shown, *job.lines(), log.path.read_text('utf-8')])
    assert 'one: <file>' in shown[0] and 'two: <file>' in shown[1]
