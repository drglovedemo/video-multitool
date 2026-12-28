"""Which look the app starts in: a new installation in Monochrome; whoever used it before keeps theirs, whatever happened to
settings.json."""
import json
from pathlib import Path

import pytest

from core import looks, settings

OUT = Path('/Out').absolute().as_posix()        # a whole path on Windows and on a Mac


def look_of(path) -> str:
    return settings.Settings(path).get(looks.SETTING)


@pytest.fixture
def path(tmp_path):
    folder = tmp_path / 'saved'
    folder.mkdir()
    return folder / 'settings.json'


def test_a_new_installation_starts_in_monochrome_and_stays_in_it(path):
    new = settings.Settings(path)
    assert new.get(looks.SETTING) == looks.MONOCHROME == looks.FOR_NEW
    assert not path.exists() and look_of(path) == looks.MONOCHROME      # closed before anything was saved: still new
    new.set('language', 'en')                                           # the first thing saved, whatever it is
    assert new.flush()
    assert json.loads(path.read_text('utf-8'))[looks.SETTING] == looks.MONOCHROME == look_of(path)


@pytest.mark.parametrize('saved', [{}, {'language': 'en'}, {'output_root': OUT, 'appearance': 'dark'}])
def test_settings_that_name_no_look_keep_monitors(path, saved):
    """Saved by a version that had no choice of looks: an update must not change how the app looks."""
    path.write_text(json.dumps(saved), 'utf-8')
    old = settings.Settings(path)
    assert old.get(looks.SETTING) == looks.MONITORS and old.problem is None
    old.set('animations', False)
    assert old.flush()
    assert look_of(path) == looks.MONITORS


@pytest.mark.parametrize('key', looks.KEYS)
def test_a_saved_look_is_kept(path, key):
    path.write_text(json.dumps({looks.SETTING: key}), 'utf-8')
    assert look_of(path) == key


@pytest.mark.parametrize('value', [None, 5, True, 'no such look'])
def test_a_look_that_cannot_be_used_is_monitors(path, value):
    path.write_text(json.dumps({looks.SETTING: value}), 'utf-8')
    assert looks.usable(look_of(path)) == looks.MONITORS


@pytest.mark.parametrize('content, expected', [
    (b'', looks.MONITORS), (b'\0' * 200, looks.MONITORS), (b'[1, 2]', looks.MONITORS), (b'{"look": "nothing", ', looks.MONITORS),
    (b'{"look": "monochrome", "language": ', looks.MONOCHROME), (b'{\n  "look": "monitors",\n  "x"', looks.MONITORS)])
def test_a_damaged_file_does_not_make_the_app_new(path, content, expected):
    """The look is kept when it can still be read; it is never the one for new installations."""
    path.write_bytes(content)
    damaged = settings.Settings(path)
    assert damaged.problem[0] == 'damaged' and damaged.get(looks.SETTING) == expected
    assert not path.exists() and look_of(path) == expected              # closed before anything was saved
    damaged.set('language', 'en')
    assert damaged.flush()
    assert look_of(path) == expected


def test_a_file_that_cannot_be_read_now_does_not_make_the_app_new(path, monkeypatch):
    path.write_text(json.dumps({looks.SETTING: looks.MONITORS}), 'utf-8')
    before = path.read_bytes()

    def refuse(_path):
        raise PermissionError('in use')
    with monkeypatch.context() as busy:
        busy.setattr(settings.Path, 'read_bytes', refuse)
        store = settings.Settings(path)
    assert store.problem[0] == 'unreadable' and store.get(looks.SETTING) == looks.MONITORS
    store.set('language', 'en')
    store.flush()
    assert path.read_bytes() == before
