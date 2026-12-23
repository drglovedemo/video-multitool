"""Rows of frames are as high as their width asks for. The scroll bar takes some of that width, so it may not count: rows that grow
when the bar goes bring it back, and the window ends in a stack overflow."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFrame, QScrollArea, QVBoxLayout, QWidget

from core import strip
from tools.convert.rows import Row as ConvertRow
from tools.join.rows import StripView
from tools.library.parts import Strip
from tools.library.ui import LibraryPage
from tools.player.parts import SeekStrip
from tools.player.ui import PlayerPage

pytestmark = pytest.mark.gui
KINDS = {'convert': lambda number, folder: ConvertRow(number, folder / f'{number}.mp4'), 'join': lambda *_: StripView(), 'library': lambda *_: Strip()}


@pytest.mark.parametrize('kind', KINDS)
@pytest.mark.parametrize('wide', [380, 961, 1240])
def test_rows_are_as_high_with_the_scroll_bar_as_without(app_look, qtbot, tmp_path, kind, wide):
    area, inside = QScrollArea(), QWidget()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    column = QVBoxLayout(inside)
    column.setContentsMargins(0, 0, 0, 0)
    for number in range(5):
        column.addWidget(KINDS[kind](number, tmp_path))
    column.addStretch(1)
    area.setWidget(inside)
    qtbot.addWidget(area)
    area.resize(wide, 2000)
    area.show()
    QApplication.processEvents()
    needs = inside.sizeHint().height()
    seen = set()
    for high in range(needs - 40, needs + 40):          # over the height at which the bar comes and goes
        area.resize(wide, high)
        QApplication.processEvents()
        seen.add((area.verticalScrollBar().isVisible(), inside.sizeHint().height()))
    assert seen == {(True, needs), (False, needs)}


def in_a_list(qtbot, page) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setWidget(page)
    qtbot.addWidget(area)
    return area


@pytest.mark.parametrize('made', ['player', 'library'])
def test_a_page_is_laid_out_the_same_with_the_scroll_bar_as_without(ctx, qtbot, made):
    page = (PlayerPage if made == 'player' else LibraryPage)(ctx)
    inside = page
    if made == 'player':                                    # an empty page does not lay its row of frames out: that alone
        inside, row = QWidget(), next(each for each in page.findChildren(SeekStrip) if each.with_frames)
        QVBoxLayout(inside).addWidget(row)
        row.show()
    area = in_a_list(qtbot, inside)
    area.show()

    def laid_out():
        return page.panel.minimumWidth() if made == 'library' else row.height()
    seen = {}
    for bar in (Qt.ScrollBarPolicy.ScrollBarAlwaysOff, Qt.ScrollBarPolicy.ScrollBarAlwaysOn):
        area.setVerticalScrollBarPolicy(bar)
        for wide in range(1080, 1130):
            area.resize(wide, 3000)
            QApplication.processEvents()
            seen.setdefault(wide, []).append(laid_out())
    if made == 'player':
        qtbot.addWidget(page)
    page.shutdown()
    assert all(seen[1080]) and len({off for off, _ in seen.values()}) > 1 and [wide for wide, (off, on) in seen.items() if off != on] == []


@pytest.mark.parametrize('upright', [False, True])
def test_the_frames_still_end_at_the_margin(upright):
    for width in range(300, 1300, 7):
        count, wide, high = strip.layout(width, upright, 10)
        assert count * wide + (count - 1) * strip.theme.GAP == pytest.approx(width)
        assert (count, high) == strip.layout(width - 10, upright)[::2]
