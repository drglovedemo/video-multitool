"""The list of videos: one line per file, drawn from ``logic.Video``. Thousands of lines cost nothing until they are seen."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QAbstractTableModel, QItemSelection, QItemSelectionModel, QItemSelectionRange, QLocale, QModelIndex, QRectF, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QTableView

from core import language, theme, words
from core.columns import Columns
from core.strip import draw_frame
from core.widgets import ALIGN_RIGHT, RowDelegate, style_table

from . import logic, texts
from .parts import LIST_PICTURE, Pictures, paint_whole
from .plays import codec_name

COLUMNS = ('cover', 'title', 'year', 'show', 'season', 'episode', 'length', 'picture', 'codec', 'size', 'added', 'file', 'folder')
FIGURES = {'year', 'season', 'episode', 'length', 'picture', 'size', 'added'}
ROW = 48                        # px
VIDEO = Qt.ItemDataRole.UserRole


def year_of(video) -> str:
    """The year of a whole date, "2024-05-01"."""
    return video.year[:4] if video.year[:4].isdecimal() else video.year


def day_words(when: datetime, pattern: str = 'd MMM yyyy') -> str:
    """"22 Dec 2026" in the app's language."""
    place = QLocale(QLocale.Language.Spanish, QLocale.Country.Mexico) if language.current() == language.SPANISH \
        else QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
    return place.toString(when, pattern)


def added_words(video, pattern: str = 'd MMM yyyy') -> str:
    try:
        return day_words(datetime.fromtimestamp(video.added / 1e9), pattern) if video.added else ''
    except (OSError, OverflowError, ValueError):        # a drive with a clock of its own
        return ''


class Model(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.videos: dict[str, logic.Video] = {}
        self.shown: list[logic.Video] = []
        self.wanted, self.only, self.column, self.down = '', '', '', False
        self._figures = theme.font(theme.SMALL, mono=True)

    # ----- what Qt asks -----
    def rowCount(self, parent=QModelIndex()):       # noqa: N802, B008 (Qt's)
        return 0 if parent.isValid() else len(self.shown)

    def columnCount(self, parent=QModelIndex()):    # noqa: N802, B008 (Qt's)
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):       # noqa: N802 (Qt's name)
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return texts.COLUMNS[COLUMNS[section]]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        video, column = self.shown[index.row()], COLUMNS[index.column()]
        if role == VIDEO:
            return video
        if role == Qt.ItemDataRole.DisplayRole:
            return self.text(video, column)
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return ALIGN_RIGHT if column in FIGURES else None
        if role == Qt.ItemDataRole.FontRole:
            return self._figures if column in FIGURES else None
        if role == Qt.ItemDataRole.ForegroundRole:
            if video.problem and not video.away and column == 'codec':
                return QColor(theme.PALETTE['warning'])
            quiet = video.away or video.problem or column not in ('title', 'cover') or not video.title
            return QColor(theme.PALETTE['muted' if quiet else 'text'])
        if role == Qt.ItemDataRole.ToolTipRole:
            return self._tip(video, column)
        if role == Qt.ItemDataRole.AccessibleTextRole and column == 'cover':
            return texts.HAS_COVER if video.cover else texts.NO_COVER
        return None

    @staticmethod
    def text(video, column: str) -> str:
        if column == 'cover':
            return ''
        if column == 'codec':
            return texts.AWAY if video.away else texts.NOT_READ if video.problem else codec_name(video.codec) if video.codec else ''
        if column == 'length':
            return words.clock(video.seconds) if video.seconds else ''
        if column == 'picture':
            return f'{video.width}×{video.height}' if video.width else ''
        if column == 'added':
            return added_words(video)
        if column in ('season', 'episode'):
            value = getattr(video, column)
            return '' if value is None else str(value)
        return {'title': video.name, 'year': year_of(video), 'show': video.show, 'size': words.size(video.size),
                'file': video.path.name, 'folder': str(video.path.parent)}[column]

    def _tip(self, video, column: str) -> str | None:
        if video.problem and not video.away and column in ('codec', 'title', 'cover'):
            return video.problem
        if video.away and column in ('codec', 'title', 'cover'):
            return f'{video.path}\n{texts.GONE.format(name=video.path.name) if video.gone else texts.AWAY_TIP}'
        if column == 'cover':
            return (texts.HAS_COVER if video.cover else texts.NO_COVER) if video.ready else None
        if column == 'title':
            return str(video.path) if video.title else f'{video.path}\n{texts.FROM_NAME}'
        if column == 'added':
            return added_words(video, 'd MMM yyyy, H:mm') or None
        return self.text(video, column) if column in ('show', 'file', 'folder') else None

    # ----- what the page does -----
    def arrange(self):
        self.beginResetModel()
        self.shown = logic.arranged(self.videos.values(), self.wanted, self.column, self.down, self.only)
        self.endResetModel()

    def replace_many(self, videos):
        """Files were read anew. The page arranges the list again when it is time."""
        if not videos:
            return
        fresh = {video.key: video for video in videos if video.key in self.videos}
        self.videos.update(fresh)
        self.shown = [fresh.get(video.key, video) for video in self.shown]
        if self.shown:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.shown) - 1, len(COLUMNS) - 1))


class _PictureCell(RowDelegate):
    """The first column is a picture: a cover whole, a frame of the video filling its place under the veil. Only that column has
    this: the others are drawn by Qt alone, which is much faster."""

    def __init__(self, view, pictures: Pictures):
        super().__init__(view, ROW)
        self.pictures = pictures

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        video = index.data(VIDEO)
        wide, high = LIST_PICTURE
        place = QRectF(option.rect.x() + 8, option.rect.y() + (option.rect.height() - high) / 2, wide, high)
        image, is_cover = self.pictures.of(video)
        if image is None:
            painter.fillRect(place, QColor(theme.PALETTE['raised']))
        elif is_cover:
            paint_whole(painter, image, place)
        else:
            draw_frame(painter, image, place)


class List(QTableView):
    """``chosen`` tells when other videos are chosen; ``opened`` when one is double-clicked or Enter is pressed on it."""
    chosen = Signal()
    opened = Signal()

    def __init__(self, pictures: Pictures):
        super().__init__()
        self.setModel(Model(self))
        style_table(self, ROW)
        self.setItemDelegateForColumn(COLUMNS.index('cover'), _PictureCell(self, pictures))
        pictures.arrived.connect(self._picture_arrived)
        self.setAccessibleName(texts.LIST_NAME)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setTabKeyNavigation(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.verticalScrollBar().setSingleStep(ROW)
        at = {name: number for number, name in enumerate(COLUMNS)}
        self.horizontalHeader().setSortIndicatorShown(True)
        self.columns = Columns(
            self, [texts.COLUMNS[name] for name in COLUMNS], keys=list(COLUMNS), key=('library', 'hidden_columns'), sorts=True,
            widths={at['cover']: 80, at['year']: 56, at['season']: 72, at['episode']: 76, at['length']: 76, at['picture']: 100,
                    at['codec']: 92, at['size']: 92, at['added']: 112, at['file']: 160, at['folder']: 200},
            identity=(at['title'], at['show']), weights={at['title']: 2.2, at['show']: 1.0}, min_identity=120,
            hidden=(at['file'], at['folder']), locked=(at['title'],), fixed=(at['cover'],),
            right=[at[name] for name in FIGURES],
            aside={at['show']: 640, at['season']: 760, at['episode']: 760, at['year']: 470, at['codec']: 540,
                   at['picture']: 900, at['added']: 1040})
        header = self.horizontalHeader()
        # The header would ask, line by line and at every drawing, whether whole columns are chosen (a second for thousands of
        # chosen lines), for a look this app does not use. It gets a choice of its own in which nothing is ever chosen.
        header.setSelectionModel(QItemSelectionModel(self.model(), header))
        header.sortIndicatorChanged.connect(lambda column, order: self._sort(column, order))
        model = self.model()
        section, order = header.sortIndicatorSection(), header.sortIndicatorOrder()
        model.column = COLUMNS[section] if 0 <= section < len(COLUMNS) else ''
        model.down = order == Qt.SortOrder.DescendingOrder
        self.selectionModel().selectionChanged.connect(lambda *_: self.chosen.emit())
        self.doubleClicked.connect(lambda _index: self.opened.emit())

    def _sort(self, column: int, order):
        model = self.model()
        model.column = COLUMNS[column] if 0 <= column < len(COLUMNS) else ''
        model.down = order == Qt.SortOrder.DescendingOrder
        self.arrange()

    def videos(self) -> list[logic.Video]:
        """The chosen ones, in the list's order."""
        rows = {row for part in self.selectionModel().selection() for row in range(part.top(), part.bottom() + 1)}
        return [self.model().shown[row] for row in sorted(rows)]        # (Qt's selectedRows takes a second for thousands)

    def arrange(self, choose: str | None = None):
        """Search and sort again; the same videos stay chosen (or ``choose``, a key) and the list stays where it is."""
        model, bar = self.model(), self.verticalScrollBar()
        keys = {choose} if choose else {video.key for video in self.videos()}
        current = self.currentIndex()
        now = choose or (model.shown[current.row()].key if current.isValid() and current.row() < len(model.shown) else '')
        spot, quiet = bar.value(), self.selectionModel().blockSignals(True)
        try:
            model.arrange()
            chosen, rows = self.selectionModel(), []
            for row, video in enumerate(model.shown):
                if video.key == now:
                    chosen.setCurrentIndex(model.index(row, 1), QItemSelectionModel.SelectionFlag.NoUpdate)
                if video.key in keys:
                    rows.append(row)
            chosen.select(self._blocks(rows), QItemSelectionModel.SelectionFlag.Select)
        finally:
            self.selectionModel().blockSignals(quiet)
        bar.setValue(spot)
        if choose:
            self.reveal(choose)
        self.viewport().update()
        self.chosen.emit()

    def _blocks(self, rows: list[int]) -> QItemSelection:
        """These rows, neighbours together: one by one, each costs more than the one before (all of 4,000 took 10 s)."""
        found, model, first = QItemSelection(), self.model(), 0
        for number, row in enumerate(rows, 1):
            if number == len(rows) or rows[number] != row + 1:
                found.append(QItemSelectionRange(model.index(rows[first], 0), model.index(row, len(COLUMNS) - 1)))
                first = number
        return found

    def choose(self, key: str):
        for row, video in enumerate(self.model().shown):
            if video.key == key:
                self.selectRow(row)
                self.reveal(key)
                return

    def reveal(self, key: str):
        for row, video in enumerate(self.model().shown):
            if video.key == key:
                self.scrollTo(self.model().index(row, 1))

    def _rows_seen(self) -> range:
        first, last = self.rowAt(0), self.rowAt(self.viewport().height() - 1)
        return range(max(0, first), (last if last >= 0 else len(self.model().shown) - 1) + 1)

    def seen(self) -> set[str]:
        """The videos on the screen now."""
        return {self.model().shown[row].key for row in self._rows_seen()}

    def _picture_arrived(self, key: str):
        """Only its own place is drawn again, not the whole list."""
        for row in self._rows_seen():
            if self.model().shown[row].key == key:
                self.update(self.model().index(row, COLUMNS.index('cover')))

    def keyPressEvent(self, event):     # noqa: N802 (Qt's name)
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.currentIndex().isValid():
            self.opened.emit()
            return
        super().keyPressEvent(event)
