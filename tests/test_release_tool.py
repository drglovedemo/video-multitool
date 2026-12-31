"""packager/release.py and packager/windows_build.py: when they refuse, and what the release notes hold. (Nothing here builds or asks GitHub.)"""
import json
from types import SimpleNamespace

import pytest

from packager import release, windows_build

LOG = """# What changed

## v.9.1.0 — 2030-01-02

- New.

## v.9.0.1 — 2030-01-01

- Never published.

## v.9.0.0 — 2029-12-31

- Published.

---
Older.
"""


def test_a_tag_on_the_same_files_is_no_reason_to_refuse():
    assert release.refusal('9.1.0', '', 'files1', {'9.0.0'}) == ''
    assert release.refusal('9.1.0', 'files1', 'files1', {'9.0.0'}) == ''
    assert 'other files' in release.refusal('9.1.0', 'files2', 'files1', {'9.0.0'})
    assert 'already released' in release.refusal('9.1.0', 'files1', 'files1', {'9.1.0'})


def test_the_notes_end_at_the_last_published_version():
    notes = release.notes('9.1.0', {'9.0.0'}, LOG)
    assert notes.startswith('- New.') and '## v.9.0.1 ' in notes and 'Never published.' in notes
    assert 'v.9.0.0' not in notes and '- Published.' not in notes
    assert release.notes('9.1.0', {'9.0.1'}, LOG) == '- New.\n'
    assert 'Older' not in release.notes('9.1.0', set(), LOG)


def test_the_notes_of_this_projects_own_changelog():
    from core import __version__
    notes = release.notes(__version__, {'0.0.1'})
    assert len(notes) > 100 and f'v.{__version__} ' not in notes


def test_a_draft_does_not_count_as_published(monkeypatch):
    listed = [{'tagName': 'v.9.0.0', 'isDraft': False}, {'tagName': 'v.9.1.0', 'isDraft': True}]
    monkeypatch.setattr(release, 'run', lambda *args, **options: json.dumps(listed))
    assert release.published_versions() == {'9.0.0'}


def info(tests='success', build='success', name='Mac', end='success'):
    return {'workflowName': name, 'conclusion': end, 'jobs': [{'steps': [{'name': 'Run all tests', 'conclusion': tests},
                                                                        {'name': 'Build and check', 'conclusion': build}]}]}


def test_only_a_mac_run_that_tested_everything_and_built_is_released():
    assert release.run_problem(info()) == ''
    assert 'both test' in release.run_problem(info(tests='skipped')) and 'both test' in release.run_problem(info(build='skipped'))
    assert 'both test' in release.run_problem({**info(), 'jobs': []})
    assert 'green' in release.run_problem(info(end='failure')) and 'green' in release.run_problem(info(name='Build apps'))
    assert 'not finished' in release.run_problem(info(end=''))


@pytest.fixture
def app(tmp_path):
    folder = tmp_path / 'app'
    (folder / 'in').mkdir(parents=True)
    (folder / 'a.exe').write_bytes(b'one')
    (folder / 'in' / 'b.dll').write_bytes(b'two')
    return folder


def test_only_the_windows_app_that_was_built_from_these_files_is_released(app):
    paper = {'version': '9.1.0', 'tree': 'tree1', 'sum': windows_build.folder_sum(app)}
    assert windows_build.problem(paper, '9.1.0', 'tree1', app) == ''
    assert 'other files' in windows_build.problem(paper, '9.1.0', 'tree2', app)
    assert 'other files' in windows_build.problem(paper, '9.2.0', 'tree1', app)
    assert 'other files' in windows_build.problem({}, '9.1.0', 'tree1', app)
    (app / 'in' / 'b.dll').write_bytes(b'2wo')
    assert 'not the one' in windows_build.problem(paper, '9.1.0', 'tree1', app)


def test_a_windows_app_that_is_here_is_not_built_again(app, monkeypatch, tmp_path):
    monkeypatch.setattr(release.recipe, 'DIST', tmp_path)
    monkeypatch.setattr(release, 'APP_NAME', 'app')
    monkeypatch.setattr(windows_build, 'PAPER', tmp_path / 'windows-build.json')
    built = []

    def build(_args):
        built.append(1)
        paper = {'version': '9.1.0', 'tree': 'tree1', 'sum': windows_build.folder_sum(app)}
        windows_build.PAPER.write_text(json.dumps(paper))
    monkeypatch.setattr(windows_build, 'main', build)
    assert release.windows_app('9.1.0', 'tree1') == app and built == [1]
    assert release.windows_app('9.1.0', 'tree1') == app and built == [1]
    with pytest.raises(SystemExit, match='other files'):               # a build that does not give what was asked for
        release.windows_app('9.1.0', 'tree2')


def test_names_of_this_computer_in_the_app_are_found(tmp_path):
    (tmp_path / 'lib').mkdir()
    (tmp_path / 'lib' / 'clean.bin').write_bytes(b'\x00/usr/lib\x00')
    names = ['C:\\Users\\Someone', '']
    assert windows_build.names_in(tmp_path, names) == []
    (tmp_path / 'lib' / 'plain.bin').write_bytes(b'\x00c:\\users\\someone\\project\\a.py\x00')
    (tmp_path / 'lib' / 'wide.bin').write_bytes('xC:\\Users\\Someone\\a'.encode('utf-16-le'))
    assert windows_build.names_in(tmp_path, names) == ['lib/plain.bin', 'lib/wide.bin']


def test_changes_that_are_not_committed_are_not_built(monkeypatch):
    monkeypatch.setattr(windows_build.sys, 'platform', 'win32')
    monkeypatch.setattr(windows_build.platform, 'python_version_tuple',
                        lambda: tuple((windows_build.ROOT / '.python-version').read_text('utf-8').strip().split('.')) + ('0',))
    monkeypatch.setattr(windows_build, 'git', lambda *args: ' M app/window.py')
    monkeypatch.setattr(windows_build, 'run', lambda *args: pytest.fail('it began to build'))
    with pytest.raises(SystemExit, match='not committed'):
        windows_build.main([])


def test_a_program_that_fails_ends_the_release(monkeypatch):
    monkeypatch.setattr(release.hidden, 'run', lambda *a, **k: SimpleNamespace(returncode=1, stdout='', stderr='no network'))
    with pytest.raises(SystemExit, match='no network'):
        release.run('gh', 'x')
