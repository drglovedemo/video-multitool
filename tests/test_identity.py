"""Every name the system or another program sees is this app's own: settings, registry, the single-copy socket, hidden
files, downloads. An app built on the same base may run beside this one, and the two must never answer for each other.
"""
import json
import re
import subprocess
import uuid
from pathlib import Path

import pytest

from core import hidden, identity

ROOT = Path(__file__).resolve().parent.parent
# Written in pieces, so that this file does not hold the words it looks for.
FORBIDDEN = re.compile('|'.join([r'audio[ _-]?' + 'multitool', r'(?<!VIDEO_)\b' + r'MULTITOOL_[A-Z]', 'yt-?' + 'dlp',
                                 r'\bde' + r'no\b', 'coo' + 'kies', r'download' + r's?[ _-]page']), re.IGNORECASE)
OTHER = 'Audio'                     # the app this one's base comes from
SKIPPED = {'tests/test_identity.py', 'THIRD-PARTY-NOTICES.md'}      # (the notices may name where a part comes from)
# The one place the other app is named on purpose: the front page's link to it, as the sister app.
SISTER = f'[{OTHER} Multitool](https://github.com/drglovedemo/{OTHER.lower()}-multitool)'


def project_files() -> list[str]:
    """The files git keeps, and new ones it does not ignore (a mistake shows before it is committed)."""
    try:
        done = hidden.run(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=ROOT,
                          capture_output=True, encoding='utf-8', stdin=subprocess.DEVNULL)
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
             for number, line in enumerate((text_of(name) or '').splitlines(), 1)
             if FORBIDDEN.search(line.replace(SISTER, '') if name == 'README.md' else line)]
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


def test_the_two_apps_never_hand_files_to_each_other(qtbot, monkeypatch):
    """Both run at once for the same user: each one's files reach only itself, and neither takes the other for a second copy."""
    from app import handover, single
    user = f'test-{uuid.uuid4().hex[:8]}'           # a real copy may be running here
    monkeypatch.setenv('LOGNAME', user)             # read first, as getpass.getuser() does
    monkeypatch.delenv(identity.ENV_INSTANCE, raising=False)
    monkeypatch.setenv(identity.ENV_INSTANCE.removeprefix('VIDEO_'), 'shared')      # the other app's own setting: not read
    ours, others = handover.server_name(), handover.server_name().replace('Video', OTHER)
    assert ours == f'VideoMultitool-{user}' and others == f'{OTHER}Multitool-{user}'
    handed, other_app = single.claim([], others)                                    # the other app runs, this one does not
    assert not handed
    try:
        assert not handover.send(['/videos/a.mp4']) and not other_app.hasPendingConnections()
        handed, this_app = single.claim(['/videos/a.mp4'])                          # so this one starts itself
        assert not handed and this_app is not None
        this_app.close()
        assert not handover.send(['/music/a.wav'], ours)                            # and gone again: the other never answers
    finally:
        other_app.close()


@pytest.mark.parametrize('system', ['windows', 'mac'])
def test_the_two_apps_never_offer_each_others_updates(system, tmp_path):
    from app.update import prepare, releases
    theirs, ours = f'{OTHER}-Multitool-99.0.0-{system}.zip', f'Video-Multitool-99.0.0-{system}.zip'
    other_downloads = releases.DOWNLOADS.replace('/video-', f'/{OTHER.lower()}-')
    assert other_downloads != releases.DOWNLOADS

    def offered(name):
        asset = {'name': name, 'size': 1, 'digest': 'sha256:' + 'a' * 64, 'browser_download_url': f'{other_downloads}v.99.0.0/{name}'}
        return releases.newest(json.dumps([{'tag_name': 'v.99.0.0', 'assets': [asset]}]), '0.1.0', system)
    assert offered(theirs) is None and offered(ours) is not None        # (the name alone decides what is offered)
    with pytest.raises(prepare.UpdateFailed):                           # and nothing is fetched from the other app's address
        prepare.GitHub().save(offered(ours).url, tmp_path / 'update.zip', None, None)
    assert not (tmp_path / 'update.zip').exists()
