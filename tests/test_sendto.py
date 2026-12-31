""""Send to ▸" in the lists' right-click menus (core/sendto.py)."""
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QMenu, QWidget

from app import registry
from app.window import MainWindow
from conftest import make_clip
from core import sendto, texts
from core.bus import Bus, busy_note
from core.toolkit import ToolSpec
from tests.pages import need, using

SPECS = [loaded.spec for loaded in registry.discover()]
TAKERS = [spec for spec in SPECS if 'video' in spec.accepts]


def words(menu):
    return [action.text() for action in menu.actions()]


def bus_with_pages() -> Bus:
    bus = Bus()
    bus.tools = [ToolSpec(id=name, title=title, order=10, widget='', accepts=accepts) for name, title, accepts in (
        ('convert', 'Convert', ('video',)), ('gifs', 'GIFs & frames', ('video',)), ('images', 'Images', ('image',)),
        ('size', 'Size', ()))]
    return bus


@pytest.mark.gui
def test_the_menu_names_the_other_pages_that_take_this_kind_of_file(qtbot, in_language):
    parent = QWidget()
    qtbot.addWidget(parent)
    menu, bus, chosen = QMenu(parent), bus_with_pages(), []
    submenu = sendto.add_send_menu(menu, bus, 'trim', chosen.append)
    assert words(menu) == [texts.SEND_TO]
    assert words(submenu) == ['Convert', 'GIFs && frames']               # Qt shows "&&" as "&"
    submenu.actions()[1].trigger()
    assert chosen == ['gifs']
    assert words(sendto.add_send_menu(QMenu(parent), bus, 'convert', chosen.append)) == ['GIFs && frames']      # not itself
    assert words(sendto.add_send_menu(QMenu(parent), bus, 'trim', chosen.append, kind='image')) == ['Images']
    assert not sendto.add_send_menu(QMenu(parent), bus, 'trim', chosen.append, enabled=False).isEnabled()
    bus.offers = lambda target: target == 'convert'                      # the other one did not load
    assert words(sendto.add_send_menu(QMenu(parent), bus, 'trim', chosen.append)) == ['Convert']
    alone = QMenu(parent)
    assert sendto.add_send_menu(alone, bus, 'convert', chosen.append) is None and words(alone) == []


def test_what_was_sent_is_said(tmp_path):
    clip, gone = tmp_path / 'a.mp4', tmp_path / 'gone.mp4'
    clip.write_bytes(b'x')
    bus, taken = bus_with_pages(), []
    bus.receiver = lambda target, paths: taken.append((target, paths))
    assert sendto.send_files(bus, 'convert', [clip]) == 'Sent 1 file to Convert.'
    assert sendto.send_files(bus, 'gifs', [clip, gone], note='One part was left out.') == (
        'Sent 1 file to GIFs & frames. gone.mp4 could not be found (moved or deleted). One part was left out.')
    assert taken == [('convert', [str(clip)]), ('gifs', [str(clip)])]
    assert sendto.send_files(bus, 'gifs', [gone]) == 'gone.mp4 could not be found (moved or deleted).'
    assert sendto.send_files(bus, 'gifs', []) == texts.SEND_NOTHING and len(taken) == 2
    bus.receiver = lambda target, paths: busy_note('Convert')
    assert sendto.send_files(bus, 'convert', [clip], note='One part was left out.') == busy_note('Convert')


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    return win


@pytest.mark.gui
def test_a_page_that_did_not_load_is_not_offered(window):
    name = TAKERS[-1].id
    assert window.bus.offers(name) and not window.bus.offers('nothing')
    window.tool_widgets[name] = QWidget()                               # what stands in for a page that failed
    assert not window.bus.offers(name)
    window._waiting[name] = (None, None)                                # not built yet: offered, and not built by asking
    assert window.bus.offers(name)
    del window._waiting[name]


def right_click(page, row) -> dict:
    """The right-click menu of a row of Convert, as {entry of "Send to": its action}."""
    menu = page._menu([row], page.rect().center())
    submenu = next((action.menu() for action in menu.actions() if action.text() == texts.SEND_TO), None)
    menu.close()
    return {action.text().replace('&&', '&'): action for action in (submenu.actions() if submenu else [])}


@using('convert', 'trim')
@pytest.mark.gui
def test_a_video_goes_from_convert_to_trim_and_a_refusal_is_said_where_it_was_sent_from(qtbot, window, tmp_path, monkeypatch):
    convert, trim = window.tool_widgets['convert'], window.tool_widgets['trim']
    clip = make_clip(tmp_path / 'beach.mp4', seconds=1)
    convert.accept_files([str(clip)])
    qtbot.waitUntil(lambda: not window.jobs.active() and not convert._reading and len(convert.rows) == 1, timeout=20000)
    row, = convert.rows.values()
    entries = right_click(convert, row)
    assert list(entries) == [spec.title for spec in TAKERS if spec.id != 'convert']
    entries['Trim'].trigger()
    assert window.stack.currentWidget() is trim
    qtbot.waitUntil(lambda: trim.keyframes is not None and not window.jobs.active(), timeout=20000)
    assert trim.clip.path == clip and window.bottom_bar.currentMessage() == 'Sent 1 file to Trim.'

    window.show_tool('convert')
    monkeypatch.setattr(trim, 'job', SimpleNamespace(active=True, token=SimpleNamespace(cancelled=False)))      # it is saving
    right_click(convert, row)['Trim'].trigger()
    assert window.bottom_bar.currentMessage() == busy_note('Trim')
    assert window.stack.currentWidget() is convert                      # no switch to a page that took nothing


@using('trim')
@pytest.mark.gui
def test_a_video_that_was_not_opened_after_all_does_not_count_as_sent(qtbot, window, tmp_path, monkeypatch):
    """Trim asks before it forgets marked parts. After "Cancel" the open video stays, and nobody says it was sent."""
    logic, ui = need('trim.logic'), need('trim.ui')
    trim = window.tool_widgets['trim']
    first, second = (make_clip(tmp_path / name, seconds=1) for name in ('first.mp4', 'second.mp4'))
    trim.accept_files([str(first)])
    qtbot.waitUntil(lambda: trim.clip is not None, timeout=20000)
    trim.parts.all = [logic.Part(0, 0.5)]
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: False)
    said = sendto.send_files(window.bus, 'trim', [second])
    assert trim.clip.path == first
    assert said and said != texts.SEND_SENT.format(count=1, tool='Trim')
    trim.parts.all = []
