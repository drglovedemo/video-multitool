"""An update the app gets by itself: how often it looks, the quiet line, closing at every step, and what goes wrong on the way. The site is
a small server on this computer (tests/sites.py) with a made-up release list; the "app" is a folder of the test's own."""
from __future__ import annotations

import dataclasses
import json
import os
import shutil
import threading
import time
from pathlib import Path

import pytest

from app.update import prepare, releases, runner, swap, texts
from core import __version__, system
from core.errors import Cancelled
from core.jobs import CANCELLED, FAILED
from core.proc import CancelToken
from tests.sites import FOUR, SIX, Addresses, Files, trusting
from tests.test_update import (NEWER, OLDER, FakeHelper, a_release, a_zip, github, installed, leftovers, make_page, made_ready,  # noqa: F401
                               no_start_check, release_of, sha, window)

pytestmark = pytest.mark.gui
NEWEST = '99.6.0'
APP = a_zip({'Video Multitool/Video Multitool.exe': b'the new program' * 10, 'Video Multitool/_internal/parts': os.urandom(400_000)})


class GitHub(Files):
    """The made-up site: a release list and what it names."""

    def publish(self, version, data=APP, **changes):
        release = a_release(version, data=data, **changes)
        path = release['assets'][0]['browser_download_url'].removeprefix('https://files.test')
        self.files[path] = data
        self.listed = [release, *getattr(self, 'listed', [a_release(OLDER)])]
        self.files['/list'] = json.dumps(self.listed).encode()
        return path

    @property
    def fetched(self):
        return [start for path, start in self.sent if path != '/list']

    @property
    def looked(self):
        return sum(path == '/list' for path, _start in self.sent)


@pytest.fixture
def net(monkeypatch):
    context = trusting()
    monkeypatch.setattr(system, 'ssl_context', lambda: context)
    monkeypatch.setattr(releases, 'RELEASES_API', 'https://files.test/list')
    monkeypatch.setattr(releases, 'DOWNLOADS', 'https://files.test/download/')
    monkeypatch.setattr(prepare, 'RETRY_WAITS_S', (0, 0))
    monkeypatch.setattr(prepare.GitHub.__init__, '__defaults__', (lambda text: None, (0, 0)))
    made = GitHub({})
    made.publish(NEWER)
    Addresses(monkeypatch, (SIX, 'dead'), (FOUR, made))         # a network whose IPv6 leads nowhere
    yield made
    made.listener.close()


@pytest.fixture
def start(qtbot, isolated_settings, installed, no_start_check):
    """A start of the app: its Settings page with the updates in it. ``start.lines``: the log."""
    pages = []

    def begin(**saved):
        for key, value in saved.items():
            isolated_settings.set(key, value)
        lines = []
        page = make_page(isolated_settings, lines)
        qtbot.addWidget(page)
        page.updates.said, page.updates.asked = [], []
        page.updates.ready_quietly.connect(lambda: page.updates.said.append(page.updates.prepared.release.version))
        page.updates.ready.connect(lambda: page.updates.asked.append(True))
        page.updates.lines = lines
        pages.append(page)
        page.updates.quiet_check()
        return page.updates
    yield begin
    for page in pages:
        page.ctx.jobs.stop(5)


def until(qtbot, what):
    qtbot.waitUntil(what, timeout=20000)


def rest(qtbot, updates):
    """Everything that was begun is over."""
    until(qtbot, lambda: updates.state not in (runner.CHECKING, runner.RUNNING)
          and not [thread for thread in threading.enumerate() if thread.name.startswith('update-')])
    qtbot.wait(60)


def close(updates):
    """The app is closed: what is at work is stopped, and nobody is told."""
    updates.ctx.jobs.stop(10)
    updates.ctx.settings.flush()


def untouched(installed):
    return (installed.folder / f'{prepare.NAME}.exe').read_bytes() == b'the old program' and len(list(installed.folder.iterdir())) == 1


# ----- how often -----

def test_how_often_it_looks():
    assert list(releases.EVERY) == ['start', 'day', 'week', 'month', 'never'] and releases.USUAL_EVERY == 'day' and releases.THEN[0] == 'ready'
    now = 1_800_000_000
    for name, days in (('day', 1), ('week', 7), ('month', 30)):
        assert not releases.due(now - days * 86400 + 60, now, releases.EVERY[name]) and releases.due(now - days * 86400, now, releases.EVERY[name])
    assert set(texts.EVERY_CHOICES) == set(releases.EVERY) and set(texts.THEN_CHOICES) == set(releases.THEN)


@pytest.mark.parametrize('every, since_days, looks', [('start', 0, 1), ('day', 0.5, 0), ('day', 1.1, 1), ('week', 6, 0), ('week', 7.1, 1),
                                                      ('month', 29, 0), ('month', 31, 1), ('never', 900, 0), ('nonsense', 1.1, 1), ([], 0.5, 0)])
def test_it_looks_as_often_as_it_was_told(qtbot, net, start, every, since_days, looks):
    updates = start(update_every=every, update_then='tell', update_checked=time.time() - since_days * 86400)
    rest(qtbot, updates)
    updates.quiet_check()                                       # the timer of an app that stays open
    rest(qtbot, updates)
    assert net.looked == looks and net.fetched == []


def test_never_still_leaves_the_button(qtbot, net, start):
    updates = start(update_every='never')
    updates.check_now()
    rest(qtbot, updates)
    assert net.looked == 1 and updates.state == runner.AVAILABLE and net.fetched == [] and not updates.said      # the button only looks


def test_the_two_settings_are_there_and_saved(qtbot, net, isolated_settings, installed):
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    every, then = page.general.every_row.box, page.general.then_row.box
    assert (every.currentText(), then.currentText()) == ('Every day', 'Download it') and page.general.every_row not in page.general.absent
    assert isolated_settings.get(runner.EVERY_KEY) is None                      # nothing is written before somebody chooses
    every.setCurrentIndex(every.findData('week'))
    then.setCurrentIndex(then.findData('tell'))
    assert (isolated_settings.get(runner.EVERY_KEY), isolated_settings.get(runner.THEN_KEY)) == ('week', 'tell')
    assert (page.updates.every, page.updates.then) == ('week', 'tell')


def test_the_source_version_has_no_use_for_them(qtbot, isolated_settings):
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    assert {page.general.every_row, page.general.then_row} <= page.general.absent


# ----- by itself -----

def test_it_is_fetched_checked_and_tried_without_a_word(qtbot, net, start, installed, no_start_check):
    updates = start()
    rest(qtbot, updates)
    assert updates.state == runner.READY and updates.said == [NEWER] and not updates.asked and untouched(installed)
    assert no_start_check == [(updates.prepared.new / f'{prepare.NAME}.exe', NEWER)] and updates.job.quiet
    assert sorted(path.name for path in updates.prepared.work.iterdir()) == ['new', prepare.READY_FILE]
    again = start()                                             # the next start knows it, and says so again
    rest(qtbot, again)
    assert again.state == runner.READY and again.said == [NEWER] and len(net.fetched) == 1


def test_just_tell_me_only_tells_and_update_is_still_a_press(qtbot, net, start, installed):
    updates = start(update_then='tell')
    rest(qtbot, updates)
    assert updates.state == runner.AVAILABLE and net.fetched == [] and leftovers(installed.folder.parent) == []
    updates.start_update()
    rest(qtbot, updates)
    assert updates.state == runner.READY and updates.asked == [True] and not updates.said and not updates.job.quiet
    changed = start(update_then='tell', update_found=dataclasses.asdict(updates.release))
    rest(qtbot, changed)


def test_choosing_download_it_begins_with_the_one_already_found(qtbot, net, start):
    updates = start(update_then='tell')
    rest(qtbot, updates)
    updates.ctx.settings.set(runner.THEN_KEY, 'ready')
    until(qtbot, lambda: updates.state == runner.READY)
    assert updates.said == [NEWER]


def test_a_newer_version_takes_the_place_of_the_one_that_was_ready(qtbot, net, start, installed):
    updates = start()
    rest(qtbot, updates)
    first = updates.prepared.work
    net.publish(NEWEST)
    updates.ctx.settings.set(runner.CHECKED_KEY, time.time() - 2 * 86400)
    updates.quiet_check()                                       # in the same session: the app stayed open
    until(qtbot, lambda: updates.said == [NEWER, NEWEST])
    long_ago = time.time() - 3600
    os.utime(first, (long_ago, long_ago))
    updates.quiet_check()
    rest(qtbot, updates)
    until(qtbot, lambda: leftovers(installed.folder.parent) == [updates.prepared.work.name])
    assert updates.prepared.release.version == NEWEST


# ----- what goes wrong -----

@pytest.mark.parametrize('trouble, said', [('checksum', 'arrived damaged'), ('cut off', 'stopped before the end'), ('gone', 'problem right now'),
                                           ('silent', 'did not answer'), ('drive', 'space'), ('full', 'full'), ('test start', 'did not start')])
def test_a_failure_stands_in_activity_only_and_the_next_look_tries_again(qtbot, net, start, installed, no_start_check, monkeypatch, trouble, said):
    from app.setup import install
    path = net.publish(NEWER)
    with monkeypatch.context() as patch:
        if trouble == 'checksum':
            net.files[path] = APP[:-1] + b'?'
        elif trouble == 'cut off':
            net.cut = [10**6, 1000, 1000, 1000]                 # (the list itself comes whole)
        elif trouble == 'gone':
            del net.files[path]
        elif trouble == 'silent':
            patch.setattr(install, 'TIMEOUT_S', 0.6)
            patch.setattr(prepare, 'check', lambda *_args: releases.newest(json.dumps(net.listed), __version__, 'windows'))
            Addresses(patch, (SIX, 'dead'), (FOUR, 'dead'))
        elif trouble == 'drive':
            patch.setattr(prepare.shutil, 'disk_usage', lambda _folder: shutil._ntuple_diskusage(10**9, 10**9, 1000))
        elif trouble == 'full':
            patch.setattr(prepare, 'unpack_zip', lambda *_args: (_ for _ in ()).throw(OSError(28, 'No space left on device', 'x')))
        else:
            patch.setattr(prepare, 'start_check', lambda *_args: (_ for _ in ()).throw(prepare.UpdateFailed(texts.CHECK_FAILED.format(problem='x'))))
        updates = start()
        until(qtbot, lambda: updates.job is not None and updates.job.state == FAILED)
        rest(qtbot, updates)
    assert said in updates.job.error and updates.job.quiet and not updates.said and not updates.asked
    assert updates.state == runner.AVAILABLE and updates.message == texts.STATUS_AVAILABLE.format(version=NEWER) and updates.message_role == 'ok'
    assert leftovers(installed.folder.parent) == [] and untouched(installed) and not updates.ctx.settings.get(runner.UNDER_WAY_KEY)
    net.files[path], net.cut = APP, []
    updates.quiet_check()                                       # not before it is time again
    rest(qtbot, updates)
    assert updates.state == runner.AVAILABLE
    updates.ctx.settings.set(runner.CHECKED_KEY, time.time() - 2 * 86400)
    updates.quiet_check()
    until(qtbot, lambda: updates.said == [NEWER])


def test_a_line_that_drops_again_and_again_goes_on_each_time(qtbot, net, start):
    net.cut = [10**6, 150_000, 150_000]
    updates = start()
    rest(qtbot, updates)
    assert updates.said == [NEWER] and net.fetched == [0, 150_000, 300_000]


def test_where_the_app_cannot_be_replaced_it_is_only_told(qtbot, net, start, installed):
    (installed.folder / 'taxes.txt').write_bytes(b'mine')
    updates = start()
    rest(qtbot, updates)
    assert net.fetched == [] and updates.blocked and 'taxes.txt' in updates.message and updates.job is None


def test_a_version_that_did_not_start_once_is_not_fetched_again_by_itself(qtbot, net, start):
    (swap.state_folder() / swap.RESULT).write_bytes(f'did-not-start\n{__version__}\n{NEWER}\n\nC:/apps\n'.encode())
    updates = start(update_every='never')
    updates.after_update()
    updates.ctx.settings.set(runner.EVERY_KEY, 'day')
    updates.quiet_check()
    rest(qtbot, updates)
    assert updates.state == runner.AVAILABLE and net.fetched == []
    net.publish(NEWEST)                                         # the next one may be right again
    updates.ctx.settings.set(runner.CHECKED_KEY, 0)
    updates.quiet_check()
    until(qtbot, lambda: updates.said == [NEWEST])


# ----- closing -----

STEPS = ['connecting', 'the first piece', 'halfway', 'checking', 'unpacking', 'testing', 'noting it', 'ready']


@pytest.mark.parametrize('step', STEPS)
def test_closed_at_any_step_the_next_start_goes_on(qtbot, net, start, installed, no_start_check, monkeypatch, step):
    reached, go_on = threading.Event(), threading.Event()

    def hold(real):
        def held(*args, **options):
            reached.set()
            assert go_on.wait(20)
            return real(*args, **options)
        return held
    with monkeypatch.context() as patch:
        if step == 'connecting':
            patch.setattr(prepare.GitHub, 'save', lambda self, url, path, progress, cancel: (reached.set(), _wait(cancel)))
        elif step in ('the first piece', 'halfway'):
            net.pause = 0.05
        elif step == 'checking':
            real_step = prepare._progress
            patch.setattr(prepare, '_progress', lambda report: _stop_at_the_end(real_step(report), reached, go_on))
        elif step == 'unpacking':
            patch.setattr(prepare, 'unpack_zip', hold(prepare.unpack_zip))
        elif step == 'testing':
            patch.setattr(prepare, 'start_check', lambda command, version, work, own, cancel: (work.mkdir(), reached.set(), _wait(cancel)))
        elif step == 'noting it':
            patch.setattr(prepare, 'remember', hold(prepare.remember))
        updates = start()
        if step in ('the first piece', 'halfway'):
            wanted = 1 if step == 'the first piece' else len(APP) // 2
            archives = lambda: list(installed.folder.parent.glob(f'{prepare.WORK_PREFIX}*/{prepare.ARCHIVE}'))  # noqa: E731
            until(qtbot, lambda: any(path.stat().st_size >= wanted for path in archives()))
        elif step == 'ready':
            rest(qtbot, updates)
        else:
            until(qtbot, reached.is_set)
        threading.Timer(0.2, go_on.set).start()
        close(updates)
    net.pause = 0.0
    assert untouched(installed) and (not updates.said or step == 'ready')
    fetched = len(net.fetched)
    second = start(update_every='never')                        # what was begun is finished, whatever Settings says by now
    until(qtbot, lambda: second.said == [NEWER])
    rest(qtbot, second)
    assert second.prepared.new.is_dir() and leftovers(installed.folder.parent) == [second.prepared.work.name] and untouched(installed)
    assert not second.ctx.settings.get(runner.UNDER_WAY_KEY)
    later = net.fetched[fetched:]
    assert later == {'connecting': [0]}.get(step, []) if step not in ('the first piece', 'halfway') else later and later[0] > 0


def _wait(cancel):
    while True:
        cancel.check()
        time.sleep(0.01)


def _stop_at_the_end(progress, reached, go_on):
    def told(done, total):
        progress(done, total)
        if done == total:
            reached.set()
            assert go_on.wait(20)
    return told


def test_a_power_cut_in_the_middle_is_like_closing(qtbot, net, start, installed):
    """Nothing was tidied up: the folder is there with half a download."""
    release = releases.newest(json.dumps(net.listed), __version__, 'windows')
    work = prepare._begin(release, installed, lambda _text: None)
    (work / prepare.ARCHIVE).write_bytes(APP[:123_456])
    (work / 'new' / 'half').mkdir(parents=True)
    updates = start(update_found=dataclasses.asdict(release), update_checked=time.time(), update_under_way=NEWER)
    until(qtbot, lambda: updates.said == [NEWER])
    assert net.fetched == [123_456] and updates.prepared.work == work and not (updates.prepared.work / 'new' / 'half').exists()


@pytest.mark.parametrize('left', [b'?' * 50_000, b'?' * len(APP), b'?' * (len(APP) + 5), b''])
def test_a_part_that_does_not_fit_is_fetched_from_the_start(net, installed, no_start_check, left):
    release = releases.newest(json.dumps(net.listed), __version__, 'windows')
    work = prepare._begin(release, installed, lambda _text: None)
    (work / prepare.ARCHIVE).write_bytes(left)
    ready = prepare.prepare(release, installed, web=prepare.source(), cancel=CancelToken())
    assert ready.work == work and (ready.new / '_internal' / 'parts').stat().st_size == 400_000


def test_a_download_of_another_version_or_app_is_never_gone_on_with(net, installed):
    release = releases.newest(json.dumps(net.listed), __version__, 'windows')
    work = prepare._begin(release, installed, lambda _text: None)
    (work / prepare.ARCHIVE).write_bytes(b'x')
    assert prepare.find_begun(release, installed) == work
    for other in (dataclasses.replace(release, version=NEWEST), dataclasses.replace(release, sha256=sha(b'other'))):
        assert prepare.find_begun(other, installed) is None
    assert prepare.find_begun(release, prepare.Copy(installed.folder.with_name('Other'), installed.program)) is None
    (work / 'old').mkdir()                                      # a finishing step was at work in it
    assert prepare.find_begun(release, installed) is None


def test_cancel_in_activity_leaves_nothing_and_does_not_come_back_at_the_next_start(qtbot, net, start, installed):
    net.pause = 0.05
    updates = start()
    until(qtbot, lambda: updates.state == runner.RUNNING and updates.job.progress)
    updates.job.cancel()
    until(qtbot, lambda: updates.job.state == CANCELLED)
    rest(qtbot, updates)
    assert leftovers(installed.folder.parent) == [] and not updates.ctx.settings.get(runner.UNDER_WAY_KEY)
    fetched = len(net.fetched)
    rest(qtbot, start())
    assert len(net.fetched) == fetched


def test_what_is_to_go_on_is_not_swept_and_the_rest_is(installed, net):
    release = releases.newest(json.dumps(net.listed), __version__, 'windows')
    work = prepare._begin(release, installed, lambda _text: None)
    (work / prepare.ARCHIVE).write_bytes(b'x')
    os.utime(work, (time.time() - 3600,) * 2)
    assert prepare.sweep(installed, begun=release) == [] and prepare.sweep(installed) == [work]


def test_cancel_is_heard_while_nobody_answers(installed, net, monkeypatch):
    Addresses(monkeypatch, (SIX, 'dead'), (FOUR, 'dead'))
    release, token, said = releases.newest(json.dumps(net.listed), __version__, 'windows'), CancelToken(), []
    threading.Timer(0.4, token.cancel).start()
    began = time.monotonic()
    with pytest.raises(Cancelled):
        prepare.prepare(release, installed, web=prepare.source(), cancel=token, report=lambda percent, message=None: said.append((percent, message)))
    assert time.monotonic() - began < 2 and said == [(None, texts.STEP_CONNECTING)] and leftovers(installed.folder.parent) == []


# ----- the quiet line -----

@pytest.fixture
def shown(qtbot, window, installed, no_start_check):
    """The window with a version that was made ready before this start."""
    ready = made_ready(installed)
    updates = window.settings_page.updates
    updates.copy, updates.supported, updates.release = installed, True, ready.release
    updates.state = runner.AVAILABLE
    window.pages_first = window.focusWidget()
    updates._on_looked(ready, [])
    qtbot.wait(20)
    return window, updates


def test_the_line_says_it_takes_no_focus_and_later_puts_it_away(qtbot, shown):
    from app.update.panel import RestartLine
    window, updates = shown
    line = window.strip.line
    assert isinstance(line, RestartLine) and line.isVisible() and NEWER in line.words.text() and window.focusWidget() is window.pages_first
    assert (line.restart.text(), line.later.text()) == ('Restart to update', 'Later')
    line.later.click()
    assert window.strip.line is None and not window.strip.isVisible() and updates.state == runner.READY
    assert window.bottom_bar._note == texts.NOTE_READY.format(version=NEWER)            # Restart now is still in Settings


def test_a_place_that_is_taken_stays_taken(qtbot, shown):
    from PySide6.QtWidgets import QLabel
    window, updates = shown
    other = QLabel('Something else')
    window.strip.show_line(other)
    updates.ready_quietly.emit()
    assert window.strip.line is other


def test_the_line_goes_when_a_newer_one_is_found(qtbot, shown):
    window, updates = shown
    updates.ctx.settings.set(runner.THEN_KEY, 'tell')
    updates._on_checked(release_of(NEWEST), None, True, [])
    assert window.strip.line is None and updates.state == runner.AVAILABLE


def test_restarting_asks_about_work_and_edits_first(qtbot, shown, monkeypatch):
    from app import window as window_module
    from tests.test_waiting_jobs import Work
    window, updates = shown
    helper, asked, quits = FakeHelper(), [], []
    monkeypatch.setattr(swap, 'start_helper', lambda plan, env, **more: helper)
    monkeypatch.setattr(window, '_quit_application', lambda: quits.append(True))
    monkeypatch.setattr(window_module, 'confirm', lambda *args, **more: asked.append(args[2]) or False)
    work = Work()
    job = window.jobs.submit('Convert', 'Convert', work, heavy=True)
    until(qtbot, work.begun.is_set)
    window.strip.line.restart.click()
    assert len(asked) == 1 and not quits and helper.killed and window.isVisible() and job.active          # stayed: nothing was changed
    assert updates.state == runner.READY and not updates.finishing and window.strip.line is not None
    work.end.set()
    until(qtbot, lambda: not job.active)
    page = next(iter(window.tool_widgets.values()))
    monkeypatch.setattr(page, 'can_close', lambda: asked.append('edits') or False, raising=False)
    window.strip.line.restart.click()
    assert asked[-1] == 'edits' and not quits
    monkeypatch.setattr(page, 'can_close', lambda: True, raising=False)
    helper.killed = False
    window.strip.line.restart.click()
    assert quits == [True] and not helper.killed and updates.finishing


def test_nothing_is_changed_while_the_finishing_step_waits(qtbot, net, shown):
    window, updates = shown
    ready, updates.finishing = updates.prepared, True
    updates.ctx.settings.set(runner.CHECKED_KEY, 0)
    updates.quiet_check()
    updates.check_now()
    updates._on_checked(release_of(NEWEST), None, True, [])
    assert net.looked == 0 and updates.prepared is ready and updates.start_update() is None and Path(ready.new).is_dir()
