"""The version number: written once (``core.__version__``), on top of the changelog, and raised with every change to the
app's code."""
import re
import subprocess
from pathlib import Path

import pytest

from app.update.releases import newer, version_key
from core import __version__, shown_version

ROOT = Path(__file__).resolve().parent.parent
ENTRY = re.compile(r'^## (v\.\d+\.\d+\.\d+) — (\d{4}-\d\d-\d\d)$', re.MULTILINE)
# A change to one of these is a change to the app; tests, documents, pictures of the look and workflows are not.
CODE = ['app', 'core', 'tools', 'assets', 'packager', 'run.pyw', 'requirements.txt', 'requirements-lock.txt']


def git(*args) -> str:
    try:
        done = subprocess.run(['git', *args], cwd=ROOT, capture_output=True, encoding='utf-8', stdin=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except OSError:
        pytest.skip('git is not installed')
    if done.returncode:
        pytest.skip('not a git copy of the project')
    return done.stdout


def newest_tag() -> str:
    tags = [tag for tag in git('tag', '--list', 'v.*').split() if version_key(tag)]
    if not tags:
        pytest.skip('no version tags here (nothing released yet, or a copy without them, as on GitHub)')
    return max(tags, key=version_key)


def test_the_version_is_three_numbers():
    assert re.fullmatch(r'\d+\.\d+\.\d+', __version__) and shown_version() == f'v.{__version__}'


def test_the_changelog_starts_with_this_version():
    path = ROOT / 'CHANGELOG.md'
    if not path.is_file():
        pytest.skip('CHANGELOG.md is not written yet')
    text = path.read_text(encoding='utf-8')
    headings = [line for line in text.splitlines() if line.startswith('## ')]
    entries = [found.group(1) for found in ENTRY.finditer(text)]
    assert len(entries) == len(headings), 'a heading is not like "## v.0.1.0 — 2026-12-22"'
    assert entries and entries[0] == shown_version(), 'the top entry is not about this version'
    keys = [version_key(entry) for entry in entries]
    assert keys == sorted(set(keys), reverse=True), 'newest first, each version once'


def test_changed_code_has_a_new_version():
    """Code that differs from the newest version tag needs a higher number than that tag."""
    tag = newest_tag()
    changed = git('diff', '--name-only', tag, '--', *CODE).split('\n')[:-1]
    changed += git('ls-files', '--others', '--exclude-standard', '--', *CODE).split('\n')[:-1]
    if changed:
        assert newer(__version__, tag), (f'{len(changed)} code file(s) changed since {tag} (first: {changed[0]}): '
                                         'raise __version__ in core/__init__.py and add a CHANGELOG.md entry')
    else:
        assert not newer(tag, __version__)
