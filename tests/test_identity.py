"""Every name the system or another program sees is this app's own: settings, registry, the single-copy socket, hidden
files, downloads. An app built on the same base may run beside this one, and the two must never answer for each other.
"""
import re
import subprocess
from pathlib import Path

import pytest

from core import identity

ROOT = Path(__file__).resolve().parent.parent
# Written in pieces, so that this file does not hold the words it looks for.
FORBIDDEN = re.compile('|'.join([r'audio[ _-]?' + 'multitool', r'(?<!VIDEO_)\b' + r'MULTITOOL_[A-Z]', 'yt-?' + 'dlp',
                                 r'\bde' + r'no\b', 'coo' + 'kies', r'download' + r's?[ _-]page']), re.IGNORECASE)
SKIPPED = {'tests/test_identity.py', 'THIRD-PARTY-NOTICES.md'}      # (the notices may name where a part comes from)


def project_files() -> list[str]:
    """The files git keeps, and new ones it does not ignore (a mistake shows before it is committed)."""
    try:
        done = subprocess.run(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=ROOT,
                              capture_output=True, encoding='utf-8', stdin=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except OSError:
        pytest.skip('git is not installed')
    if done.returncode:
        pytest.skip('not a git copy of the project')
    return sorted({name for name in done.stdout.split('\0') if name and (ROOT / name).is_file()})


def text_of(name: str) -> str | None:
    data = (ROOT / name).read_bytes()
    if b'\0' in data:
        return None                 # a picture, a font
    return data.decode('utf-8', 'replace')


def test_no_file_holds_another_apps_names_or_parts():
    found = [f'{name}:{number}: {line.strip()[:120]}'
             for name in project_files() if name not in SKIPPED
             for number, line in enumerate((text_of(name) or '').splitlines(), 1) if FORBIDDEN.search(line)]
    found += [name for name in project_files() if FORBIDDEN.search(name)]
    assert not found, 'names of another app, or of parts this one does not have:\n' + '\n'.join(found)


def test_the_words_are_really_found():
    """The search itself: what it must catch, and what is this app's own."""
    for wrong in ('Audio ' + 'Multitool', 'audio-' + 'multitool', 'Audio' + 'Multitool', 'MULTITOOL_' + 'CONFIG',
                  'yt-' + 'dlp', 'de' + 'no', 'coo' + 'kies_browser', 'Download' + ' page'):
        assert FORBIDDEN.search(f'x {wrong} y'), wrong
    for right in ('VIDEO_MULTITOOL_CONFIG', 'Video Multitool', '.multitool-', 'denoise', 'the downloads folder'):
        assert not FORBIDDEN.search(right), right


def test_the_names_themselves():
    assert (identity.APP_NAME, identity.APP_ID, identity.SLUG, identity.FILE_NAME) == (
        'Video Multitool', 'VideoMultitool', 'video-multitool', 'Video-Multitool')
    assert identity.REPOSITORY.endswith('/video-multitool') and identity.BUNDLE_ID == 'local.video-multitool'
    assert identity.PREFIX == '.videomultitool-' and identity.PREFIX in identity.HIDDEN_PREFIXES
    environment = {value for name, value in vars(identity).items() if name.startswith('ENV_')}
    assert len(environment) == 5 and all(value.startswith('VIDEO_MULTITOOL_') for value in environment)


def test_every_part_uses_them(monkeypatch):
    from app import autostart, fileassoc, handover, startcheck
    from app.update import prepare, releases
    from core import motion, safety
    from packager import recipe
    assert autostart.NAME.startswith('Video') and 'VideoMultitool' in fileassoc.PROG_ID
    assert fileassoc.APP_KEY == r'Software\VideoMultitool'
    monkeypatch.delenv(identity.ENV_INSTANCE, raising=False)
    assert handover.server_name().startswith('VideoMultitool-')
    monkeypatch.setenv(identity.ENV_INSTANCE, 'another-copy')
    assert handover.server_name() == 'another-copy'
    assert startcheck.ENV == identity.ENV_CHECK and prepare.SOURCE_ENV == identity.ENV_UPDATE_SOURCE
    assert motion.ENV == identity.ENV_MOTION
    # hidden files: every one of the safety layer's own starts with this app's prefix, never with another app's
    names = [value for name, value in vars(safety).items() if name.isupper() and isinstance(value, str)
             and value.startswith('.')]
    assert len(names) >= 6 and all(value.startswith(identity.PREFIX) for value in names), names
    assert f'/{identity.REPOSITORY}/' in releases.RELEASES_API and f'/{identity.REPOSITORY}/' in releases.DOWNLOADS
    assert releases.asset_name('0.1.0', 'mac') == 'Video-Multitool-0.1.0-mac.zip'
    assert recipe.BUNDLE_ID == 'local.video-multitool.packaged'


def test_settings_live_in_this_apps_own_folder(monkeypatch):
    from core import settings
    monkeypatch.delenv(identity.ENV_CONFIG, raising=False)
    assert settings.config_path().parent.name == identity.APP_NAME      # only asked for: nothing is read or written
