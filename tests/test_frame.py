"""What the window's own parts do when something changes: it is seen on its way, and it is there at once with animations off."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QMimeData, QPoint, QRect, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent, QImage
from PySide6.QtTest import QTest

from app import window_texts
from app.window import MainWindow
from conftest import make_clip
from core import motion, moves, theme
from core.jobs import RUNNING, Job
from tests.pages import using

pytestmark = pytest.mark.gui
RUNS: list = []             # the jobs of the window that is tested


@pytest.fixture(params=['on', 'off'])
def moving(request, monkeypatch):
    monkeypatch.setenv(motion.ENV, request.param)
    return request.param == 'on'


@pytest.fixture
def window(qtbot, moving, app_look):
    window = MainWindow()
    window.resize(1100, 720)
    qtbot.addWidget(window)
    window.show()
    RUNS[:] = [window.jobs]
    calm(qtbot)
    qtbot.waitUntil(lambda: bool(window.bottom_bar.message()), timeout=15000)         # "Ready"
    calm(qtbot)
    yield window
    RUNS.clear()
    for page in window.tool_widgets.values():
        page.can_close = lambda: True
    window.close()


def calm(qtbot):
    QTest.qWait(20)
    qtbot.waitUntil(lambda: not RUNS or not RUNS[0].active(), timeout=15000)            # (Settings looks at the programs)
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=8000)


def colours(widget, step=3) -> bytes:
    window = widget.window()                # (the picture of a part alone lacks the ground below it)
    place = QRect(widget.mapTo(window, QPoint(0, 0)), widget.size())
    image = window.grab(place).toImage().convertToFormat(QImage.Format.Format_RGB888)
    return b''.join(bytes(image.constScanLine(y))[:image.width() * 3] for y in range(0, image.height(), step))


def apart(one: bytes, other: bytes) -> int:
    return sum(abs(a - b) for a, b in zip(one, other))


def height_of(part: bytes, picture: bytes, line: int) -> int:
    """Where in the picture a part of it stands now, in its lines from the top."""
    count = (len(picture) - len(part)) // line + 1
    return min(range(count), key=lambda top: apart(part[::16], picture[top * line:top * line + len(part)][::16]))


def goes_softly(qtbot, area, change, moving: bool, sheet_of=None, below=None):
    """``change()`` first shows what was there, then something between, and ends as it is without animations. ``below``: a widget that
    moves up or down on the way. Its place is looked at then: lines of words over other lines of words say nothing by their colours."""
    step = 1 if below is not None else 3
    before = colours(area, step)
    change()
    sheet = moves._sheets.get(id(sheet_of or area))
    if not moving:
        assert sheet is None
        return
    first = colours(area, step)
    sheet.go()
    move = motion.running(sheet, 'change')
    move.setCurrentTime(move.duration() * 0.2)
    between = colours(area, step)
    calm(qtbot)
    after = colours(area, step)
    whole = apart(before, after)
    assert apart(before, first) <= whole / 50        # nothing jumps at once (a scroll bar has its new length already)
    assert whole and apart(before, between) and apart(between, after)
    if below is None:
        assert apart(before, between) < whole and apart(between, after) < whole
    else:
        line = area.width() * 3
        top = below.mapTo(area, QPoint(0, 0)).y()
        part = after[top * line:(top + below.height()) * line]
        start, way = height_of(part, before, line), height_of(part, between, line)
        assert min(start, top) + 10 < way < max(start, top) - 10


def test_jobs_and_log_go_over_into_each_other(window, qtbot, moving):
    window.toggle_drawer()
    calm(qtbot)
    tabs = window.drawer.tabs
    for index in (1, 0):
        goes_softly(qtbot, tabs, lambda: tabs.setCurrentIndex(index), moving)
        assert tabs.currentIndex() == index
        assert window.drawer.copy_log.isVisible() == (index == 1)


@using('trim')
def test_activity_takes_only_what_the_page_can_spare(window, qtbot, tmp_path):
    """The line between them counts too, or the page gets a scroll bar for its few pixels."""
    window.show_tool('trim')
    page = window.tool_widgets['trim']
    page.accept_files([make_clip(tmp_path / 'clip.mp4')])
    qtbot.waitUntil(lambda: page.player.frame is not None, timeout=20000)
    calm(qtbot)
    needed, line = window.stack.currentWidget().minimumSizeHint().height(), window.split.handleWidth()
    window.resize(window.width(), window.height() - window.split.height() + needed + line + 180)
    calm(qtbot)
    window.toggle_drawer()
    calm(qtbot)
    assert line > 0 and window.split.sizes() == [needed, 180]


def test_the_words_at_the_bottom_go_over_and_news_of_the_same_job_are_there_at_once(window, qtbot, moving, monkeypatch):
    bar = window.bottom_bar
    goes_softly(qtbot, bar, lambda: bar.show_message('Something else to read'), moving)
    job = Job('Trim x', 'tests', lambda job: None)
    job.state = RUNNING
    active = [job]
    monkeypatch.setattr(bar.manager, 'active', lambda: active)
    monkeypatch.setitem(globals(), 'RUNS', [])
    job.progress = 20
    bar.refresh()
    calm(qtbot)
    assert bar.progress.isVisible() and bar.progress.value() == 20
    job.progress = 40
    bar.refresh()
    assert id(bar) not in moves._sheets and bar.progress.value() == 40 and '40' in bar.text.text()
    job.ask_before_close = False                    # a short look at a file fills no line
    bar.refresh()
    calm(qtbot)
    assert not bar.progress.isVisible()
    active.clear()
    bar.refresh()
    calm(qtbot)
    assert not bar.progress.isVisible()


@pytest.mark.parametrize('app_look', ['monitors', 'monochrome'], indirect=True)
def test_a_fold_in_settings_opens_and_closes_as_one_movement(window, qtbot, moving, app_look):
    window.show_tool('settings')
    calm(qtbot)
    page = window.settings_page
    row, area = page.programs_row, page.scroll
    height = area.widget().height()
    goes_softly(qtbot, area, lambda: row.set_open(True), moving, below=page.language)
    calm(qtbot)
    assert row.is_open() and row.body.isVisible() and area.widget().height() > height
    goes_softly(qtbot, area, lambda: row.set_open(False), moving, below=page.language)
    calm(qtbot)
    assert not row.is_open() and not row.body.isVisible() and area.widget().height() == height


def test_a_fold_turns_round_half_way(window, qtbot, moving):
    window.show_tool('settings')
    calm(qtbot)
    row = window.settings_page.programs_row
    row.set_open(True)
    QTest.qWait(60)
    row.set_open(False)
    calm(qtbot)
    assert not row.is_open() and not row.body.isVisible()


def test_the_version_stands_last_in_settings(window, qtbot):
    page = window.settings_page
    window.show_tool('settings')
    calm(qtbot)
    boxes = [page.updates_box, page.test_row if hasattr(page, 'test_row') else page.programs_row]
    lower = [box.mapTo(page.scroll.widget(), QPoint(0, 0)).y() for box in boxes]
    assert lower[0] > lower[1]
    page.show_updates()
    calm(qtbot)
    place = page.updates_box.mapTo(page.scroll.viewport(), QPoint(0, 0)).y()
    assert 0 <= place < page.scroll.viewport().height()


# ----- files held over the window -----
def data(*paths) -> QMimeData:
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
    return mime


def hold(window, mime):
    event = QDragEnterEvent(QPoint(50, 50), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton,
                            Qt.KeyboardModifier.NoModifier)
    window.dragEnterEvent(event)
    return event


@pytest.fixture
def video(tmp_path):
    file = tmp_path / 'clip.mp4'
    file.write_bytes(b'x')
    return file


@using('trim')
@pytest.mark.parametrize('app_look', ['monitors', 'monochrome'], indirect=True)
def test_files_held_over_the_window_show_where_they_go(window, qtbot, video, app_look):
    said = window.bottom_bar.text.text()
    frame = window.drop_frame
    assert not frame.isVisible()
    window.show_tool('trim')
    calm(qtbot)
    plain = colours(window.page_area)
    mime = data(video)
    assert hold(window, mime).isAccepted()
    calm(qtbot)
    title = next(spec.title for spec in window.bus.tools if spec.id == 'trim')
    assert window.bottom_bar.text.text() == window_texts.LET_GO.format(page=title)
    assert frame.isVisible() and frame.geometry() == window.page_area.rect()
    assert frame.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert colours(window.page_area) != plain
    window.dragLeaveEvent(QDragLeaveEvent())
    calm(qtbot)
    assert not frame.isVisible() and colours(window.page_area) == plain
    assert window.bottom_bar.text.text() == said


@using('trim', 'subtitles')
@pytest.mark.parametrize('name, page, known', [('notes.txt', 'trim', False), ('beach.dav', 'trim', False), ('beach.srt', 'subtitles', True),
                                               ('', 'trim', True)])
def test_a_file_of_an_unknown_kind_is_not_promised_to_open(window, tmp_path, name, page, known):
    if name:
        (tmp_path / name).write_text('x')
    window.show_tool(page)
    title = next(spec.title for spec in window.bus.tools if spec.id == page)
    hold(window, data(tmp_path / name))
    assert window.bottom_bar.text.text() == (window_texts.LET_GO if known else window_texts.LET_GO_TO_TRY).format(page=title)


def test_the_page_named_is_the_page_that_gets_them(window, qtbot, video, monkeypatch):
    taken = []
    monkeypatch.setattr(window, 'take_files', lambda paths, *rest, **more: taken.append(window.taker(paths)))
    window.show_tool('settings')
    calm(qtbot)
    mime = data(video)
    hold(window, mime)
    target = window.taker([str(video)])
    assert next(spec.title for spec in window.bus.tools if spec.id == target) in window.bottom_bar.text.text()
    drop = QDropEvent(QPoint(50, 50).toPointF(), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    window.dropEvent(drop)
    calm(qtbot)
    assert taken == [target] and not window.drop_frame.isVisible()
    assert window_texts.LET_GO.format(page='') not in window.bottom_bar.text.text()


def test_files_no_page_takes_are_said_so_before_they_are_let_go(window, qtbot, monkeypatch, video):
    monkeypatch.setattr(window, 'taker', lambda paths: None)
    mime = data(video)
    hold(window, mime)
    calm(qtbot)
    bar = window.bottom_bar
    assert bar.text.text() == window_texts.NO_PAGE_TAKES and bar.sign.isVisible() and not window.drop_frame.isVisible()
    window.dragLeaveEvent(QDragLeaveEvent())
    calm(qtbot)
    assert bar.text.text() != window_texts.NO_PAGE_TAKES and not bar.sign.isVisible()


# ----- other colours, and a page opened while Activity slides -----
def test_light_and_dark_go_over_into_each_other(window, qtbot, moving):
    mode = theme.current()
    goes_softly(qtbot, window, lambda: theme.apply('light' if mode == 'dark' else 'dark'), moving)
    assert theme.current() != mode
    theme.apply(mode)
    calm(qtbot)


@using('trim')
@pytest.mark.parametrize('opens', [True, False], ids=['opens', 'closes'])
def test_a_page_opened_while_activity_slides_comes_along(window, qtbot, moving, opens):
    if not opens:
        window.toggle_drawer()
        calm(qtbot)
    window.toggle_drawer()
    sheet = moves._sheets.get(id(window.middle))
    if moving:
        sheet.go()
        motion.running(sheet, 'change').setCurrentTime(80)
        seen = colours(window.middle)
    window.show_tool('trim')
    if moving:
        assert list(moves._sheets.values()) == [sheet]                  # one movement, from what was seen
        assert apart(colours(window.middle), seen) < apart(seen, bytes(len(seen))) / 100
    calm(qtbot)
    assert window.drawer.isVisible() == opens and window.stack.currentWidget() is window.tool_widgets['trim']
