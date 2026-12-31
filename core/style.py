"""The app's Qt style: Fusion, plus the two things a style sheet cannot do.

- **Check boxes with a check mark.** Style sheets can only fill the box. Here every check box is painted: each
  ``QCheckBox`` and the check boxes inside lists. A ``QCheckBox``'s box fills and its mark
  draws in over 100 ms (``core.motion``; no movement with Reduce Motion or the Animations setting off, nor on its
  first appearance).
- **Rounded drop-down lists.** The open list of every ``QComboBox`` gets a frameless, see-through window, so the style
  sheet's rounded corners are really round, and a small check mark in the main colour beside the current item. It drops out
  of its box, never over it, and the mouse wheel does not change a box (``core.wheel``).
- **Rounded menus and small animations.** Every ``QMenu`` gets the same see-through window. Menus and
  drop-down lists fade in as they open (120 ms); buttons fade their hover colours in and out
  (100 ms: both looks are painted and mixed, since a style sheet cannot animate); text, drop-down and number boxes fade
  their outline the same way. All of it is off with Reduce
  Motion or the Animations setting (``core.motion``).
- **Rounded tooltips.** Qt's tooltip window gets a see-through background, like the menus.
- **List cells and message boxes.** The words of a list's cells stand under their header's words, and message
  boxes show the app's own signs and make no Windows sound.

Installed once by ``app.main`` (``app.setStyle(AppStyle())``); the style sheet (``core.theme.QSS``) sits on top and
leaves these parts to it because its ``::indicator`` rules only give a size. Without this style (tests that only set the style
sheet) Qt draws its own check boxes: nothing breaks.
"""
from __future__ import annotations

import shiboken6
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QAbstractScrollArea, QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QDialog, QLabel,
                               QLineEdit, QMenu, QMessageBox, QPushButton, QProxyStyle, QStyle, QStyledItemDelegate, QStyleOptionButton,
                               QStyleOptionViewItem, QStylePainter, QTabBar, QTableView, QToolButton, QTreeView,
                               QWidget)

from . import icons, motion, theme, wheel
from .widgets import BOX_ICON, BOX_SIGNS, CELL_PAD

BOX = 16            # px: the check box (its size is set in the style sheet: a Python pixelMetric
                    # here would be asked thousands of times while the window is built, costing start-up time)
CHECK_MS = 100      # the box fills and the mark draws in
LIST_EDGE = 5       # px: an open list's outline and padding on one side (theme.QSS)
LIST_ROWS = 24      # rows an open list shows before it gets a scroll bar (Qt's own 10; it never gets higher than the screen)
DROP_GAP = 2        # px between a drop-down box and its open list
# Windows' own sliding and fading of lists and menus, which Qt copies there: first its picture of the list rolls out, then that vanishes and
# the list itself fades in (``_Opening``). Every list would open twice. Off in this app only.
SYSTEM_EFFECTS = (Qt.UIEffect.UI_AnimateCombo, Qt.UIEffect.UI_AnimateMenu, Qt.UIEffect.UI_FadeMenu)
dress_dialog = None         # set by app/titlebar.py: what every QDialog gets before it first shows
_LIST_PANEL = QStyle.PrimitiveElement.PE_PanelMenu, QStyle.PrimitiveElement.PE_FrameMenu
_BOX_SIGNS = {QStyle.StandardPixmap[f'SP_MessageBox{kind.title()}']: sign for kind, sign in BOX_SIGNS.items()}
MARK = ((0.22, 0.52), (0.42, 0.72), (0.79, 0.29))      # the check mark's three points, as parts of the box


def draw_mark(painter: QPainter, box: QRectF, colour: str, amount: float = 1.0, width: float = 2.2):
    """A check mark inside ``box``; ``amount`` (0-1) draws only the first part of the stroke, as if written."""
    if amount <= 0:
        return
    points = [QPointF(box.left() + x * box.width(), box.top() + y * box.height()) for x, y in MARK]
    first = (points[1] - points[0]).manhattanLength()       # near enough for splitting the stroke
    second = (points[2] - points[1]).manhattanLength()
    length = amount * (first + second)
    pen = QPen(QColor(colour), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if length <= first:
        painter.drawLine(points[0], points[0] + (points[1] - points[0]) * (length / first))
        return
    end = points[1] + (points[2] - points[1]) * min(1.0, (length - first) / second)
    painter.drawPolyline([points[0], points[1], end])


def paint_check(painter: QPainter, rect: QRectF, amount: float, *, hover=False, enabled=True, partial=False):
    """The check box itself: an outlined box that fills with the main colour while ``amount`` goes from 0 to 1."""
    p = theme.PALETTE
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    box = QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5)
    if not enabled:
        fill = theme.mix(p['ground'], p['line'], amount)
        border, mark = p['line'], p['muted']
    else:
        fill = theme.mix(p['field'], p['inverse'], amount)
        border = theme.mix(p['text'] if hover else p['edge'], p['inverse'], amount)
        mark = p['on_inverse']
    painter.setPen(QPen(QColor(border), 1))
    painter.setBrush(QColor(fill))
    theme.box(painter, box, theme.CHECK_CORNER)
    inner = box.adjusted(box.width() * 0.08, box.height() * 0.08, -box.width() * 0.08, -box.height() * 0.08)
    if partial:            # "some of them": a short line
        painter.setPen(QPen(QColor(mark), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        y = inner.center().y()
        painter.drawLine(QPointF(inner.left() + inner.width() * 0.22, y), QPointF(inner.right() - inner.width() * 0.22, y))
    else:
        draw_mark(painter, inner, mark, amount)
    painter.restore()


class ComboItems(QStyledItemDelegate):
    """Items of an open drop-down list: drawn by the style sheet (hover shade, padding), plus a check mark in the main
    colour beside the item that is chosen now."""

    def __init__(self, combo: QComboBox):
        super().__init__(combo)
        self.combo = combo

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        if index.row() == self.combo.currentIndex() and index.parent() == self.combo.rootModelIndex():
            rect = option.rect
            box = QRectF(rect.left() + 10, rect.center().y() - 5.5, 12, 12)
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            draw_mark(painter, box, theme.PALETTE['text'], 1.0, 2.0)
            painter.restore()


def hush(box: QMessageBox):
    """A message box that is about to show makes no Windows alert sound. Qt picks the sound by the box's kind (information, question, error); with
    the same sign set as a plain picture it has no kind."""
    if box.icon() != QMessageBox.Icon.NoIcon:
        box.setIconPixmap(box.iconPixmap())


class AppStyle(QProxyStyle):
    """Fusion with painted check boxes and rounded drop-down lists (see the module text)."""

    def __init__(self):
        super().__init__('Fusion')

    # ---- lists: words 8 px in from both sides of their cell, under the header's ----

    def drawControl(self, element, option, painter, widget=None):
        if (element == QStyle.ControlElement.CE_ItemViewItem and isinstance(widget, (QTableView, QTreeView))
                and not option.features & QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator):
            # (a cell with a check box stays as it is: Qt works out by itself where a click on the box counts)
            super().drawPrimitive(QStyle.PrimitiveElement.PE_PanelItemViewItem, option, painter, widget)
            inside = QStyleOptionViewItem(option)
            inside.rect = option.rect.adjusted(CELL_PAD, 0, -CELL_PAD, 0)
            super().drawControl(element, inside, painter, widget)
            return
        super().drawControl(element, option, painter, widget)

    # ---- message boxes: the app's own signs instead of Qt's glossy ones ----

    def standardIcon(self, kind, option=None, widget=None):
        sign = _BOX_SIGNS.get(kind)
        if sign is None:
            return super().standardIcon(kind, option, widget)
        key, colour = sign
        sharp = widget.devicePixelRatioF() if widget is not None else 1.0
        size = round(BOX_ICON * sharp)              # exactly BOX_ICON px: Qt would stretch a larger picture to its own 48
        pixmap = icons.line_icon(key, theme.PALETTE[colour], BOX_ICON).scaled(
            size, size, mode=Qt.TransformationMode.SmoothTransformation)
        pixmap.setDevicePixelRatio(sharp)
        return QIcon(pixmap)

    # ---- check boxes ----

    def drawPrimitive(self, element, option, painter, widget=None):
        if element in _LIST_PANEL and widget is not None and widget.inherits('QComboBoxPrivateContainer'):
            if any(part.isVisible() for part in widget.children() if part.inherits('QComboBoxPrivateScroller')):
                painter.save()          # a list too long for the screen: its two strips to scroll with need a ground
                painter.setPen(QPen(QColor(theme.PALETTE['edge']), 1))
                painter.setBrush(QColor(theme.PALETTE['raised']))
                theme.box(painter, QRectF(widget.rect()).adjusted(0.5, 0.5, -0.5, -0.5))
                painter.restore()
            return          # else nothing: Qt's own square panel would show round the list's corners
        if element in (QStyle.PrimitiveElement.PE_IndicatorCheckBox,
                       QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck):
            state = option.state
            on = bool(state & QStyle.StateFlag.State_On)
            partial = bool(state & QStyle.StateFlag.State_NoChange)
            amount = 1.0 if partial else self._amount(widget, on) if isinstance(widget, QCheckBox) else float(on)
            size = min(option.rect.width(), option.rect.height(), BOX)
            rect = QRectF(option.rect.x() + (option.rect.width() - size) / 2,
                          option.rect.y() + (option.rect.height() - size) / 2, size, size)
            paint_check(painter, rect, amount, hover=bool(state & QStyle.StateFlag.State_MouseOver),
                        enabled=bool(state & QStyle.StateFlag.State_Enabled), partial=partial)
            return
        super().drawPrimitive(element, option, painter, widget)

    @staticmethod
    def _amount(box: QCheckBox, on: bool) -> float:
        """How far this box is filled now. A change of its state starts a short fill (or empty) animation; the first
        time it is drawn, while it is hidden, or with motion off, it jumps to the end."""
        target = 1.0 if on else 0.0
        known = box.property('check_target')
        shown = box.property('check_shown')
        if known == target:
            return target if shown is None else float(shown)
        box.setProperty('check_target', target)
        if known is None or shown is None or not box.isVisible() or not motion.enabled():
            motion.stop(box, 'check')
            box.setProperty('check_shown', target)
            return target

        def step(value):
            box.setProperty('check_shown', value)
            box.update()
        motion.tween(box, 'check', float(shown), target, step, duration=CHECK_MS)
        return float(shown)

    # ---- polish: rounded lists for drop-downs (Fusion already gives check boxes their hover state) ----

    def polish(self, target):
        result = super().polish(target)
        if isinstance(target, QMessageBox):
            hush(target)
        if isinstance(target, QApplication):        # Qt installs this style (also inside every style sheet change):
            theme.hold_font()                       # the body font stays the app's font (theme.app_font)
            for effect in SYSTEM_EFFECTS:
                target.setEffectEnabled(effect, False)
        elif isinstance(target, QComboBox) and not target.property('round_popup'):
            # Its list is made round when first opened, not here: making every list window now would slow start-up
            target.setProperty('round_popup', True)
            target.setMaxVisibleItems(LIST_ROWS)
            target.installEventFilter(_opener())
            wheel.keep_still(target)
        elif isinstance(target, (QAbstractSpinBox, QTabBar)):
            wheel.keep_still(target)
        elif isinstance(target, QMenu) and not target.isVisible():
            round_menu(target)
        elif isinstance(target, QLabel) and target.inherits('QTipLabel'):    # Qt's tooltip window: new for each tooltip
            round_tip(target)
        elif isinstance(target, QAbstractScrollArea):
            wheel.follow(target)
        elif isinstance(target, QDialog) and dress_dialog is not None:
            dress_dialog(target)                    # the app's own title bar (app/dialogbar.py)
        if _fades(target) and not target.property('hover_fade') and not _embedded(target):
            target.setProperty('hover_fade', True)
            target.installEventFilter(_hover_fade())
        return result


HOVER_FADES = (QPushButton, QLineEdit, QComboBox, QAbstractSpinBox)     # what fades its hover look
TOOL_BUTTON_KINDS = ('navmenu', 'fieldbutton')     # the app's own tool buttons (a property each)


def _fades(widget) -> bool:
    """Does this widget fade its hover look? Every push button and box; a tool button only when it is one of the app's
    own kinds or a tab bar's arrows ."""
    if isinstance(widget, QToolButton):
        return (any(widget.property(kind) for kind in TOOL_BUTTON_KINDS)
                or isinstance(widget.parentWidget(), QTabBar))
    return isinstance(widget, HOVER_FADES)


def _embedded(widget) -> bool:
    """The text box inside an editable drop-down or a number box: its box draws the outline, so it needs no fade."""
    return isinstance(widget, QLineEdit) and isinstance(widget.parentWidget(), (QComboBox, QAbstractSpinBox))


def round_menu(menu: QMenu):
    """Menus ("Export for ▾", right-click menus) get really round corners: a
    frameless, see-through window, so only the style sheet's rounded frame shows, with no square corners around it."""
    if menu.property('round_menu'):
        return
    menu.setProperty('round_menu', True)
    menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
    menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    menu.installEventFilter(_opening())


def round_tip(tip):
    """Tooltips (the boxes that appear when the mouse rests on something) get really round corners too: a see-through window without the system's square shadow, so only the style sheet's rounded frame shows.
    Done while Qt builds the tooltip, before its window exists."""
    if tip.property('round_tip') or tip.isVisible():
        return
    tip.setProperty('round_tip', True)
    tip.setWindowFlags(tip.windowFlags() | Qt.WindowType.NoDropShadowWindowHint)
    tip.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)


class _Opening(QObject):
    """A menu or drop-down list that is being shown fades in; a list is first put under (or over) its box."""

    def eventFilter(self, window, event):
        if event.type() == QEvent.Type.Show:
            anchor = window.property('opens_from')
            if isinstance(anchor, QComboBox):
                drop_from(anchor, window)
            motion.popup_in(window)
        return False


class _HoverFade(QObject):
    """A button's hover colours, or the outline of a text, drop-down or number box, fade in and out over 100 ms at the screen's own rate.
    While they do, the button is painted twice, as it is at rest and as it is under the mouse, and the two are mixed; the style sheet
    knows nothing of it. ``hover_at`` (0-1): how far it is. Not on a checked, pressed or disabled button, nor on a box that has the
    keyboard focus or its list open (their own looks win at once), nor without motion."""

    def eventFilter(self, button, event):
        kind = event.type()
        if kind == QEvent.Type.Paint:
            at = button.property('hover_at')
            return at is not None and _paint_between(button, event, at)
        if kind == QEvent.Type.Enter:
            self.fade(button, 1.0)
        elif kind == QEvent.Type.Leave:
            self.fade(button, 0.0)
        elif kind in (QEvent.Type.MouseButtonPress, QEvent.Type.EnabledChange, QEvent.Type.FocusIn, QEvent.Type.Hide):
            self.finish(button)
        return False

    @staticmethod
    def _own_look(widget) -> bool:
        """Does this widget show a look of its own now, which the hover colours are no part of?"""
        if isinstance(widget, QAbstractButton):
            return widget.isChecked() or widget.isDown()
        if isinstance(widget, QComboBox) and widget.view().isVisible():
            return True                                 # its list is open: its own outline
        return widget.hasFocus()

    def fade(self, button, end: float):
        start = button.property('hover_at')
        start = 1.0 - end if start is None else start
        if not motion.enabled() or not button.isEnabled() or not button.isVisible() or self._own_look(button):
            self.finish(button)
            return

        def step(value):
            button.setProperty('hover_at', value)
            button.update()
        motion.tween(button, 'hover', start, end, step, duration=motion.HOVER * abs(end - start), done=lambda: self.finish(button))

    @staticmethod
    def finish(button):
        motion.stop(button, 'hover')
        if button.property('hover_at') is not None:
            button.setProperty('hover_at', None)
            button.update()


def paint_button(button: QPushButton, focus: bool = True):
    """What a push button's own paintEvent does, except that ``underMouse`` alone says whether the mouse is on it: Qt adds
    whether the mouse has moved there yet, which nobody can change for the length of one picture. ``focus=False``: as if the keyboard
    were elsewhere."""
    option = QStyleOptionButton()
    button.initStyleOption(option)
    option.state &= ~QStyle.StateFlag.State_MouseOver
    if button.underMouse() and button.isEnabled():
        option.state |= QStyle.StateFlag.State_MouseOver
    if not focus:
        option.state &= ~QStyle.StateFlag.State_HasFocus
    painter = QStylePainter(button)
    painter.drawControl(QStyle.ControlElement.CE_PushButton, option)
    painter.end()


def _paint_between(widget, event, at: float) -> bool:
    """Paint ``widget`` part of the way from its resting look to the one under the mouse, on whatever lies under it. It is painted straight
    on that ground both times, so its letters are as sharp as at rest. False: this cannot be done here; it paints itself as always."""
    if not (shiboken6.createdByPython(widget) or type(widget).__name__ == widget.metaObject().className()):
        return False                                    # one of Qt's own kinds that Python cannot ask to paint itself
    painter = QPainter(widget)
    target, to_target = painter.paintEngine().paintDevice(), painter.deviceTransform()
    painter.end()
    if not isinstance(target, QImage):
        return False
    pixels = to_target.mapRect(QRectF(widget.rect())).toAlignedRect().intersected(target.rect())
    place = to_target.inverted()[0].mapRect(QRectF(pixels))
    mouse = widget.testAttribute(Qt.WidgetAttribute.WA_UnderMouse)
    plain = isinstance(widget, QPushButton) and type(widget).paintEvent is QPushButton.paintEvent

    def paint(under_mouse: bool):
        widget.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, under_mouse)
        paint_button(widget) if plain else widget.paintEvent(event)

    def look() -> QImage:
        image = target.copy(pixels)
        image.setDevicePixelRatio(1)
        return image

    def put(image: QImage, opacity: float):             # (with this mode an opacity is a true mix, see-through corners included)
        painter = QPainter(widget)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.setOpacity(opacity)
        painter.drawImage(place, image, QRectF(image.rect()))
        painter.end()
    ground = look()
    try:
        paint(False)
        rest = look()
        put(ground, 1.0)
        paint(True)
    finally:
        widget.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, mouse)
    put(rest, 1.0 - at)
    return True


_shared_opening: _Opening | None = None
_shared_hover: _HoverFade | None = None


def _opening() -> _Opening:
    global _shared_opening
    if _shared_opening is None:
        _shared_opening = _Opening()
    return _shared_opening


def _hover_fade() -> _HoverFade:
    global _shared_hover
    if _shared_hover is None:
        _shared_hover = _HoverFade()
    return _shared_hover


class _Opener(QObject):
    """Rounds a drop-down's list just before it first opens: by mouse or by key (Space, F4, Alt+Down…)."""

    def eventFilter(self, combo, event):
        if event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress):
            combo.removeEventFilter(self)
            round_popup(combo)
        return False


_shared_opener: _Opener | None = None


def _opener() -> _Opener:
    global _shared_opener
    if _shared_opener is None:
        _shared_opener = _Opener()
    return _shared_opener


def drop_from(combo: QComboBox, popup: QWidget):
    """Put an opening list right under its box (over it when there is no room below), never on it. It is as wide as its longest item: the
    room for the check mark makes items wider than the box, and Qt would cut their names short with "…". Wider than the box, it still
    begins where the box begins, or ends where it ends when the window has no more room."""
    view = combo.view()
    view.ensurePolished()
    around = 2 * LIST_EDGE + (view.verticalScrollBar().sizeHint().width() if combo.count() > combo.maxVisibleItems() else 0)
    width = max(combo.width(), view.sizeHintForColumn(0) + around)
    corner, window = combo.mapToGlobal(QPoint(0, 0)), combo.window()
    x = corner.x()
    if x + width > window.mapToGlobal(QPoint(0, 0)).x() + window.width():
        x = corner.x() + combo.width() - width
    screen, below = combo.screen().availableGeometry(), corner.y() + combo.height() + DROP_GAP
    under, over = screen.bottom() + 1 - below, corner.y() - DROP_GAP - screen.top()       # px of room
    goes_over = popup.height() > under and over > under
    high = min(popup.height(), over if goes_over else under)            # (a longer list scrolls)
    popup.setGeometry(x, corner.y() - DROP_GAP - high if goes_over else below, width, high)


def round_popup(combo: QComboBox):
    """Give a drop-down its rounded list (once): frameless, see-through popup window and the ComboItems drawing.
    Called just before its first opening; code that opens a list itself (``showPopup``) can call it first."""
    if isinstance(combo.itemDelegate(), ComboItems):
        return
    combo.setItemDelegate(ComboItems(combo))
    popup = combo.view().window()               # Qt's private popup window around the list
    if popup is not combo.window():
        popup.setWindowFlags(popup.windowFlags() | Qt.WindowType.FramelessWindowHint
                             | Qt.WindowType.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        popup.setProperty('opens_from', combo)
        popup.installEventFilter(_opening())
