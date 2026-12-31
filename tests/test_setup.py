"""Program setup: the lookup order, the installer and the setup window.

Nothing here uses the internet unless ``--online`` is given: downloads come from a fake ``Web`` that serves bytes made
by the test, and the programs it "installs" go into the test's own settings folder (``conftest.isolated_settings``),
never into the real programs folder.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import time
import urllib.error
import zipfile
from contextlib import contextmanager
from email.message import Message
from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel

from app import window_texts
from app.settings.advanced import texts as advanced_texts
from app.setup import install, runner, sources, texts
from core import language, programs, proc, system
from core.errors import Cancelled, ToolMissing
from tests.pages import need

LATEST = 'https://example.test/latest/tools.zip'
PINNED = 'https://example.test/v9/tools-9.zip'


def make_program(path: Path, text: str = 'program') -> Path:
    """A stand-in program file. The pages' own checks try to start it; core.proc refuses it on Windows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode())
    if not system.IS_WINDOWS:
        os.chmod(path, 0o755)
    return path


def own(name: str) -> Path:
    return programs.folder() / programs.file_name(name)


def a_zip(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as bundle:
        for name, data in members.items():
            bundle.writestr(name, data)
    return buffer.getvalue()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@contextmanager
def refused(message, detail):
    """An install that says why in plain words (``message``) and keeps the technical reason for the log (``detail``)."""
    with pytest.raises(install.SetupFailed, match=message) as problem:
        yield
    assert detail in problem.value.detail and detail not in str(problem.value)


class FakeWeb:
    """The internet for these tests: ``files`` {address: bytes}; ``redirects`` {latest address: exact address}."""

    def __init__(self, files: dict, redirects: dict | None = None, on_piece=None, down=()):
        self.files, self.redirects, self.on_piece, self.down = files, redirects or {}, on_piece, set(down)
        self.asked: list[tuple[str, str]] = []

    def _refuse(self, url):
        if url in self.down:                    # the site turns this computer away, as gyan.dev does GitHub's
            raise install.SetupFailed(texts.HTTP_ERROR.format(host='example.test', code=503), unreachable=True,
                                      reason=texts.REASON_HTTP.format(code=503))

    def pin(self, url, cancel=None):
        self.asked.append(('pin', url))
        self._refuse(url)
        return self.redirects.get(url, url)

    def text(self, url, cancel=None):
        self.asked.append(('text', url))
        self._refuse(url)
        if url not in self.files:
            raise install.SetupFailed(f'not found: {url}')
        return self.files[url].decode()

    def save(self, url, path, progress, cancel):
        self.asked.append(('save', url))
        data, digest = self.files[url], hashlib.sha256()
        with open(path, 'xb') as out:
            for start in range(0, len(data), 1000):
                cancel.check()
                piece = data[start:start + 1000]
                out.write(piece)
                digest.update(piece)
                progress(start + len(piece), len(data))
                if self.on_piece:
                    self.on_piece()
        return digest.hexdigest()


FFMPEG_ZIP = a_zip({'build-9/bin/ffmpeg-file': b'the ffmpeg program',
                    'build-9/bin/ffprobe-file': b'the ffprobe program',
                    'build-9/doc/ffmpeg.html': b'<html>'})
TEST_RECIPES = {
    'ffmpeg': sources.Recipe('ffmpeg', 'example.test', (
        sources.Download(LATEST, '.sha256', (('ffmpeg', 'ffmpeg-file'), ('ffprobe', 'ffprobe-file'))),), 5_000_000),
}


def cut_off(setup) -> list[str]:
    return [shown.text() for shown in setup.findChildren(QLabel) if shown.isVisible() and shown.text() and shown.height() < (
        shown.heightForWidth(shown.width()) if shown.wordWrap() else shown.sizeHint().height())]


@pytest.fixture
def recipes(monkeypatch):
    """Test recipes instead of the real publishers, and no real program is started."""
    started = []

    def runs(path, program, cancel=None):
        started.append((Path(path).parent, program))
        return f'{program} version test'
    monkeypatch.setattr(sources, '_recipes', lambda: TEST_RECIPES)
    monkeypatch.setattr(install, 'check_runs', runs)
    return started


@pytest.fixture
def empty_path(monkeypatch, tmp_path):
    """PATH holds only an empty folder of the test's own, so the computer's real programs are not found."""
    folder = tmp_path / 'on-path'
    folder.mkdir()
    monkeypatch.setenv('PATH', str(folder))
    return folder


def ffmpeg_web(**changes) -> FakeWeb:
    files = {PINNED: FFMPEG_ZIP, PINNED + '.sha256': sha(FFMPEG_ZIP).encode()}
    files.update(changes)
    return FakeWeb(files, {LATEST: PINNED})


def leftovers() -> list[str]:
    folder = programs.folder()
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


# ---------- where programs are found ----------

def test_the_programs_folder_is_next_to_the_test_settings_never_the_real_one(isolated_settings):
    assert programs.folder() == isolated_settings.path.parent / 'programs'
    assert programs.folder() != system.app_data_dir('Video Multitool') / 'programs'


def test_lookup_order_is_settings_path_then_programs_folder_then_path(isolated_settings, empty_path, tmp_path):
    with pytest.raises(ToolMissing, match='Settings › Advanced'):
        proc.exe('ffmpeg')
    on_path = make_program(empty_path / programs.file_name('ffmpeg'))
    assert Path(proc.exe('ffmpeg')) == on_path
    in_folder = make_program(own('ffmpeg'))
    assert Path(proc.exe('ffmpeg')) == in_folder
    chosen = make_program(tmp_path / 'chosen' / programs.file_name('ffmpeg'))
    isolated_settings.set('tool_paths', {'ffmpeg': str(chosen), 'ffprobe': ''})
    assert Path(proc.exe('ffmpeg')) == chosen
    # A path chosen in Settings that is gone is an error, not quietly replaced by another copy.
    isolated_settings.set('tool_paths', {'ffmpeg': str(tmp_path / 'gone.exe'), 'ffprobe': ''})
    with pytest.raises(ToolMissing, match='is not where Settings says'):
        proc.exe('ffmpeg')
    assert runner.broken_path('ffmpeg') == str(tmp_path / 'gone.exe')


def test_missing_lists_what_is_not_found(empty_path):
    assert programs.missing() == ['ffmpeg', 'ffprobe']
    make_program(own('ffprobe'))
    assert programs.missing() == ['ffmpeg']
    assert programs.find('ffprobe') == str(own('ffprobe'))


@pytest.mark.skipif(system.IS_WINDOWS, reason='Mac: a file that is not marked as a program is not used')
def test_a_file_not_marked_as_a_program_is_not_used(empty_path):
    path = make_program(own('ffmpeg'))
    os.chmod(path, 0o644)
    assert programs.installed('ffmpeg') is None


def test_programs_the_app_starts_find_the_programs_folder_first(empty_path):
    assert proc._env()['PATH'] == str(empty_path)              # no programs folder yet: PATH unchanged
    programs.folder().mkdir(parents=True)
    assert proc._env()['PATH'].split(os.pathsep) == [str(programs.folder()), str(empty_path)]


# ---------- checksums ----------

@pytest.mark.parametrize('text, file, expected', [
    (f'{"a" * 64}  tool\n{"b" * 64}  tool.exe\n{"c" * 64}  tool_macos\n', 'tool.exe', 'b' * 64),
    (f'{"a" * 64} *bin/tool.zip\n', 'tool.zip', 'a' * 64),
    ('D' * 64 + '\n', 'ffmpeg-9.1-essentials_build.zip', 'd' * 64),                  # gyan.dev: just the checksum
    (f'{"a" * 64}  one.zip\n{"b" * 64}  two.zip\n', 'three.zip', None),              # not listed: nothing to trust
    ('a' * 65 + '\n', 'x.zip', None),                                                 # not a SHA-256
])
def test_published_checksums_are_read_from_each_publishers_format(text, file, expected):
    assert install.published_sha256(text, file) == expected


# ---------- installing (fake downloads) ----------

def test_install_puts_checked_programs_in_place_and_leaves_nothing_else(recipes, empty_path):
    web, lines, reports = ffmpeg_web(), [], []
    placed = install.install('ffmpeg', web=web, log=lines.append, report=lambda p, m=None: reports.append((p, m)))
    assert placed == [own('ffmpeg'), own('ffprobe')]
    assert own('ffmpeg').read_bytes() == b'the ffmpeg program'
    assert own('ffprobe').read_bytes() == b'the ffprobe program'
    assert leftovers() == sorted([programs.file_name('ffmpeg'), programs.file_name('ffprobe')])
    # the exact version's checksum, then that same version's file
    assert web.asked == [('pin', LATEST), ('text', PINNED + '.sha256'), ('save', PINNED)]
    assert any(sha(FFMPEG_ZIP) in line for line in lines)
    assert [program for _, program in recipes] == ['ffmpeg', 'ffprobe']        # both started before moving in
    assert all(folder.parent.name.startswith(install.WORK_PREFIX) for folder, _ in recipes)   # tried there first
    assert reports[-1] == (98, texts.STATUS_PLACING) and any((p or 0) >= 89 for p, _ in reports)
    assert programs.missing(['ffmpeg', 'ffprobe']) == []


def test_only_the_missing_program_of_a_group_is_installed(recipes, empty_path):
    install.install('ffmpeg', only=['ffprobe'], web=ffmpeg_web())
    assert own('ffprobe').is_file() and not own('ffmpeg').exists()


def test_a_wrong_checksum_is_refused_and_leaves_nothing(recipes, empty_path):
    with refused('damaged or changed', 'checksum'):
        install.install('ffmpeg', web=ffmpeg_web(**{PINNED + '.sha256': ('0' * 64).encode()}))
    assert leftovers() == [] and recipes == []                  # nothing kept, nothing started


def test_no_published_checksum_means_no_install(recipes, empty_path):
    with refused('the real download', 'published no checksum'):
        install.install('ffmpeg', web=ffmpeg_web(**{PINNED + '.sha256': b'no checksum here'}))
    assert leftovers() == []


def test_cancel_during_the_download_leaves_nothing(recipes, empty_path):
    token = proc.CancelToken()
    web = ffmpeg_web()
    web.on_piece = token.cancel
    with pytest.raises(Cancelled):
        install.install('ffmpeg', web=web, cancel=token)
    assert leftovers() == []


def test_a_program_that_does_not_start_is_not_installed_nor_its_partner(recipes, empty_path, monkeypatch):
    def runs(path, program, cancel=None):
        if program == 'ffprobe':
            raise install.SetupFailed(texts.DOES_NOT_RUN, detail='Bad CPU type')
        return 'ok'
    monkeypatch.setattr(install, 'check_runs', runs)
    with pytest.raises(install.SetupFailed, match='does not start'):
        install.install('ffmpeg', web=ffmpeg_web())
    assert leftovers() == []


def test_a_failure_while_moving_in_takes_back_what_was_moved(recipes, empty_path, monkeypatch):
    real_place, calls = install._place, []

    def place(source, target, program):
        calls.append(program)
        if len(calls) == 2:
            raise PermissionError(13, 'Access is denied', str(target))
        real_place(source, target, program)
    monkeypatch.setattr(install, '_place', place)
    with pytest.raises(PermissionError):
        install.install('ffmpeg', web=ffmpeg_web())
    assert calls == ['ffmpeg', 'ffprobe'] and leftovers() == []


def test_an_existing_program_is_never_overwritten(recipes, empty_path):
    mine = make_program(own('ffmpeg'), 'already here')
    web = ffmpeg_web()
    with refused('already in the app', 'ffmpeg in '):
        install.install('ffmpeg', web=web)
    assert mine.read_bytes() == b'already here' and web.asked == []
    # also when it appears while the download runs: moving in refuses to replace it
    source = make_program(programs.folder() / 'new-copy')
    with refused('already in the app', 'ffmpeg in '):
        install._place(source, mine, 'ffmpeg')
    assert mine.read_bytes() == b'already here'


@pytest.mark.parametrize('pinned, message', [('https://elsewhere.test/v9/tools.zip', 'example.test now leads to elsewhere.test'),
                                             ('http://example.test/v9/tools.zip', 'without https')])
def test_a_latest_address_that_leads_elsewhere_is_refused(recipes, empty_path, pinned, message):
    web = FakeWeb({pinned: FFMPEG_ZIP, pinned + '.sha256': sha(FFMPEG_ZIP).encode()}, {LATEST: pinned})
    with refused('to be safe|safe, so|not what the app expected|damaged or changed|real download', message):
        install.install('ffmpeg', web=web)
    assert ('save', pinned) not in web.asked and leftovers() == []


@pytest.mark.parametrize('archive, message', [
    (a_zip({'bin/ffmpeg-file': b'x'}), 'ffprobe-file is not in it'),
    (a_zip({'a/ffmpeg-file': b'x', 'b/ffmpeg-file': b'y', 'ffprobe-file': b'z'}), 'more than once'),
    (b'PK not really a zip', 'damaged'),
])
def test_an_unexpected_archive_is_refused(recipes, empty_path, archive, message):
    with refused('to be safe|safe, so|not what the app expected|damaged or changed|real download', message):
        install.install('ffmpeg', web=ffmpeg_web(**{PINNED: archive, PINNED + '.sha256': sha(archive).encode()}))
    assert leftovers() == []


def test_names_inside_the_zip_never_reach_the_disk(recipes, empty_path, tmp_path):
    archive = a_zip({'../../escaped/ffmpeg-file': b'ffmpeg', '../ffprobe-file': b'ffprobe'})
    install.install('ffmpeg', web=ffmpeg_web(**{PINNED: archive, PINNED + '.sha256': sha(archive).encode()}))
    assert own('ffmpeg').read_bytes() == b'ffmpeg' and not (tmp_path / 'escaped').exists()
    assert not list(tmp_path.rglob('escaped'))


# ---------- a GitHub release, and the other place it falls back to ----------

RELEASE_API = 'https://api.example.test/repos/someone/builds/releases/latest'
ASSET_URL = 'https://github.com/someone/builds/releases/download/9.1/tools-9.1-build.zip'


FILES = (('ffmpeg', 'ffmpeg-file'), ('ffprobe', 'ffprobe-file'))


def from_a_release(monkeypatch, asset_url=ASSET_URL, digest=None):
    """The ffmpeg test recipe from a GitHub release, with the plain site as its fallback; the release's listing."""
    recipe = sources.Recipe('ffmpeg', 'the releases', (
        sources.Download(RELEASE_API, sources.GITHUB_DIGEST, FILES, asset=r'tools-[0-9.]+-build\.zip'),), 5_000_000,
        mirror=(sources.Download(LATEST, '.sha256', FILES),), mirror_publisher='example.test')
    monkeypatch.setattr(sources, '_recipes', lambda: {'ffmpeg': recipe})
    listing = {'tag_name': '9.1', 'assets': [
        {'name': 'tools-9.1-build.7z', 'browser_download_url': ASSET_URL[:-4] + '.7z', 'digest': 'sha256:' + '1' * 64},
        {'name': 'tools-9.1-build.zip', 'browser_download_url': asset_url,
         'digest': digest if digest is not None else 'sha256:' + sha(FFMPEG_ZIP).upper()}]}
    return {RELEASE_API: json.dumps(listing).encode(), asset_url: FFMPEG_ZIP}


def test_a_release_is_read_from_githubs_list_with_its_checksum(recipes, empty_path, monkeypatch):
    web = FakeWeb(from_a_release(monkeypatch))
    install.install('ffmpeg', web=web)
    assert own('ffmpeg').read_bytes() == b'the ffmpeg program' and own('ffprobe').is_file()
    assert web.asked == [('text', RELEASE_API), ('save', ASSET_URL)]


def test_when_github_cannot_be_reached_the_smaller_build_comes_from_the_other_place(recipes, empty_path, monkeypatch):
    from_a_release(monkeypatch)
    web, lines = ffmpeg_web(), []
    web.down = {RELEASE_API}
    install.install('ffmpeg', web=web, log=lines.append)
    assert own('ffmpeg').read_bytes() == b'the ffmpeg program' and own('ffprobe').is_file()
    assert web.asked == [('text', RELEASE_API), ('pin', LATEST), ('text', PINNED + '.sha256'), ('save', PINNED)]
    assert ('the releases could not be reached (error 503); downloading the smaller build from example.test instead.'
            in lines)
    assert not [p for p in programs.folder().iterdir() if p.name.startswith(install.WORK_PREFIX)]


def test_an_update_never_trades_a_working_copy_for_the_smaller_build(recipes, empty_path, monkeypatch):
    from_a_release(monkeypatch)
    for name in ('ffmpeg', 'ffprobe'):
        make_program(own(name), 'the full build')
    web = ffmpeg_web()
    web.down = {RELEASE_API}
    with pytest.raises(install.SetupFailed) as problem:
        install.install('ffmpeg', web=web, replace=True, newest=True)
    assert problem.value.unreachable and web.asked == [('text', RELEASE_API)]
    assert own('ffmpeg').read_bytes() == own('ffprobe').read_bytes() == b'the full build'


def test_a_wrong_checksum_is_never_retried_from_the_other_place(recipes, empty_path, monkeypatch):
    web = FakeWeb(from_a_release(monkeypatch, digest='sha256:' + '0' * 64), {LATEST: PINNED})
    with refused('damaged or changed', 'checksum'):
        install.install('ffmpeg', web=web)
    assert ('pin', LATEST) not in web.asked and leftovers() == []


@pytest.mark.parametrize('asset_url, digest, message', [
    (ASSET_URL, '', 'published no checksum'),                                  # GitHub lists no checksum
    (ASSET_URL, 'sha256:' + '0' * 64, 'checksum'),
    ('https://elsewhere.test/tools-9.1-build.zip', None, 'now leads to elsewhere.test'),
])
def test_a_release_is_checked_like_any_other_site(recipes, empty_path, monkeypatch, asset_url, digest, message):
    web = FakeWeb(from_a_release(monkeypatch, asset_url, digest))
    with refused('to be safe|safe, so|not what the app expected|damaged or changed|real download', message):
        install.install('ffmpeg', web=web)
    assert leftovers() == []


def test_a_release_without_exactly_one_matching_file_is_refused(recipes, empty_path, monkeypatch):
    files = from_a_release(monkeypatch)
    files[RELEASE_API] = b'{"assets": []}'
    with refused('no longer where', 'not exactly one file'):
        install.install('ffmpeg', web=FakeWeb(files))
    files[RELEASE_API] = b'not json'
    with refused('no longer where', 'not exactly one file'):
        install.install('ffmpeg', web=FakeWeb(files))
    assert leftovers() == []


def test_old_leftovers_of_a_crash_are_swept_but_not_a_running_install(empty_path):
    programs.folder().mkdir(parents=True)
    old = programs.folder() / f'{install.WORK_PREFIX}old'
    fresh = programs.folder() / f'{install.WORK_PREFIX}fresh'
    for folder in (old, fresh):
        folder.mkdir()
        (folder / 'download-0').write_bytes(b'x')
    day_ago = time.time() - install.STALE_S - 60
    os.utime(old, (day_ago, day_ago))
    install._sweep(programs.folder())
    assert not old.exists() and fresh.exists()


def test_a_system_without_downloads_gets_how_to_install_by_hand(monkeypatch):
    monkeypatch.setattr(sources, '_recipes', lambda: {})
    with pytest.raises(install.SetupFailed, match='cannot install'):
        install.install('ffmpeg')
    assert sources.manual('ffmpeg') in (texts.MANUAL_OTHER, texts.MANUAL_MAC.format(package='ffmpeg'))


# ---------- the pieces that touch the outside world (with fakes) ----------

def test_the_version_check_starts_a_real_program_and_reads_its_answer(monkeypatch):
    monkeypatch.setitem(sources.VERSION_CHECK, 'python', ('--version', r'Python \d'))
    assert install.check_runs(Path(sys.executable), 'python').startswith('Python 3')
    monkeypatch.setitem(sources.VERSION_CHECK, 'python', ('--version', r'ffmpeg version'))
    with pytest.raises(install.SetupFailed, match='does not start'):
        install.check_runs(Path(sys.executable), 'python')
    with pytest.raises(install.SetupFailed, match='does not start'):
        install.check_runs(Path(sys.executable).with_name('no-such-program.exe'), 'python')


@pytest.mark.parametrize('verify, team, ok', [(0, 'KU3N25YGLU', True), (0, 'SOMEONEELS', False),
                                              (1, 'KU3N25YGLU', False)])
def test_the_mac_signature_must_be_valid_and_from_the_publishers_team(monkeypatch, tmp_path, verify, team, ok):
    import subprocess

    def fake_run(args, **kwargs):
        if '--verify' in args:
            return subprocess.CompletedProcess(args, verify, '', '' if not verify else 'invalid signature')
        return subprocess.CompletedProcess(args, 0, '', f'Executable=x\nAuthority=Developer ID Application\n'
                                                        f'TeamIdentifier={team}\n')
    monkeypatch.setattr(proc, 'run', fake_run)
    if ok:
        install._check_signature(tmp_path / 'ffmpeg', 'ffmpeg', sources.RIEDL_TEAM)
    else:
        with refused('who made this download', 'not signed by team'):
            install._check_signature(tmp_path / 'ffmpeg', 'ffmpeg', sources.RIEDL_TEAM)


class FakeResponse(io.BytesIO):
    def __init__(self, data: bytes, length: int | None = None):
        super().__init__(data)
        self.headers = Message()
        if length is not None:
            self.headers['Content-Length'] = str(length)


class FakeOpener:
    def __init__(self, answer):
        self.answer, self.opened = answer, []

    def open(self, request, timeout=None):
        self.opened.append(request.full_url)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def test_web_downloads_hash_as_they_go_and_check_the_length(tmp_path):
    web, data = install.Web(), b'x' * 700_000
    web._follow = FakeOpener(FakeResponse(data, len(data)))
    seen = []
    digest = web.save('https://example.test/file', tmp_path / 'one', lambda done, total: seen.append((done, total)),
                      proc.CancelToken())
    assert digest == sha(data) and (tmp_path / 'one').read_bytes() == data and seen[-1] == (len(data), len(data))
    web._follow = FakeOpener(FakeResponse(data, len(data) + 5))
    with refused('stopped before the end', 'example.test: 700000 of 700005 bytes'):
        web.save('https://example.test/file', tmp_path / 'two', lambda *a: None, proc.CancelToken())
    web._follow = FakeOpener(FakeResponse(b'', install.MAX_BYTES + 1))
    with refused('much bigger', 'bytes'):
        web.save('https://example.test/file', tmp_path / 'three', lambda *a: None, proc.CancelToken())
    token = proc.CancelToken()
    token.cancel()
    web._follow = FakeOpener(FakeResponse(data, len(data)))
    with pytest.raises(Cancelled):
        web.save('https://example.test/file', tmp_path / 'four', lambda *a: None, token)


def test_web_turns_network_trouble_into_plain_messages(tmp_path):
    import ssl
    web = install.Web()
    web._follow = FakeOpener(urllib.error.URLError(OSError('getaddrinfo failed')))
    with refused('could not be reached', 'example.test: '):
        web.text('https://example.test/SUMS')
    web._follow = FakeOpener(urllib.error.URLError(ssl.SSLCertVerificationError('certificate verify failed')))
    with refused('date and time', 'certificate verify failed'):
        web.save('https://example.test/file', tmp_path / 'x', lambda *a: None, proc.CancelToken())
    web._follow = FakeOpener(urllib.error.HTTPError('https://example.test/SUMS', 404, 'Not Found', Message(), None))
    with refused('has a problem right now', 'example.test: error 404'):
        web.text('https://example.test/SUMS')


def test_web_pins_a_latest_address_to_where_it_leads():
    web = install.Web()
    headers = Message()
    headers['Location'] = '/releases/download/v9/tool.zip'
    web._stay = FakeOpener(urllib.error.HTTPError('https://example.test/latest/tool.zip', 302, 'Found', headers, None))
    assert web.pin('https://example.test/latest/tool.zip') == 'https://example.test/releases/download/v9/tool.zip'
    web._stay = FakeOpener(FakeResponse(b'already exact'))
    assert web.pin('https://example.test/v9/tool.zip') == 'https://example.test/v9/tool.zip'


def test_web_never_uses_plain_http():
    web = install.Web()
    with refused('not safe', 'without https'):
        web.text('http://example.test/SUMS')
    handler = install._HttpsOnlyRedirects()
    request = install.urllib.request.Request('https://example.test/latest/x.zip')
    with refused('not safe', 'without https'):
        handler.redirect_request(request, None, 302, 'Found', Message(), 'http://example.test/x.zip')


def test_every_real_source_is_https_with_a_checksum_and_mac_ffmpeg_is_signature_checked():
    for table in (sources.WINDOWS, sources.MAC_APPLE_SILICON):
        assert set(table) == set(sources.UNITS)
        for unit, recipe in table.items():
            assert recipe.unit == unit
            assert bool(recipe.mirror) == bool(recipe.mirror_publisher)
            for download in recipe.downloads + recipe.mirror:
                assert download.url.startswith('https://') and download.checksum
                assert {program for program, _ in download.files} <= set(sources.UNITS[unit])
    assert all(d.team == sources.RIEDL_TEAM for d in sources.MAC_APPLE_SILICON['ffmpeg'].downloads)
    assert sources.unit_of('ffprobe') == sources.unit_of('ffmpeg') == 'ffmpeg'
    expected = system.IS_WINDOWS or (system.IS_MAC and os.uname().machine == 'arm64')
    assert (sources.recipe('ffmpeg') is not None) == expected


def test_windows_gets_the_full_build_and_nothing_that_only_looks_like_it():
    """A release holds six files. Only one is a zip with both programs, whole, and the fast AV1 encoder."""
    download, = sources.WINDOWS['ffmpeg'].downloads
    offered = [f'ffmpeg-9.1-{kind}.{ending}' for kind in ('essentials_build', 'full_build', 'full_build-shared')
               for ending in ('7z', 'zip')]
    assert [name for name in offered if install.re.fullmatch(download.asset, name)] == ['ffmpeg-9.1-full_build.zip']
    assert download.checksum == sources.GITHUB_DIGEST


# ---------- the setup window, Settings and the main window ----------

@pytest.fixture
def windows_recipes(monkeypatch):
    """The window tests use the Windows recipes on every system (only their names are shown)."""
    monkeypatch.setattr(sources, '_recipes', lambda: sources.WINDOWS)


@pytest.fixture
def fake_install(monkeypatch):
    """Installs that make stand-in program files instead of downloading; ``behaviour[unit]`` can change that."""
    behaviour = {}
    calls = []

    def fake(unit, *, only=None, cancel=None, report=None, log=None, **kwargs):
        calls.append((unit, list(only or [])))
        report(50, 'Downloading… 1 of 2 MB')
        action = behaviour.get(unit)
        if action == 'fail':
            raise install.SetupFailed(texts.NO_CONNECTION.format(reason='offline'))
        if action == 'wait':
            while not cancel.cancelled:
                time.sleep(0.01)
            cancel.check()
        return [make_program(own(name)) for name in (only or sources.UNITS[unit])]
    monkeypatch.setattr(install, 'install', fake)
    # The stand-ins cannot start: they answer Settings' question for their version here, else it would call them broken
    monkeypatch.setattr(proc, 'version', lambda name: proc.exe(name) and f'{name} 1.0')
    return behaviour, calls


def window_with(qtbot, *found):
    """A main window with only these programs found (in the programs folder; PATH is empty), once the pages' own
    start-up checks have ended (a running job's text would cover the bottom bar's message)."""
    from app.window import MainWindow
    for name in found:
        make_program(own(name))
    window = MainWindow()
    qtbot.addWidget(window)
    qtbot.waitUntil(lambda: not window.jobs.active(), timeout=15000)
    return window


def finished(qtbot, installs, unit):
    qtbot.waitUntil(lambda: installs.job(unit) is not None and not installs.running(unit), timeout=5000)
    qtbot.waitUntil(lambda: getattr(installs.job(unit), 'setup_handled', False), timeout=5000)


@pytest.mark.gui
def test_no_setup_window_when_every_program_is_found(qtbot, empty_path, windows_recipes):
    from app.setup.window import SetupWindow
    window = window_with(qtbot, *programs.NEEDED)
    assert window.offer_setup() is None
    assert window.findChildren(SetupWindow) == []
    window.check_programs()
    assert window.bottom_bar.text.text() == 'Ready'


@pytest.mark.gui
@pytest.mark.parametrize('whisper', [True, False])      # is there a Whisper for this computer? Not on a Mac that runs from the source
def test_a_missing_program_opens_the_setup_window_and_install_works(qtbot, empty_path, windows_recipes, fake_install, monkeypatch, whisper):
    monkeypatch.setattr(need('subtitles.engine'), 'can_run', lambda: whisper)
    behaviour, calls = fake_install
    window = window_with(qtbot, 'ffmpeg')
    window.check_programs()
    assert window.bottom_bar.text.text() == window_texts.BAR_MISSING
    setup = window.offer_setup()
    assert setup is not None and setup.isVisible() and setup.windowTitle() == texts.WINDOW_TITLE
    row = setup.rows['ffmpeg']
    assert row.status.text() == texts.STATUS_MISSING and row.action.text() == texts.BUTTON_INSTALL
    assert row.action.accessibleName() == 'Install Video engine (ffmpeg)'
    assert row.kind.text() == 'Needed, about 265 MB' and row.publisher.text() == 'Free, from Gyan, on GitHub'
    assert setup.summary.text() == texts.WITHOUT
    # what to do now is the bright button, and the one Enter presses
    assert row.action.isDefault() and row.action.property('role') == 'primary' != setup.done_button.property('role')
    row.action.click()
    finished(qtbot, setup.installs, 'ffmpeg')
    assert calls == [('ffmpeg', ['ffprobe'])]               # only the one that is missing
    assert row.status.text() == texts.STATUS_INSTALLED and not row.action.isVisible()
    assert ('whisper' in setup.rows) == whisper and row.kind.text() == 'Needed'
    assert setup.summary.isVisible() and setup.summary.text() == (texts.APP_READY if whisper else texts.ALL_READY)
    assert setup.done_button.isDefault() and setup.done_button.property('role') == 'primary'
    assert window.bottom_bar.text.text() == 'Installed: Video engine (ffmpeg)'     # (not the last step, "Installing…")
    page = window.settings_page                 # Settings asks the new copies for their version after an install
    qtbot.waitUntil(lambda: page.advanced.programs_summary.text() == advanced_texts.PROGRAMS_ALL_FOUND, timeout=15000)
    assert window.offer_setup() is None                     # nothing missing any more: no window
    setup.done_button.click()
    assert not setup.isVisible()


def past_options(qtbot, setup):
    """Continue on the options step with nothing to write: a new installation has "Start menu" switched on, which these tests are
    not about (and some of them take away the search path its shortcut is made with)."""
    if 'start_menu' in setup.options_step.switches:
        setup.options_step.switches['start_menu'].setChecked(False)
    setup.options_step.go_on.click()
    assert setup.options_step is None


@pytest.mark.gui
def test_setup_leads_from_the_language_over_the_look_to_the_programs(qtbot, empty_path, windows_recipes, isolated_settings):
    from app.setup.window import SetupWindow
    window = window_with(qtbot)
    setup = window.settings_page.open_setup()
    assert isinstance(setup, SetupWindow) and setup.windowTitle() == texts.LANGUAGE_TITLE
    assert setup.language_choice.isVisible() and not setup.programs_step.isVisible()
    setup.language_choice.set_value(language.SPANISH)
    setup.language_continue.click()
    assert setup.language_step is None and setup.look_step.isVisible() and not setup.programs_step.isVisible()
    setup.look_step.go_on.click()
    assert setup.look_step is None and setup.options_step.isVisible() and not setup.programs_step.isVisible()
    past_options(qtbot, setup)
    assert setup.programs_step.isVisible()
    assert isolated_settings.get(language.SETTING) == language.SPANISH
    assert setup.windowTitle() == texts.WINDOW_TITLE and setup.restart_button.isVisible()


@pytest.mark.gui
def test_a_failed_install_says_why_and_offers_try_again(qtbot, empty_path, windows_recipes, fake_install):
    behaviour, calls = fake_install
    behaviour['ffmpeg'] = 'fail'
    setup = window_with(qtbot).offer_setup()
    row = setup.rows['ffmpeg']
    row.action.click()
    finished(qtbot, setup.installs, 'ffmpeg')
    assert 'could not be reached: offline' in row.status.text() and row.status.property('role') == 'error'
    assert row.action.text() == texts.BUTTON_TRY_AGAIN
    behaviour['ffmpeg'] = None
    row.action.click()
    finished(qtbot, setup.installs, 'ffmpeg')
    assert row.status.text() == texts.STATUS_INSTALLED


@pytest.mark.gui
def test_cancel_stops_an_install_and_install_comes_back(qtbot, empty_path, windows_recipes, fake_install):
    behaviour, calls = fake_install
    behaviour['ffmpeg'] = 'wait'
    setup = window_with(qtbot).offer_setup()
    row = setup.rows['ffmpeg']
    row.action.click()
    qtbot.waitUntil(lambda: row.action.text() == texts.BUTTON_CANCEL and row.bar.isVisible(), timeout=5000)
    assert row.action.accessibleName() == 'Cancel installing Video engine (ffmpeg)'
    row.action.click()
    finished(qtbot, setup.installs, 'ffmpeg')
    assert row.status.text() == texts.STATUS_CANCELLED and row.action.text() == texts.BUTTON_INSTALL
    assert not row.bar.isVisible() and programs.missing() == ['ffmpeg', 'ffprobe']


@pytest.mark.gui
def test_settings_offers_install_for_missing_programs_and_run_setup_again(qtbot, empty_path, windows_recipes,
                                                                        fake_install, isolated_settings):
    from app.settings.page import SettingsPage
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    make_program(own('ffmpeg'))
    lines = []
    page = SettingsPage(Context(isolated_settings, JobManager(), Bus(), lines.append, current_guard))
    qtbot.addWidget(page)                       # not shown: showing it would start the stand-in programs
    page.advanced.show_programs(page.advanced._check_number, {'ffmpeg': (True, '9.1'), 'ffprobe': (False, 'not found')})
    visible = {name: b.text() for name, b in page.advanced.install_buttons.items() if not b.isHidden()}
    assert visible == {'ffprobe': texts.BUTTON_INSTALL}     # (no Update for the other one meanwhile)
    assert page.advanced.install_buttons['ffprobe'].accessibleName() == 'Install ffprobe'
    page.advanced.install_buttons['ffprobe'].click()
    finished(qtbot, page.installs, 'ffmpeg')
    visible = {name: b.text() for name, b in page.advanced.install_buttons.items() if not b.isHidden()}
    assert visible == {'ffmpeg': texts.BUTTON_UPDATE}       # both there: one Update for the two
    setup = page.open_setup()
    assert setup.isVisible() and page.open_setup() is setup            # one window, shown again
    assert setup.rows['ffmpeg'].status.text() == texts.STATUS_INSTALLED


@pytest.mark.gui
def test_after_an_install_a_settings_path_that_is_gone_is_cleared(qtbot, empty_path, windows_recipes, fake_install,
                                                                  isolated_settings, tmp_path):
    gone = str(tmp_path / 'old' / programs.file_name('ffmpeg'))
    isolated_settings.set('tool_paths', {'ffmpeg': gone, 'ffprobe': ''})
    window = window_with(qtbot)
    setup = window.offer_setup()
    assert 'ffmpeg' in programs.missing()
    setup.rows['ffmpeg'].action.click()
    finished(qtbot, setup.installs, 'ffmpeg')
    assert isolated_settings.get('tool_paths')['ffmpeg'] == ''
    assert Path(proc.exe('ffmpeg')) == own('ffmpeg')
    assert window.settings_page.advanced.paths['ffmpeg'].text() == ''
    qtbot.waitUntil(lambda: any('no longer exists' in line for line in window.log_view.toPlainText().splitlines()),
                    timeout=5000)


@pytest.mark.gui
def test_settings_notices_an_install_that_ends_at_once(qtbot, empty_path, windows_recipes, fake_install,
                                                       isolated_settings, tmp_path, monkeypatch):
    """The install may be over before ``Installs.start`` returns: Settings still reads the cleared path again."""
    from core.jobs import Job
    gone = str(tmp_path / 'old' / programs.file_name('ffmpeg'))
    isolated_settings.set('tool_paths', {'ffmpeg': gone, 'ffprobe': ''})
    window = window_with(qtbot)
    page = window.settings_page
    assert page.advanced.paths['ffmpeg'].text() == gone
    monkeypatch.setattr(Job, 'start', Job._run)             # the whole job runs inside start()
    page.installs.start('ffmpeg')
    assert isolated_settings.get('tool_paths')['ffmpeg'] == '' and page.advanced.paths['ffmpeg'].text() == ''


@pytest.mark.gui
def test_where_nothing_can_be_downloaded_the_window_says_how_to_install_by_hand(qtbot, empty_path, monkeypatch):
    monkeypatch.setattr(sources, '_recipes', lambda: {})
    window = window_with(qtbot, 'ffmpeg')
    setup = window.offer_setup()
    row = setup.rows['ffmpeg']
    assert sources.manual('ffmpeg') in row.status.text() and not row.action.isVisible()
    page = window.settings_page
    page.advanced.show_programs(page.advanced._check_number, {'ffmpeg': (True, '1'), 'ffprobe': (False, 'not found')})
    assert page.advanced.install_buttons['ffprobe'].isHidden()


# ---------- real downloads (only with --online) ----------

# What the pages need from the build the setup window installs: (what, its names, one is enough).
ENCODERS = [('H.264', ('libx264',)), ('H.265', ('libx265',)), ('AV1', ('libsvtav1', 'libaom-av1')),
            ('VP9', ('libvpx-vp9',))]
FILTERS = [('HDR to SDR', ('zscale',)), ('tone mapping', ('tonemap',))]


def listed(option: str) -> set[str]:
    """The names ffmpeg lists for ``-encoders`` or ``-filters`` (the second word of each line)."""
    lines = proc.run([proc.exe('ffmpeg'), '-hide_banner', option]).stdout.splitlines()
    return {words[1] for words in map(str.split, lines) if len(words) > 1}


@pytest.mark.online
def test_real_install_from_the_publisher(empty_path):
    if sources.recipe('ffmpeg') is None:
        pytest.skip('no downloads for this computer')
    lines = []
    placed = install.install('ffmpeg', log=lines.append)
    print('\n'.join(lines))
    assert [path.name for path in placed] == [programs.file_name(name) for name in programs.NEEDED]
    assert programs.missing() == [] and all(proc.version(name) for name in programs.NEEDED)
    assert not [p for p in programs.folder().iterdir() if p.name.startswith(install.WORK_PREFIX)]
    missing = []
    for option, wanted in (('-encoders', ENCODERS), ('-filters', FILTERS)):
        names = listed(option)
        for what, choices in wanted:
            found = [name for name in choices if name in names]
            print(f'{what}: {", ".join(found) or "MISSING"}')
            missing += [] if found else [what]
    assert missing == []


@pytest.mark.online
def test_real_install_from_the_other_place(empty_path):
    recipe = sources.recipe('ffmpeg')
    if recipe is None or not recipe.mirror:
        pytest.skip('no other place for this computer')
    web = install.Web()
    real_text = web.text

    def refusing(url):                          # GitHub cannot be reached
        if url == recipe.downloads[0].url:
            raise install.SetupFailed('pretend GitHub is down', unreachable=True)
        return real_text(url)
    web.text = refusing
    lines = []
    try:
        install.install('ffmpeg', web=web, log=lines.append)
    except install.SetupFailed as error:
        if error.unreachable:                   # gyan.dev turns GitHub's machines away ("503"): nothing to test there
            pytest.skip(f'the other place turned this computer away: {error.reason}')
        raise
    print('\n'.join(lines))
    assert programs.missing() == [] and proc.version('ffmpeg')
    assert any('could not be reached' in line for line in lines)
