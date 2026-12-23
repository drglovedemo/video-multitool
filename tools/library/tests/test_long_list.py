"""A list of thousands of videos stays quick. What is counted is how often Qt asks for something: a slow computer changes nothing."""
from collections import Counter
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from tools.library import logic, table
from tools.library.background import Background
from tools.library.parts import Pictures

LINES = 3000


class Counting(table.Model):
    """A class of its own: Qt keeps the functions it calls, so swapping them in ``table.Model`` and back crashes."""

    def __init__(self, parent=None):
        self.asked = Counter()
        super().__init__(parent)

    def rowCount(self, *args):          # noqa: N802 (Qt's name)
        self.asked['rowCount'] += 1
        return super().rowCount(*args)

    def columnCount(self, *args):       # noqa: N802 (Qt's name)
        self.asked['columnCount'] += 1
        return super().columnCount(*args)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        self.asked['data'] += 1
        self.asked['row', index.row()] += 1
        return super().data(index, role)


@pytest.fixture
def listed(qtbot, app_look, monkeypatch, tmp_path):
    monkeypatch.setattr(table, 'Model', Counting)
    background = Background()
    view = table.List(Pictures(background))
    qtbot.addWidget(view)
    view.resize(1000, 600)
    # not read yet, so nothing looks for the files
    videos = [logic.Video(tmp_path / f'Video {number:04}.mkv', size=number, title=f'Part {number * 7919 % LINES}', show=('Coast', 'Quartz')[number % 2])
              for number in range(LINES)]
    view.model().videos = {video.key: video for video in videos}
    view.arrange()
    view.show()
    qtbot.wait(50)
    yield view, view.model().asked
    background.close()


def drawn(view):
    view.viewport().repaint()
    view.horizontalHeader().viewport().repaint()


def test_all_chosen_and_sorted_again_does_not_ask_line_by_line(listed):
    view, asked = listed
    asked.clear()
    view.selectAll()
    drawn(view)
    view.sortByColumn(table.COLUMNS.index('title'), Qt.SortOrder.DescendingOrder)
    drawn(view)
    assert len(view.videos()) == LINES and view.model().shown[0].title == f'Part {LINES - 1}'
    assert asked['rowCount'] + asked['columnCount'] < LINES, asked.most_common(4)


def test_scattered_ones_stay_chosen_in_another_order(listed):
    view, _asked = listed
    view.model().wanted = 'quartz'          # the folder counts too, and a temp folder can have any short word in its name
    view.arrange()
    view.selectAll()
    wanted = {video.key for video in view.videos()}
    assert 0 < len(wanted) < LINES
    view.model().wanted = ''
    for column, order in (('file', Qt.SortOrder.AscendingOrder), ('title', Qt.SortOrder.DescendingOrder), ('show', Qt.SortOrder.AscendingOrder)):
        view.sortByColumn(table.COLUMNS.index(column), order)
        chosen = view.videos()
        assert {video.key for video in chosen} == wanted
        assert chosen == [video for video in view.model().shown if video.key in wanted]
    assert len(view.selectionModel().selection()) == 1          # neighbours are one block


def test_a_picture_that_arrives_draws_only_its_own_line(qtbot, listed):
    view, asked = listed
    drawn(view)
    qtbot.wait(50)
    asked.clear()
    video = view.model().shown[3]
    pictures = view.itemDelegateForColumn(0).pictures
    pictures._arrived(pictures._key(video), (QImage(8, 8, QImage.Format.Format_RGB32), False))
    qtbot.waitUntil(lambda: asked['data'] > 0)
    assert {key[1] for key in asked if isinstance(key, tuple)} == {3}


def test_the_key_of_a_video_stays_when_its_path_is_written_in_other_capitals(tmp_path):
    video = logic.Video(tmp_path / 'Film.mkv')
    key = video.key
    known = {key: video}
    (tmp_path / 'Film.mkv').write_bytes(b'x')
    found = logic.look([str(tmp_path)], known)[0]
    assert [each.key for each in found] == [key] == [logic.key_of(Path(found[0].path))]
