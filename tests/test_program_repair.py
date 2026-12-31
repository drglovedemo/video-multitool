"""The app's own programs can be repaired and updated from Settings → Advanced and the setup window.

Built on ``tests/test_setup.py``: downloads come from its fake ``Web`` and the stand-in programs live in the test's own
settings folder. Nothing here uses the internet or starts a real program.
"""
import os
import shutil

import pytest

from app.setup import install, texts
from core import programs, proc, settings, system
from core.errors import Cancelled, ProcessFailed, TooSlow
from core.jobs import DONE
# (fixtures and helpers of the setup tests; the fixtures are used by name)
from tests.test_setup import (FFMPEG_ZIP, LATEST, PINNED, FakeWeb, empty_path, ffmpeg_web,  # noqa: F401
                              fake_install, finished, leftovers, make_program, own, recipes, sha,
                              window_with, windows_recipes)

BOTH = ('ffmpeg', 'ffprobe')
NEW = [b'the ffmpeg program', b'the ffprobe program']       # what the fake download holds


def old_copies():
    for name in BOTH:
        make_program(own(name), 'old')


def contents() -> list[bytes]:
    return [own(name).read_bytes() for name in BOTH]


def only_programs_left() -> bool:
    return leftovers() == sorted(own(name).name for name in BOTH)


# ---------- replacing the app's own copy ----------

def test_a_copy_is_only_replaced_when_asked(recipes, empty_path):    # noqa: F811
    old_copies()
    with pytest.raises(install.SetupFailed, match='already in the app'):
        install.install('ffmpeg', web=ffmpeg_web())
    assert contents() == [b'old', b'old']
    assert install.install('ffmpeg', web=ffmpeg_web(), replace=True) == [own('ffmpeg'), own('ffprobe')]
    assert contents() == NEW and only_programs_left()


def test_the_old_copy_is_untouched_until_the_new_one_is_checked(recipes, empty_path, monkeypatch):  # noqa: F811
    old_copies()
    seen = []

    def runs(path, program, cancel=None):
        seen.append(contents())
        raise install.SetupFailed('does not start')
    monkeypatch.setattr(install, 'check_runs', runs)
    with pytest.raises(install.SetupFailed, match='does not start'):
        install.install('ffmpeg', web=ffmpeg_web(), replace=True)
    assert seen == [[b'old', b'old']]
    assert contents() == [b'old', b'old'] and only_programs_left()


@pytest.mark.parametrize('trouble', ['checksum', 'cancel'])
def test_a_failed_or_cancelled_download_leaves_the_old_copy(recipes, empty_path, trouble):    # noqa: F811
    old_copies()
    token = proc.CancelToken()
    web = ffmpeg_web(**({PINNED + '.sha256': ('0' * 64).encode()} if trouble == 'checksum' else {}))
    if trouble == 'cancel':
        web.on_piece = token.cancel
    with pytest.raises(Cancelled if trouble == 'cancel' else install.SetupFailed):
        install.install('ffmpeg', web=web, replace=True, cancel=token)
    assert contents() == [b'old', b'old'] and only_programs_left()


def test_a_failure_while_moving_in_puts_every_old_copy_back(recipes, empty_path, monkeypatch):    # noqa: F811
    old_copies()
    real_place, calls = install._place, []

    def place(source, target, program):
        calls.append(program)
        if len(calls) == 2:
            raise OSError(28, 'No space left on device', str(target))
        real_place(source, target, program)
    monkeypatch.setattr(install, '_place', place)
    with pytest.raises(OSError):
        install.install('ffmpeg', web=ffmpeg_web(), replace=True)
    assert calls == ['ffmpeg', 'ffprobe']                       # the first new one was in place already
    assert contents() == [b'old', b'old'] and only_programs_left()


@pytest.mark.skipif(not system.IS_WINDOWS, reason='only Windows refuses to move a program that is running')
def test_a_program_in_use_is_left_as_it_is(recipes, empty_path, monkeypatch):    # noqa: F811
    monkeypatch.setattr(install.time, 'sleep', lambda _s: None)
    old_copies()
    with open(own('ffmpeg'), 'rb'):                             # a job is using it
        with pytest.raises(install.SetupFailed, match='is in use right now'):
            install.install('ffmpeg', web=ffmpeg_web(), replace=True)
    assert contents() == [b'old', b'old'] and only_programs_left()


def test_an_old_copy_that_cannot_go_back_is_kept_and_named_in_the_log(recipes, empty_path, monkeypatch):  # noqa: F811
    old_copies()
    lines, real_move = [], install._move

    def move(source, target):
        if target == own('ffmpeg'):
            raise PermissionError(13, 'Access is denied', str(target))
        real_move(source, target)

    def no_place(*_args):
        raise PermissionError(13, 'Access is denied')
    monkeypatch.setattr(install, '_move', move)
    monkeypatch.setattr(install, '_place', no_place)
    with pytest.raises(PermissionError):
        install.install('ffmpeg', web=ffmpeg_web(), replace=True, log=lines.append)
    kept, = programs.folder().glob(install.OLD_PREFIX + '*')
    assert (kept / own('ffmpeg').name).read_bytes() == b'old' and any(str(kept) in line for line in lines)


# ---------- the newest version ----------

@pytest.mark.parametrize('answer, address, same', [
    ('ffmpeg version 9.1-full_build-www.gyan.dev Copyright (c) 2000-2026',
     'https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-full_build.zip', True),
    ('ffmpeg version 9.0-full_build-www.gyan.dev', 'https://x.test/9.1/ffmpeg-9.1-full_build.zip', False),
    ('ffmpeg version 9.1-full_build-www.gyan.dev', 'https://x.test/9.1.2/ffmpeg-9.1.2-full_build.zip', False),
    # the smaller build of the same version gives way to the full one
    ('ffmpeg version 9.1-essentials_build-www.gyan.dev', 'https://x.test/9.1/ffmpeg-9.1-full_build.zip', False),
    ('ffprobe version 9.1-https://www.martin-riedl.de', 'https://x.test/macos/arm64/1795207104_9.1/ffprobe.zip', True),
    ('ffprobe version 9.1', 'https://x.test/1795207104_9.1.1/ffprobe.zip', False),
    ('ffprobe version 9.1', 'https://x.test/19.1/ffprobe.zip', False),
    (None, 'https://x.test/9.1/ffprobe.zip', False),
])
def test_a_programs_answer_is_compared_with_the_offered_version(answer, address, same):
    assert install._is_version(answer, address) is same


def test_the_newest_version_is_not_downloaded_again(recipes, empty_path, monkeypatch):    # noqa: F811
    old_copies()
    pinned = 'https://example.test/9.1/tools-9.1.zip'
    web = FakeWeb({pinned: FFMPEG_ZIP, pinned + '.sha256': sha(FFMPEG_ZIP).encode()}, {LATEST: pinned})
    monkeypatch.setattr(install, 'check_runs', lambda path, program, cancel=None: f'{program} version 9.1')
    reports = []
    assert install.install('ffmpeg', web=web, replace=True, newest=True,
                           report=lambda p, m=None: reports.append(m)) == []
    assert web.asked == [('pin', LATEST)] and own('ffmpeg').read_bytes() == b'old'
    assert reports[-1] == texts.ALREADY_NEWEST.format(unit='ffmpeg and ffprobe')
    # an older copy is replaced, and so is one that does not start
    monkeypatch.setattr(install, 'check_runs', lambda path, program, cancel=None: f'{program} version 9.0')
    assert install.install('ffmpeg', web=web, replace=True, newest=True) == [own('ffmpeg'), own('ffprobe')]
    assert own('ffmpeg').read_bytes() == b'the ffmpeg program'


# ---------- what is offered, in Settings and the setup window ----------

@pytest.fixture
def page(qtbot, isolated_settings, windows_recipes, empty_path):    # noqa: F811
    from app.settings.page import SettingsPage
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    made = SettingsPage(Context(isolated_settings, JobManager(), Bus(), lambda _line: None, current_guard))
    qtbot.addWidget(made)                       # not shown: showing it would start the stand-in programs
    made.advanced.check_programs = lambda: None
    return made


def report(**changes) -> dict:
    return {'ffmpeg': (True, '9.1'), 'ffprobe': (True, '9.1'), **changes}


def offered(page) -> dict:
    return {name: b.text() for name, b in page.advanced.install_buttons.items() if not b.isHidden()}


@pytest.mark.gui
def test_a_copy_that_does_not_start_gets_reinstall_and_the_setup_window_says_so(qtbot, page, fake_install):  # noqa: F811
    _behaviour, calls = fake_install
    for name in programs.NEEDED:
        make_program(own(name))
    page.advanced.show_programs(page.advanced._check_number, report(ffprobe=(False, 'Cannot start ffprobe.exe: it is damaged')))
    assert offered(page) == {'ffprobe': 'Reinstall'}        # (no Update beside it until both work)
    button = page.advanced.install_buttons['ffprobe']
    assert button.accessibleName() == 'Reinstall ffprobe'
    setup = page.open_setup(language_step=False)
    row = setup.rows['ffmpeg']
    assert row.status.text() == texts.STATUS_BROKEN and row.status.property('role') == 'error'
    assert row.action.text() == 'Reinstall' and setup.summary.text() == texts.WITHOUT
    row.action.click()
    finished(qtbot, page.installs, 'ffmpeg')
    assert calls == [('ffmpeg', ['ffprobe'])] and page.installs.broken == set()
    assert row.status.text() == texts.STATUS_INSTALLED and setup.summary.text() == texts.ALL_READY


@pytest.mark.gui
def test_update_gets_the_newest_of_the_apps_own_copies_only(qtbot, page, monkeypatch, empty_path):    # noqa: F811
    asked = []

    def fake(unit, *, only, replace, newest, report, **_kw):
        asked.append((unit, only, replace, newest))
        report(100, texts.ALREADY_NEWEST.format(unit=texts.UNIT_NAMES[unit]))
        return []
    monkeypatch.setattr(install, 'install', fake)
    for name in BOTH:
        make_program(empty_path / programs.file_name(name))     # installed by the user, found through PATH
    page.advanced.show_programs(page.advanced._check_number, report())
    assert offered(page) == {}                                  # theirs are left alone
    for name in BOTH:
        make_program(own(name))
    page.advanced.show_programs(page.advanced._check_number, report())
    assert offered(page) == {'ffmpeg': 'Update'}                # one for the two
    page.advanced.install_buttons['ffmpeg'].click()
    finished(qtbot, page.installs, 'ffmpeg')
    assert page.installs.job('ffmpeg').state == DONE
    assert asked == [('ffmpeg', ['ffmpeg', 'ffprobe'], True, True)]
    # a path the user set in Settings wins over any copy, so there is nothing to offer for it
    settings.current().set('tool_paths', {name: str(empty_path / programs.file_name(name)) for name in BOTH})
    page.advanced.show_programs(page.advanced._check_number, report())
    assert offered(page) == {}


# ---------- the version last seen ----------

def test_the_last_seen_version_is_forgotten_when_the_program_changes(empty_path, monkeypatch):    # noqa: F811
    assert programs.seen_version('ffmpeg') is None
    path = make_program(own('ffmpeg'), 'one')
    programs.note_version('ffmpeg', '9.1')
    assert programs.seen_version('ffmpeg') == '9.1'
    settings.reset()                                            # the next start of the app still knows it
    assert programs.seen_version('ffmpeg') == '9.1'
    monkeypatch.setattr(settings.Settings, 'save', lambda self: pytest.fail('written although nothing changed'))
    programs.note_version('ffmpeg', '9.1')
    make_program(path, 'updated')                               # an update from Settings
    os.utime(path, (1, 1))
    assert programs.seen_version('ffmpeg') is None


# ---------- an update cut off at any step ----------

@pytest.mark.parametrize('step', ['testing', 'placing', 'dropping', 'deleting'])
def test_after_a_crash_at_any_step_a_whole_copy_is_there_at_the_next_start(recipes, empty_path, monkeypatch,  # noqa: F811
                                                                          tmp_path, step):
    """The programs folder is copied as it is at that step: what a crash right there leaves behind."""
    old_copies()
    left = tmp_path / 'after the crash' / programs.FOLDER_NAME

    def look_first(owner, name):
        real = getattr(owner, name)

        def looking(*args, **kwargs):
            if not left.exists():
                shutil.copytree(programs.folder(), left)
            return real(*args, **kwargs)
        monkeypatch.setattr(owner, name, looking)
    if step == 'deleting':                  # half of the old copy is gone already
        def half(folder):
            if (folder / own('ffmpeg').name).exists() and not left.exists():
                (folder / own('ffmpeg').name).unlink()
                shutil.copytree(programs.folder(), left)
        monkeypatch.setattr(install, '_remove_tree', half)
    else:
        look_first(*{'testing': (install, 'check_runs'), 'placing': (install, '_place'),
                     'dropping': (install._Aside, 'drop')}[step])
    install.install('ffmpeg', web=ffmpeg_web(), replace=True)
    monkeypatch.setattr(programs, 'folder', lambda: left)
    assert own('ffmpeg').exists() is (step != 'placing')        # between the two renames there is none
    lines = []
    programs.put_back_unfinished(lines.append)
    assert contents() == (NEW if step in ('dropping', 'deleting') else [b'old', b'old'])
    assert len(lines) == (step == 'placing')


def test_a_half_deleted_old_copy_never_goes_back(recipes, empty_path, monkeypatch):    # noqa: F811
    old_copies()
    monkeypatch.setattr(install, '_remove_tree', lambda folder: None)       # only its new name counts
    install.install('ffmpeg', web=ffmpeg_web(), replace=True)
    own('ffmpeg').rename(own('ffmpeg').with_name('gone'))
    programs.put_back_unfinished()
    assert not own('ffmpeg').exists()


def test_a_leftover_old_copy_goes_back_before_leftovers_are_swept(empty_path):    # noqa: F811
    kept = make_program(programs.folder() / f'{install.OLD_PREFIX}x' / own('ffmpeg').name, 'old')
    long_ago = 1_600_000_000
    os.utime(kept.parent, (long_ago, long_ago))
    install._sweep(programs.folder())
    assert leftovers() == [own('ffmpeg').name] and own('ffmpeg').read_bytes() == b'old'


# ---------- there, but it does not start: noticed after start-up ----------

@pytest.fixture
def window(qtbot, empty_path, windows_recipes, monkeypatch):    # noqa: F811
    """A window with stand-in programs; ``started`` lists the ones asked for their version, ``bad`` says how one
    fails."""
    window = window_with(qtbot, *programs.NEEDED)
    window.started, window.bad = [], {}

    def version(name):
        window.started.append(name)
        if name in window.bad:
            raise window.bad[name]
        return '1.0'
    monkeypatch.setattr(proc, 'version', version)
    window.show()
    return window


def tried(qtbot, window) -> list[str]:
    window.started.clear()
    with qtbot.waitSignal(window.programs_tried, timeout=5000):
        window.try_programs()
    return list(window.started)


@pytest.mark.gui
def test_only_a_program_whose_file_changed_is_started(qtbot, window):
    assert tried(qtbot, window) == list(programs.NEEDED)
    assert tried(qtbot, window) == []                           # all of them worked, and nothing changed since
    make_program(own('ffprobe'), 'another one')
    assert tried(qtbot, window) == ['ffprobe']
    assert window.settings_page.setup_window is None and not window.settings_page.installs.broken


@pytest.mark.gui
def test_a_program_that_does_not_start_is_offered_again(qtbot, window, fake_install, monkeypatch):    # noqa: F811
    bad = {'ffprobe': ProcessFailed('exit code 1')}

    def version(name):
        if name in bad:
            raise bad[name]
        return '1.0'
    monkeypatch.setattr(proc, 'version', version)       # (fake_install has an answer of its own)
    with qtbot.waitSignal(window.programs_tried, timeout=5000):
        window.try_programs()
    assert 'The video engine does not start' in window.bottom_bar.text.text()
    row = window.settings_page.setup_window.rows['ffmpeg']
    assert row.status.text() == texts.STATUS_BROKEN and row.action.text() == texts.BUTTON_REINSTALL
    bad.clear()
    row.action.click()
    finished(qtbot, window.settings_page.installs, 'ffmpeg')
    window.check_programs()
    assert 'does not start' not in window.bottom_bar.text.text()


@pytest.mark.gui
def test_a_slow_program_is_not_called_broken(qtbot, window):
    window.bad['ffmpeg'] = TooSlow('no answer')
    assert 'ffmpeg' in tried(qtbot, window)
    assert not window.settings_page.installs.broken and window.settings_page.setup_window is None
    assert tried(qtbot, window) == ['ffmpeg']                   # asked again at the next start
