"""The pages: their names in one line at the top, the Extras menu, Settings, and the stack that shows the open one.

Pages come from ``app.registry``; this file knows none of them by name. What does not fit in a narrow window goes, from
the right, into a "More" menu; the pages' pictures go first. An open page that stands in a menu lends the menu's button its name,
so the bar always says where you are.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QPainter
from PySide6.QtWidgets import QApplication, QMenu, QPushButton, QScrollArea, QStackedWidget, QWidget

from core import motion, moves, theme
from core.live import between
from core.toolkit import EXTRAS, VIDEO
from core.widgets import SteadyButton, drop_menu, on_keyboard, on_press, opens_menu, tab_focus

from . import bars
from . import window_texts as texts

SETTINGS = 'settings'           # the third place a page can stand: at the end of the line
ICONS = 'toolbox', 'gear', 'warning-circle'     # beside the pages' own: Extras, Settings, a page that could not be loaded


class Pages(QStackedWidget):
    """The pages, one shown at a time. It asks for the room of the open page, not of the tallest one."""

    def __init__(self):
        super().__init__()
        self.setObjectName('Pages')
        self.currentChanged.connect(self.updateGeometry)

    def minimumSizeHint(self) -> QSize:     # noqa: N802 (Qt's name)
        page = self.currentWidget()
        return page.minimumSizeHint() if page is not None else super().minimumSizeHint()

    def sizeHint(self) -> QSize:            # noqa: N802 (Qt's own one lays out the words of all pages, at every page change)
        return self.layout().sizeHint()

    def heightForWidth(self, _width: int) -> int:     # noqa: N802 (else the scroll area gives a page its usual height)
        return self.minimumSizeHint().height()


class PageArea(QScrollArea):
    """Holds the pages. When Activity leaves less room than the open page needs, the page keeps its height and can be scrolled."""

    def __init__(self, pages: Pages):
        super().__init__()
        self.setObjectName('PageArea')
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        self.setWidget(pages)


@dataclass
class _Page:
    title: str
    section: str
    tip: str = ''
    icon: str = ''
    button: QPushButton | None = None       # pages in the Extras menu have none


class PageButton(SteadyButton):
    """A page's name in the bar, painted by ``app/bars.py``."""

    def __init__(self, text: str, parent: QWidget, icon_key: str = '', opens_menu: bool = False):
        super().__init__(text, parent)
        self.icon_key, self.opens_menu = icon_key, opens_menu
        self.with_icon = False              # there is room for the pages' pictures

    def words(self) -> str:
        return self.text().replace('&&', '&')

    def has_keyboard(self) -> bool:
        return self.hasFocus() and on_keyboard()

    def opened(self) -> float:
        """How much of it the mark lies over: 1 for the open page at rest."""
        if not self.parentWidget().mark_moves():
            return float(self.isChecked())
        here = QRectF(self.geometry())
        return sum(strength * mark.intersected(here).width() for mark, strength in self.parentWidget().marks()) / max(1, self.width())

    def sizeHint(self) -> QSize:        # noqa: N802 (Qt's name)
        return QSize(bars.BAR.width(self, self.with_icon), bars.BAR.key)

    def paintEvent(self, _event):       # noqa: N802
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        bars.BAR.page(painter, self, self.with_icon)
        painter.end()


class Navigator(QWidget):
    """``before_open`` (optional) is called with a page's number before it shows (the window builds waiting pages there)."""
    changed = Signal(int)
    clicked_again = Signal(int)         # the name of the page that is open already was clicked

    def __init__(self, stack: QStackedWidget, parent=None):
        super().__init__(parent)
        self.stack = stack
        self.pages: list[_Page] = []
        self.before_open = None
        self.turning = False                # one page is just going over into another
        self.more = self._menu_button(texts.MORE, texts.MORE_TIP, 'dots-three')
        self.extras = self._menu_button(texts.EXTRAS, '', 'toolbox')
        for button in (self.more, self.extras):
            opens_menu(button, lambda button=button: self.open_menu(button))
            button.clicked.connect(self._mark)          # (a screen reader's click switches the button over)

    def _button(self, text: str, tip: str, icon: str = '', opens_menu: bool = False) -> PageButton:
        button = PageButton(text.replace('&', '&&'), self, icon, opens_menu)
        button.setProperty('role', 'page')
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip(tip)
        button.setAccessibleName(text)
        tab_focus(button)
        return button

    def _menu_button(self, text: str, tip: str, icon: str) -> PageButton:
        button = self._button(text, tip, icon, opens_menu=True)
        return button

    # ----- pages -----
    def add_page(self, widget: QWidget, title: str, section: str = VIDEO, tip: str = '', icon: str = '') -> int:
        index = self.stack.addWidget(widget)
        page = _Page(title, section, tip, icon)
        if section != EXTRAS:
            page.button = self._button(title, tip, icon)
            on_press(page.button, lambda: self._pressed(index))
            page.button.clicked.connect(self._mark)
            page.button.show()
        self.pages.append(page)
        self._mark()
        return index

    def title(self, index: int) -> str:
        return self.pages[index].title

    def current(self) -> int:
        return self.stack.currentIndex()

    def _pressed(self, index: int):
        """The page is there as the mouse button goes down; letting it go does nothing more."""
        again = index == self.current()
        self.pages[index].button.setDown(False)
        self.open(index, pressed=True)
        if again:
            self.clicked_again.emit(index)

    def open(self, index: int, *, pressed: bool = False):
        """Show a page. The buttons are set in any case: a click may have switched one over. ``pressed``: the mouse button is still down."""
        if not 0 <= index < len(self.pages):
            return
        if self.before_open is not None:
            self.before_open(index)
        switched, marked = index != self.stack.currentIndex(), self.mark()
        self.turning = True
        try:
            moves.open_page(self.stack, index, pressed=pressed)
        finally:
            self.turning = False
        self._mark()
        self._clear_stale_hover()
        self.changed.emit(index)
        if switched and marked is not None and self.isVisible():
            self._slide_mark(marked)

    def _mark(self):
        """Light the open page's name, or the menu it stands in, which then shows the page's name."""
        here = self.current()
        for number, page in enumerate(self.pages):
            if page.button is not None:
                page.button.setChecked(number == here)
        self._place()

    # ----- the mark under the open page's name -----
    _mark_from, _mark_part = None, 1.0      # where it comes from while it slides, and how far it is
    _mark_fades = False                     # it does not slide: it goes there and comes here

    def mark_moves(self) -> bool:
        return self._mark_from is not None

    def mark(self) -> QRectF | None:
        """Where the mark is seen now."""
        lit = self.lit()
        if lit is None:
            return None
        there = QRectF(lit.geometry())
        if self._mark_from is None:
            return there
        if self._mark_fades:
            return there if self._mark_part >= 0.5 else self._mark_from
        return between(self._mark_from, there, self._mark_part)

    def marks(self) -> list[tuple[QRectF, float]]:
        """All that is seen of it, and how strongly: two while it fades from one end of the bar to the other."""
        mark = self.mark()
        if mark is None:
            return []
        if self._mark_from is None or not self._mark_fades:
            return [(mark, 1.0)]
        return [(self._mark_from, 1 - self._mark_part), (QRectF(self.lit().geometry()), self._mark_part)]

    def _slide_mark(self, start: QRectF):
        if self.lit() is None or start == QRectF(self.lit().geometry()) or not motion.enabled():
            self._mark_rests()
            return
        motion.stop(self, 'mark')
        self._mark_from, self._mark_part, self._mark_fades = start, 0.0, self._over_the_gap(start)
        QTimer.singleShot(0, self, self._mark_goes)         # after the page's own start, so that both move together

    def _over_the_gap(self, start: QRectF) -> bool:
        """Does the way lead over the empty middle of the bar, between the pages and what stands at its end? There is nothing to slide over."""
        ends = min((button.x() for button in self.groups()[1]), default=self.width())
        return (start.center().x() >= ends) != (self.lit().geometry().center().x() >= ends)

    def _mark_goes(self):
        if self.mark_moves() and motion.running(self, 'mark') is None:
            motion.tween(self, 'mark', 0.0, 1.0, self._mark_at, duration=motion.PAGE, done=self._mark_rests)

    def _mark_at(self, part: float):
        self._mark_part = part
        (self.parentWidget() or self).update()

    def _mark_rests(self):
        motion.stop(self, 'mark')
        self._mark_from = None
        (self.parentWidget() or self).update()

    def _clear_stale_hover(self):
        """A button the mouse is no longer on must not keep its hover look: when the page changes fast, Windows can drop
        the "mouse left" message. Such a button gets the missed event now, which also stops its fade."""
        cursor = QCursor.pos()
        for button in self.findChildren(QPushButton):
            if button.underMouse() and not button.rect().contains(button.mapFromGlobal(cursor)):
                button.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, False)
                QApplication.sendEvent(button, QEvent(QEvent.Type.Leave))
                button.update()

    # ----- the menus -----
    def menu_pages(self, button: QPushButton) -> list[int]:
        """The numbers of the pages in the Extras or the More menu now."""
        if button is self.extras:
            return [number for number, page in enumerate(self.pages) if page.section == EXTRAS]
        return [number for number, page in enumerate(self.pages) if page.section == VIDEO and page.button.isHidden()]

    def open_menu(self, button: QPushButton) -> QMenu:
        self._mark()
        menu = QMenu(button)
        menu.setToolTipsVisible(True)
        menu.setProperty('pictures', True)
        menu.aboutToHide.connect(menu.deleteLater)
        for number in self.menu_pages(button):
            page = self.pages[number]
            action = menu.addAction(page.title.replace('&', '&&'))
            action.setToolTip(page.tip)
            if page.icon:
                action.setIcon(bars.menu_icon(page.icon, filled=number == self.current()))
                action.setIconVisibleInMenu(True)           # (a Mac leaves them out otherwise)
            action.triggered.connect(lambda _checked=False, number=number: self.open(number))
        drop_menu(menu, button, gap=theme.MENU_GAP)
        return menu

    # ----- where everything stands -----
    def _say(self, button: PageButton, usual: str, inside: list[int], picture: str):
        """A menu's own name and picture, or those of the open page when it stands in this menu."""
        here = self.current()
        button.icon_key = (self.pages[here].icon if here in inside else '') or picture
        text = self.pages[here].title if here in inside else usual
        button.setText(text.replace('&', '&&'))
        button.setAccessibleName(text)
        button.setChecked(here in inside)

    def lit(self) -> PageButton | None:
        """The button of the open page, or of the menu it stands in."""
        return next((button for group in self.groups() for button in group if button.isChecked()), None)

    def groups(self) -> tuple[list, list]:
        """The buttons in the bar now: the pages (and More), then Extras and Settings."""
        pages = [page.button for page in self.pages if page.section == VIDEO and not page.button.isHidden()]
        return (pages + ([] if self.more.isHidden() else [self.more]),
                ([] if self.extras.isHidden() else [self.extras]) + [page.button for page in self.pages if page.section == SETTINGS])

    def _place(self):
        """Put the names side by side. What gives way when the room ends: the pages' pictures, then the last pages, which go into More."""
        bar = bars.BAR
        videos = [page for page in self.pages if page.section == VIDEO]
        settings = [page.button for page in self.pages if page.section == SETTINGS]
        self._say(self.extras, texts.EXTRAS, self.menu_pages(self.extras), 'toolbox')
        has_extras = bool(self.menu_pages(self.extras))
        ends = ([self.extras] if has_extras else []) + settings
        for button in settings:
            tip = button.toolTip().removeprefix(button.words()).strip()         # its shortcut (window.py)
            button.setToolTip(f'{button.words()}\n{tip}'.strip())
        pictures = True

        def wide(buttons, gap: int = bar.gap) -> int:
            buttons = list(buttons)
            return sum(bar.width(button, pictures) for button in buttons) + gap * max(0, len(buttons) - 1)

        def room() -> int:
            return self.width() - bar.left - bar.before_ends - wide(ends, bar.ends_gap) - bar.end
        names = [page.button for page in videos]
        spare = 0           # what Extras may still grow by: opening a page there must not make pictures or pages go
        if has_extras:
            titles = [texts.EXTRAS] + [self.pages[number].title for number in self.menu_pages(self.extras)]
            spare = max(self._menu_width(self.extras, title, pictures) for title in titles) - bar.width(self.extras, pictures)
        if pictures and wide(names) + spare > room():
            pictures = False
        fits = len(videos)
        if wide(names) + spare > room():
            longest = max(self._menu_width(self.more, page.title, pictures) for page in videos) + bar.gap
            while fits and wide(names[:fits]) + longest + spare > room():
                fits -= 1
        for number, button in enumerate(names):
            button.setVisible(number < fits)
        inside = self.menu_pages(self.more)
        self._say(self.more, texts.MORE, inside, 'dots-three')
        self.more.setVisible(fits < len(videos))
        self.extras.setVisible(has_extras)
        top = bar.top(self.height())

        def stand(buttons, x: int, gap: int):
            for button in buttons:
                button.with_icon = pictures
                button.setGeometry(x, top, bar.width(button, pictures), bar.key)
                button.update()
                x += button.width() + gap
        stand(names[:fits] + ([self.more] if fits < len(videos) else []), bar.left, bar.gap)
        stand(ends, self.width() - bar.end - wide(ends, bar.ends_gap), bar.ends_gap)
        if self.parentWidget() is not None:
            self.parentWidget().update()            # the bar under the names is painted by where they stand

    @staticmethod
    def _menu_width(button: PageButton, title: str, pictures: bool) -> int:
        """How wide this menu's button is when it shows the title of a page in it."""
        kept = button.text()
        button.setText(title.replace('&', '&&'))
        width = bars.BAR.width(button, pictures)
        button.setText(kept)
        return width

    def resizeEvent(self, event):       # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._mark_rests()
        self._place()

    def changeEvent(self, event):       # noqa: N802
        super().changeEvent(event)
        if event.type() in (QEvent.Type.StyleChange, QEvent.Type.FontChange) and self.pages:
            self._place()

    def sizeHint(self) -> QSize:        # noqa: N802
        return QSize(400, bars.BAR.height)

    def minimumSizeHint(self) -> QSize:     # noqa: N802 (never keeps the window wide)
        return QSize(200, bars.BAR.height)
