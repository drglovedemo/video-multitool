"""The queue's own file, the old list that moves into it, the empty start, playlists saved and opened again, and the folders opened lately."""
import json
import os
from pathlib import Path

import pytest

from core import playlist, settings
from core.safety import current_guard
from tools.player import incoming, logic, remember, texts

from .helpers import add, kept_list, new_page, page, ready, videos  # noqa: F401

OLD = [['/v/a.mp4', 2.0], ['/v/b.mp4', None]]


@pytest.fixture
def store(tmp_path):
    made = settings.Settings(tmp_path / 'settings.json')
    yield made
    made.flush()


def listed(tmp_path, log=lambda _text: None):
    return remember.ListFile(tmp_path / remember.NAME, log)


def written(file, qtbot):
    qtbot.waitUntil(lambda: file.path.is_file() and file._written == file._asked, timeout=5000)
    return json.loads(file.path.read_text('utf-8'))


# ----- the file -----

def test_the_old_list_moves_over_once(tmp_path, store, qtbot):
    store.update_section('player', queue=OLD, current=1, volume=40)
    file = listed(tmp_path)
    assert file.load(store) == {'queue': OLD, 'current': 1}
    assert written(file, qtbot) == {'version': 1, 'current': 1, 'files': OLD}
    qtbot.waitUntil(lambda: store.section('player')['queue'] == [], timeout=5000)
    assert store.section('player')['volume'] == 40
    file.save({'queue': [], 'current': -1}, wait=True)
    assert listed(tmp_path).load(store) == {'queue': [], 'current': -1}          # an emptied queue stays empty


def test_the_old_list_stays_until_the_new_file_is_safe(tmp_path, store, monkeypatch, qtbot):
    store.update_section('player', queue=OLD, current=0)
    said = []

    def full(*_):
        raise OSError(28, 'No space left on device')
    monkeypatch.setattr(remember.os, 'replace', full)
    assert listed(tmp_path, said.append).load(store)['queue'] == OLD
    qtbot.waitUntil(lambda: bool(said), timeout=5000)
    assert store.section('player')['queue'] == OLD and not (tmp_path / remember.NAME).exists() and '/v/' not in said[0]


def test_power_lost_between_the_two_steps(tmp_path, store):
    """The new file was written, the old list is still there: the newer one counts."""
    listed(tmp_path).save({'queue': OLD[:1], 'current': 0}, wait=True)
    store.update_section('player', queue=OLD, current=1)
    assert listed(tmp_path).load(store) == {'queue': OLD[:1], 'current': 0}
    assert store.section('player')['queue'] == []


@pytest.mark.parametrize('damage', [b'', b'{"version": 1, "files": [["/v/a.mp4"', b'\xff\xfe\x00', b'[]', b'{"version": 9, "files": []}', b'null'])
@pytest.mark.parametrize('old', [OLD, []], ids=['old list there', 'none'])
def test_a_damaged_file_is_kept_aside_and_the_old_list_counts(tmp_path, store, qtbot, damage, old):
    store.update_section('player', queue=old, current=0 if old else -1)
    (tmp_path / remember.NAME).write_bytes(damage)
    file = listed(tmp_path)
    assert (file.load(store).get('queue') or []) == old
    aside, = tmp_path.glob('player-list.broken-*.json')
    assert aside.read_bytes() == damage
    file.save({'queue': OLD, 'current': 0}, wait=True)
    assert listed(tmp_path).load(store)['queue'] == OLD


def test_a_file_that_cannot_be_read_now_is_not_written_over(tmp_path, store, monkeypatch):
    listed(tmp_path).save({'queue': OLD, 'current': 0}, wait=True)
    monkeypatch.setattr(remember, 'AGAIN_S', 0)

    def locked(_path):
        raise PermissionError(13, 'in use')
    monkeypatch.setattr(remember.Path, 'read_bytes', locked)
    file = listed(tmp_path)
    assert file.load(store) == {}
    file.save({'queue': [], 'current': -1}, wait=True)
    monkeypatch.undo()
    assert listed(tmp_path).load(store)['queue'] == OLD


def test_only_the_newest_list_is_written(tmp_path):
    file = listed(tmp_path)
    file._asked = 2
    file._write({'queue': OLD, 'current': 1}, 2, None)
    file._write({'queue': [], 'current': -1}, 1, None)          # a slower thread comes late
    assert json.loads(file.path.read_text('utf-8'))['files'] == OLD


# ----- the start -----

def test_the_queue_is_not_in_the_settings_any_more(new_page, qtbot, videos, ctx):            # noqa: F811
    ctx.settings.update_section('player', queue=[[str(path.resolve()), None] for path in videos], current=1)
    first = new_page()
    ready(first, qtbot)
    assert first.session.current.name == 'b.mp4' and len(first.session.queue) == 3
    first.shutdown()
    assert ctx.settings.section('player')['queue'] == []
    assert [Path(line[0]).name for line in kept_list(first)['files']] == ['a.mp4', 'b.mp4', 'c.mp4'] and kept_list(first)['current'] == 1
    again = new_page()
    ready(again, qtbot)
    assert [entry.name for entry in again.session.queue.entries] == ['a.mp4', 'b.mp4', 'c.mp4'] and again.session.current.name == 'b.mp4'


@pytest.mark.parametrize('switch', ['of the player', 'of the app'])
def test_with_reopening_switched_off_the_app_starts_empty(new_page, qtbot, videos, ctx, switch):            # noqa: F811
    def set_to(on: bool):
        ctx.settings.update_section('player', reopen_list=on) if switch == 'of the player' else ctx.settings.set('reopen_list', on)
    first = new_page()
    add(first, qtbot, videos)
    first.shutdown()
    set_to(False)
    again = new_page()
    assert len(again.session.queue) == 0 and again.session.current is None and again.stack.currentIndex() == 0
    again.shutdown()
    assert len(kept_list(again)['files']) == 3
    set_to(True)
    third = new_page()
    assert len(third.session.queue) == 3


# ----- playlists -----

def test_a_saved_queue_opens_again_in_the_same_order(page, qtbot, videos, ctx):            # noqa: F811
    said = []
    page.ctx.bus.message.connect(said.append)
    add(page, qtbot, videos)
    qtbot.waitUntil(lambda: page.session.times.complete, timeout=10000)
    page.session.move(page.session.queue.entries[:1], 3)
    page.queue.keep_list.trigger()
    assert page.queue.name.text() == 'videos'
    page.queue.name.setText('My: evening')
    page.queue._keep_list()
    assert page.queue.naming.isHidden()
    qtbot.waitUntil(lambda: any('My_ evening.m3u8' in line for line in said), timeout=10000)
    file = Path(ctx.guard().root) / 'Playlists' / 'My_ evening.m3u8'
    text = file.read_text('utf-8')
    assert text.startswith('#EXTM3U\n#EXTINF:2,b\n') and text.count('\n') == 7
    page.session.clear()
    page.accept_files([file])
    qtbot.waitUntil(lambda: len(page.session.queue) == 3, timeout=10000)
    assert [entry.name for entry in page.session.queue.entries] == ['b.mp4', 'c.mp4', 'a.mp4']
    ready(page, qtbot)


def test_a_playlist_never_replaces_another(ctx, tmp_path):
    guard = current_guard()
    first, second = (playlist.save(guard, 'Playlists', 'Songs.m3u8', [(tmp_path / 'a.mp4', 'A', 3.4)]) for _ in range(2))
    assert first.name == 'Songs.m3u8' and second.name == 'Songs (1).m3u8' and guard.is_own(second)
    assert playlist.save(guard, 'Playlists', ' ... ', []).stem == 'Playlists'


def test_only_the_apps_own_playlist_may_name_other_computers(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(playlist.Path, 'is_file', lambda path: asked.append(str(path)) or True)
    file = tmp_path / 'x.m3u8'
    far = '\\\\nas\\films\\y.mp4' if os.name == 'nt' else '//nas/films/y.mp4'
    file.write_text(playlist.text_of([(far, '', None)]), 'utf-8')
    assert incoming.playlist(file).elsewhere == 1 and asked == []
    assert incoming.playlist(file, trusted=True).files == [Path(far)] and len(asked) == 1


def test_a_playlist_somebody_changed_is_not_the_apps_own_any_more(page, tmp_path):            # noqa: F811
    file = playlist.save(page.ctx.guard(), 'Playlists', 'x', [(tmp_path / 'a.mp4', '', None)])
    assert page.session._own_playlist(file)
    file.write_text('//other/share/a.mp4\n')
    assert not page.session._own_playlist(file) and not page.session._own_playlist(tmp_path / 'foreign.m3u8')


@pytest.mark.parametrize('name', ['plain.mp4', 'Canción, día 1.mp4', '#1 hit.mp4', 'a%20b.mp4', 'x\ud83d.mp4'])
def test_every_name_comes_back(tmp_path, name):
    there = tmp_path / name
    there.write_bytes(b'x')
    file = tmp_path / 'x.m3u8'
    file.write_bytes(playlist.text_of([(there, 'Title\nof two lines', 2)]).encode('utf-8'))
    found = playlist.read(file, trusted=True)
    assert found.files == [there] and not found.missing and not found.elsewhere


def test_playlists_in_other_letters_are_read(tmp_path):
    (tmp_path / 'día.mp4').write_bytes(b'x')
    for coding in ('utf-8', 'utf-8-sig', 'cp1252', 'utf-16'):
        file = tmp_path / f'{coding}.m3u'
        file.write_bytes('#EXTM3U\ndía.mp4\n'.encode(coding))
        assert [path.name for path in playlist.read(file).files] == ['día.mp4'], coding


# ----- folders opened lately -----

def test_folders_opened_lately_are_in_the_menu(page, qtbot, tmp_path):            # noqa: F811
    made = []
    for number in range(7):
        folder = tmp_path / str(number % 6) / ('Films' if number < 2 else f'Films {number}')
        folder.mkdir(parents=True, exist_ok=True)
        made.append(folder)
    for folder in (*made, made[1]):
        page.session.add([folder])
        qtbot.waitUntil(lambda folder=folder: page.session.folders[:1] == [str(folder)] and not page.ctx.jobs.active(), timeout=5000)
    assert [Path(folder).name for folder in page.session.folders] == ['Films', 'Films 6', 'Films 5', 'Films 4', 'Films 3']
    page.session.folders[1] = str(made[0])
    page.queue.fill_folders()
    page.queue.fill_folders()                               # opened twice: they are there once
    actions = page.queue.add.menu.actions()
    assert [action.text() for action in actions[:2]] == [texts.CHOOSE_FILES, texts.CHOOSE_FOLDER] and len(actions) == 3 + 5
    assert [action.text() for action in actions[3:5]] == ['Films (1)', 'Films (0)'] and actions[3].toolTip() == str(made[1])
    assert page.ctx.settings.section('player')['folders'][0] == str(made[1])


def test_a_folder_that_is_gone_leaves_the_menu(page, qtbot, tmp_path):            # noqa: F811
    said = []
    page.ctx.bus.message.connect(said.append)
    page.session.folders = [str(tmp_path / 'away'), str(tmp_path)]
    page.queue.fill_folders()
    page.queue.add.menu.actions()[3].trigger()
    qtbot.waitUntil(lambda: bool(said), timeout=5000)
    assert said == [texts.FOLDER_GONE.format(name='away')] and page.session.folders == [str(tmp_path)]


def test_the_settings_of_folders_somebody_edited():
    assert logic.folders_of(None) == logic.folders_of('x') == [] and logic.folders_of([1, '', 'a', *'bcdefg']) == list('abcde')
