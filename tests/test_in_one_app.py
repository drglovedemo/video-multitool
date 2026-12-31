"""The app's own place, the order of the tabs, the one volume and Explorer's menu together: what each of them alone cannot show."""
from __future__ import annotations

import json
from collections import Counter

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QApplication

from app import handover, launch, pageorder, rightclick
from app.moving import entries, mover, note, place
from app.window import MINIMUM_SIZE, MainWindow
from core import __version__, media, programs, settings, system, volume
from core.settings import TAB_ORDER
from tests.pages import using
from tests.tab_hand import Hand
from tests.test_moving import make_app, there, tried  # noqa: F401 (a fixture)
from tests.test_moving_window import closes, options_of, running, window_with  # noqa: F401 (fixtures)
from tests.test_setup import cut_off, empty_path, windows_recipes  # noqa: F401

pytestmark = pytest.mark.gui
windows = pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')


def ids(window) -> list[str]:
    return [window._places[number].id for number in window.tabs.line]


def turned(window) -> dict:
    """The order with the last tab first."""
    line = ids(window)
    order = pageorder.arranged(window._places, [line[-1], *line[:-1]])
    return pageorder.to_save(window._places, order)


@pytest.fixture
def window(qtbot, app_look):
    made = MainWindow()
    qtbot.addWidget(made)
    made.resize(*MINIMUM_SIZE)
    made.show()
    qtbot.waitExposed(made)
    return made


@windows
def test_setup_restarts_from_programs_and_order_volume_and_menu_are_kept(qtbot, running, closes, empty_path, windows_recipes, isolated_settings):  # noqa: F811
    before, _setup, step = options_of(qtbot)
    before.settings.set(TAB_ORDER, turned(before))
    line = ids(before)
    volume.of(before.ctx).set_volume(35)                        # a moment ago: not saved yet
    step.switches['right_click'].click()
    step.go_on.click()
    qtbot.waitUntil(lambda: bool(closes), timeout=20000)
    saved = json.loads(isolated_settings.path.read_bytes())     # what the new copy will read
    assert saved[TAB_ORDER]['bar'] == line and saved['player']['volume'] == 35
    # the new copy
    moves = before.settings_page.mover
    (note.write(note.Note(note.STARTING, str(running.copy.folder), str(there().folder), version=__version__, then=moves.then)))
    moves.ready.work.joinpath('new', there().folder.name).rename(there().folder)
    running(place.programs_folder() / there().folder.name)
    settings.reset()
    after = window_with(qtbot, *programs.NEEDED)
    after.offer_setup_when_checked()
    after.settings_page.mover.startup()
    qtbot.waitUntil(lambda: note.read() is None, timeout=20000)
    assert ids(after) == line and volume.of(after.ctx).volume == 35 and after.settings_page.setup_window.programs_step.isVisible()
    assert rightclick.states()['queue'] == 'on'


@windows
@pytest.mark.parametrize('count', [2, 5])
def test_every_entry_in_explorers_menu_leads_to_the_new_place(stand_ins, monkeypatch, fake_run_registry, isolated_settings, count):
    """On their own (2) and in the submenu (5), in an order of the person's own."""
    old = make_app(stand_ins / 'Downloads' / 'A & b ñ' / 'Video Multitool')

    def as_copy(copy):
        monkeypatch.setattr(launch, 'packaged', lambda: True)
        monkeypatch.setattr(launch, 'program', lambda: (copy.program, None))
        monkeypatch.setattr('app.fileassoc.windows_paths', lambda: (copy.program, None, copy.program))
        monkeypatch.setattr(rightclick, 'windows_paths', lambda: (copy.program, None, copy.program))
    as_copy(old)
    pages = [entry.id for entry in rightclick.entries()]
    isolated_settings.set(TAB_ORDER, {'bar': [page for page in reversed(pages) if page != 'queue'], 'extras': []})
    chosen = [entry.id for entry in rightclick.entries()][:count]
    assert chosen[0] == 'queue' and chosen[1] == pages[-1]                  # the person's own order
    for entry in chosen:
        rightclick.turn_on(entry=entry)
    new = make_app(there().folder)
    as_copy(new)
    assert rightclick.state() == 'moved'
    assert entries.follow(str(old.program)) == ['right click']
    assert [entry for entry, state in rightclick.states().items() if state == 'on'] == chosen and rightclick.state() == 'on'
    commands = {value for (key, name), value in fake_run_registry.values.items() if key.endswith('\\command')}
    assert len(commands) == count and not any(str(old.program) in str(value) for value in fake_run_registry.values.values())
    from tests.test_together import as_windows_reads_it
    film = stand_ins / 'año & 1.mp4'
    film.write_bytes(b'x')
    seen = set()
    for command in commands:
        program, *asked = as_windows_reads_it(command.replace('%1', str(film)))
        assert program == str(new.program) and handover.files_in(asked) == [str(film)]
        seen.add('queue' if handover.QUEUE in asked else handover.page_in(asked))
    assert seen == set(chosen)


def test_no_key_means_two_things_on_any_page(qtbot, window):
    """The keys of the bar, of each page, and of the volume: two for one key, and Qt does neither."""
    window.settings.set(TAB_ORDER, turned(window))
    pages = {window._places[number].id: window.stack.widget(number) for number in range(len(window._places))}
    everywhere = [key for key in window.findChildren(QShortcut) if not any(page is key.parent() or page.isAncestorOf(_widget(key)) for page in pages.values())
                  and not window.settings_page.isAncestorOf(_widget(key)) and not window.drawer.isAncestorOf(_widget(key))]
    for name, page in pages.items():
        window.show_tool(name)
        QApplication.processEvents()
        own = [key for key in page.findChildren(QShortcut) if key.context() != Qt.ShortcutContext.WidgetShortcut and key.isEnabled()]
        heard = Counter(key.key().toString() for key in own + [key for key in everywhere if key.isEnabled()]
                        if key.context() != Qt.ShortcutContext.WidgetWithChildrenShortcut or key.parent() in (page, window))
        assert not {key: count for key, count in heard.items() if count > 1}, name


def _widget(key: QShortcut):
    from PySide6.QtWidgets import QWidget
    parent = key.parent()
    while parent is not None and not isinstance(parent, QWidget):
        parent = parent.parent()
    return parent


@using('trim')
def test_a_video_goes_on_playing_while_its_tab_is_pulled(qtbot, window, sources):
    window.resize(1440, 700)
    window.bus.send('trim', [str(sources / 'clip.mp4')])
    page = window.tool_widget('trim')
    qtbot.waitUntil(lambda: page.clip is not None, timeout=15000)
    page.player.play()
    assert page.player.playing
    number = [spot.id for spot in window._places].index('trim')
    before, clip = ids(window), page.clip
    hand = Hand(window.tabs)
    hand.press(window.tabs.pages[number].button)
    hand.by(60)
    hand.to(window.tabs.pages[window.tabs.line[-1]].button.x() + 10)
    playing = page.player.playing
    hand.let_go()
    assert ids(window) != before and ids(window).index('trim') > before.index('trim')
    assert (playing or page.player.position > 0) and page.clip is clip and window.current_id() == 'trim' and page.isVisible()


@using('trim')
def test_the_smallest_window_has_room_for_the_volume_and_more(qtbot, in_language, app_look, sources):
    settings.current().set(TAB_ORDER, None)
    window = MainWindow()
    qtbot.addWidget(window)
    window.settings.set(TAB_ORDER, turned(window))
    window.resize(*MINIMUM_SIZE)
    window.show()
    window.bus.send('trim', [str(sources / 'clip.mp4')])
    page = window.tool_widget('trim')
    qtbot.waitUntil(lambda: page.clip is not None, timeout=15000)
    qtbot.wait(50)
    assert window.size().toTuple() == MINIMUM_SIZE and cut_off(page) == []
    assert page.volume.isVisible() and page.rect().contains(page.volume.mapTo(page, QPoint(page.volume.width() - 1, 1)))
    assert media.kind_of(sources / 'clip.mp4') == 'video'


@windows
def test_the_options_step_fits_with_every_row(qtbot, running, in_language, app_look, empty_path, windows_recipes, monkeypatch):  # noqa: F811
    from app import tray
    monkeypatch.setattr(tray, 'available', lambda: True)
    _window, setup, step = options_of(qtbot)
    assert mover.setup_waits() is None and len(step.switches) == 7
    assert cut_off(setup) == [] and setup.height() <= 600
