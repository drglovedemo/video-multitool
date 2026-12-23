"""The pages: their names in one line at the top, the Extras menu, Settings, and the stack that shows the open one.

Pages come from ``app.registry``; this file knows none of them by name. What does not fit in a narrow window goes, from
the right, into a "More" menu; the app's name goes first. An open page that stands in a menu lends the menu's button its name,
so the bar always says where you are.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QMenu, QPushButton, QScrollArea, QStackedWidget, QWidget

from core import motion, theme
from core.toolkit import EXTRAS, VIDEO
from core.widgets import SteadyButton, chevron_icon, label, tab_focus

from . import window_texts as texts

SETTINGS = 'settings'           # the third place a page can stand: at the end of the line
LEFT = theme.SIDE - 9           # px: the first name's words then start at the page's margin
BEFORE_EXTRAS = 14


class Pages(QStackedWidget):
    """The pages, one shown at a time. It asks for the room of the open page, not of the tallest one."""

    def __init__(self):
        super().__init__()
        self.setObjectName('Pages')
        self.currentChanged.connect(self.updateGeometry)

    def minimumSizeHint(self) -> QSize:     # noqa: N802 (Qt's name)
        page = self.currentWidget()
        return page.minimumSizeHint() if page is not None else super().minimumSizeHint()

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
    button: QPushButton | None = None       # pages in the Extras menu have none


class Navigator(QWidget):
    """``before_open`` (optional) is called with a page's number before it shows (the window builds waiting pages there)."""
    changed = Signal(int)

    def __init__(self, stack: QStackedWidget, parent=None):
        super().__init__(parent)
        self.stack = stack
        self.pages: list[_Page] = []
        self.before_open = None
        self.more = self._menu_button(texts.MORE, texts.MORE_TIP)
        self.extras = self._menu_button(texts.EXTRAS, '')
        self.more.clicked.connect(lambda: self.open_menu(self.more))
        self.extras.clicked.connect(lambda: self.open_menu(self.extras))
        self.brand = label('Video Multitool', 'brand')
        self.brand.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.brand.setParent(self)

    def _button(self, text: str, tip: str) -> QPushButton:
        button = SteadyButton(text.replace('&', '&&'), self)
        button.setProperty('role', 'page')
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip(tip)
        button.setAccessibleName(text)
        tab_focus(button)
        return button

    def _menu_button(self, text: str, tip: str) -> QPushButton:
        button = self._button(text, tip)
        button.setLayoutDirection(Qt.LayoutDirection.RightToLeft)       # the arrow after the words
        button.setIconSize(QSize(theme.ARROW, theme.ARROW))

        def draw(_on=None):
            colour = theme.PALETTE['on_inverse' if button.isChecked() else 'text']
            button.setIcon(chevron_icon(90, colour, theme.ARROW))
        theme.bind(button, draw)
        button.toggled.connect(draw)
        return button

    # ----- pages -----
    def add_page(self, widget: QWidget, title: str, section: str = VIDEO, tip: str = '') -> int:
        index = self.stack.addWidget(widget)
        page = _Page(title, section, tip)
        if section != EXTRAS:
            page.button = self._button(title, tip)
            page.button.clicked.connect(lambda: self.open(index))
            page.button.show()
        self.pages.append(page)
        self._mark()
        return index

    def title(self, index: int) -> str:
        return self.pages[index].title

    def current(self) -> int:
        return self.stack.currentIndex()

    def open(self, index: int):
        """Show a page. The buttons are set in any case: a click has already switched the pressed one over."""
        if not 0 <= index < len(self.pages):
            return
        if self.before_open is not None:
            self.before_open(index)
        switched = index != self.stack.currentIndex()
        self.stack.setCurrentIndex(index)
        self._mark()
        self._clear_stale_hover()
        self.changed.emit(index)
        if switched and self.stack.isVisible():
            motion.page_in(self.stack.widget(index), owner=self.stack)

    def _mark(self):
        """Light the open page's name, or the menu it stands in, which then shows the page's name."""
        here = self.current()
        for number, page in enumerate(self.pages):
            if page.button is not None:
                page.button.setChecked(number == here)
        self._place()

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
        self._mark()                        # the click switched the button's look: put it right
        menu = QMenu(button)
        menu.setToolTipsVisible(True)
        menu.aboutToHide.connect(menu.deleteLater)
        for number in self.menu_pages(button):
            page = self.pages[number]
            action = menu.addAction(page.title.replace('&', '&&'))
            action.setToolTip(page.tip)
            action.triggered.connect(lambda _checked=False, number=number: self.open(number))
        menu.popup(button.mapToGlobal(button.rect().bottomLeft()))
        return menu

    # ----- where everything stands -----
    def _say(self, button: QPushButton, usual: str, inside: list[int]):
        here = self.current()
        text = self.pages[here].title if here in inside else usual
        button.setText(text.replace('&', '&&'))
        button.setAccessibleName(text)
        button.setChecked(here in inside)

    def _place(self):
        """Put the names side by side; what does not fit goes into More, from the right."""
        videos = [page for page in self.pages if page.section == VIDEO]
        settings = [page.button for page in self.pages if page.section == SETTINGS]
        self._say(self.extras, texts.EXTRAS, self.menu_pages(self.extras))
        has_extras = bool(self.menu_pages(self.extras))

        def wide(buttons) -> int:
            return sum(button.sizeHint().width() for button in buttons)
        ends = ([self.extras] if has_extras else []) + settings
        room = self.width() - LEFT - BEFORE_EXTRAS - wide(ends)
        fits = len(videos)
        if wide(page.button for page in videos) > room:
            longest = max(self._menu_width(page.title) for page in videos)
            while fits and wide(page.button for page in videos[:fits]) + longest > room:
                fits -= 1
        for number, page in enumerate(videos):
            page.button.setVisible(number < fits)
        self._say(self.more, texts.MORE, self.menu_pages(self.more))
        self.more.setVisible(fits < len(videos))
        self.extras.setVisible(has_extras)
        x, top = LEFT, (self.height() - theme.PAGE_KEY) // 2
        line = [page.button for page in videos[:fits]] + ([self.more] if fits < len(videos) else []) + [None] + ends
        for button in line:
            if button is None:
                x += BEFORE_EXTRAS
                continue
            button.setGeometry(x, top, button.sizeHint().width(), theme.PAGE_KEY)
            x += button.width()
        brand = self.brand.sizeHint()
        left = self.width() - brand.width() - 10
        self.brand.setGeometry(left, 0, brand.width(), self.height())
        self.brand.setVisible(left > x + theme.SIDE)

    def _menu_width(self, title: str) -> int:
        """How wide the More button is when it shows this title (or its own word)."""
        kept = self.more.text()
        self.more.setText(title.replace('&', '&&'))
        width = self.more.sizeHint().width()
        self.more.setText(kept)
        return width

    def resizeEvent(self, event):       # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._place()

    def changeEvent(self, event):       # noqa: N802
        super().changeEvent(event)
        if event.type() in (QEvent.Type.StyleChange, QEvent.Type.FontChange) and self.pages:
            self._place()

    def sizeHint(self) -> QSize:        # noqa: N802
        return QSize(400, theme.BAR)

    def minimumSizeHint(self) -> QSize:     # noqa: N802 (never keeps the window wide)
        return QSize(200, theme.BAR)
