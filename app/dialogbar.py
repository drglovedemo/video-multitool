"""Every window that opens from the app has its title and its Close button in the app's own look, like the main window: the setup, the
list of keys, Details, questions, messages. Windows only: a Mac draws its round buttons itself, and there a question is part of the
window it belongs to.

``dress`` is called for every ``QDialog`` just before it first shows (``core.style.AppStyle.polish``), so no window has to ask for it,
also not Qt's own (questions, messages). It lays the strip over the top of the window and moves the contents down. Where the contents
say the title themselves (a heading with the same words, as in the setup), the strip stays empty."""
from __future__ import annotations

from PySide6.QtCore import QAbstractNativeEventFilter, QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QLabel

from core import blocked, theme
from core.widgets import label

from . import bars, titlebar
from . import window_texts as texts

HEADINGS = 'title', 'big_title', 'heading'     # the roles of words that are a window's title


class DialogBar(titlebar.Strip):
    """The strip: the window's title and its Close button."""

    def __init__(self, dialog: QDialog):
        self.title = label('', 'window_title')
        self.title.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)       # it is there to drag the window by
        super().__init__(dialog, self.title, (('close', texts.CLOSE, dialog.close),))
        self.layout().setContentsMargins(theme.SIDE, 0, 0, 0)
        self.title.setContentsMargins(0, 2 * bars.BAR.sink, 0, 0)          # in one line with the button's sign
        self.say()

    def say(self):
        words = self.window_.windowTitle()
        own = any(each.text() == words and each.isVisibleTo(self.window_) and each.property('role') in HEADINGS
                  for each in self.window_.findChildren(QLabel))
        self.title.setText('' if own else words)

    def place(self):
        self.setGeometry(0, 0, self.window_.width() - self.window_.contentsMargins().right(), self.height())
        self.raise_()

    def paintEvent(self, event):        # noqa: N802 (Qt's name)
        super().paintEvent(event)
        painter = QPainter(self)
        painter.fillRect(0, self.height() - 1, self.width(), 1, QColor(theme.PALETTE['edge']))     # as under the pages' names
        painter.end()


class _Watch(QObject):
    """Keeps the strip in its place, and tells ``_Questions`` which windows are open."""

    def __init__(self, dialog: QDialog, bar: DialogBar):
        super().__init__(dialog)
        self.dialog, self.bar = dialog, bar
        self.fit_timer = QTimer(self, singleShot=True, timeout=self.fit)

    def eventFilter(self, dialog, event):     # noqa: N802 (Qt's name)
        kind = event.type()
        if kind in (QEvent.Type.Show, QEvent.Type.Resize, QEvent.Type.WinIdChange, QEvent.Type.DevicePixelRatioChange):
            self.bar.place()
            if kind == QEvent.Type.Show:
                self.bar.say()
                if dialog.layout() is not None:         # it may have been laid out before the strip came
                    dialog.layout().invalidate()
                    dialog.layout().activate()
            if QApplication.platformName() == 'windows' and dialog.isVisible():     # (a closed one is still resized)
                if kind == QEvent.Type.Show and not event.spontaneous():
                    titlebar.hide_frame_border(int(dialog.winId()))
                _questions().opened(dialog)
                self.fit_timer.start()
        elif kind == QEvent.Type.Hide:
            _questions().closed(dialog)
        elif kind == QEvent.Type.WindowTitleChange:
            self.bar.say()
        return False

    def fit(self):
        titlebar.fit(self.dialog)
        self.bar.place()


class _Questions(QAbstractNativeEventFilter):
    """Windows' messages to the open windows; Qt's own ones (a question) have no other place to answer them. It also hears of a click on
    any window that waits for one of them. It listens only while one is open."""

    def __init__(self):
        super().__init__()
        self.open: dict[int, QDialog] = {}

    def opened(self, dialog):
        if not self.open:
            QApplication.instance().installNativeEventFilter(self)
        self.open[int(dialog.winId())] = dialog

    def closed(self, dialog):
        before = bool(self.open)
        self.open = {hwnd: each for hwnd, each in self.open.items() if each is not dialog}
        if before and not self.open:
            QApplication.instance().removeNativeEventFilter(self)

    def nativeEventFilter(self, kind, message):     # noqa: N802 (Qt's name)
        from ctypes import wintypes
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == blocked.WM_SETCURSOR:
            return blocked.quiet_click(msg), 1
        dialog = self.open.get(msg.hWnd)
        if dialog is None:
            return False, 0
        try:
            return titlebar.native_event(dialog, kind, message)
        except RuntimeError:                    # the window is going
            return False, 0


_shared: _Questions | None = None


def _questions() -> _Questions:
    global _shared
    if _shared is None:
        _shared = _Questions()
    return _shared


def dress(dialog: QDialog):
    """Give a window that is about to show its strip (once)."""
    if not titlebar.IS_WINDOWS or dialog.property('dressed') or dialog.isVisible() or isinstance(dialog, QFileDialog):
        return
    dialog.setProperty('dressed', True)
    bar = DialogBar(dialog)
    margins = dialog.contentsMargins()
    dialog.setContentsMargins(margins.left(), margins.top() + bar.height(), margins.right(), margins.bottom())
    if dialog.testAttribute(Qt.WidgetAttribute.WA_Resized):         # its own size was meant without the strip
        dialog.resize(dialog.width(), dialog.height() + bar.height())
    hint = Qt.WindowType
    dialog.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
    dialog.setWindowFlags(hint.Dialog | (dialog.windowFlags() & hint.WindowStaysOnTopHint) | hint.ExpandedClientAreaHint
                          | hint.NoTitleBarBackgroundHint | hint.CustomizeWindowHint | hint.WindowSystemMenuHint)
    dialog.installEventFilter(_Watch(dialog, bar))
    bar.place()
    bar.show()
