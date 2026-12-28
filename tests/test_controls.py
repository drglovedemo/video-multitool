"""The shared controls: one height, the Switch, painted check boxes, drop-down lists and hover fades (core/theme.py,
core/widgets.py, core/style.py). Contrasts: test_look.py."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QLineEdit, QListWidget, QListWidgetItem, QSpinBox)

from core import motion, style, system, theme, widgets

from .test_access import close

pytestmark = pytest.mark.gui
P = theme.PALETTE


# ---------- buttons and inputs ----------

@pytest.fixture
def app_style(qapp):
    """The app's own style (as app.main sets it) with the style sheet; put back afterwards."""
    old_style, old_sheet = qapp.style().name(), qapp.styleSheet()
    qapp.setStyle(style.AppStyle())
    qapp.setStyleSheet(theme.QSS)
    yield qapp
    qapp.setStyleSheet(old_sheet)
    qapp.setStyle(old_style)


def test_buttons_text_boxes_and_drop_downs_share_one_height(qtbot, app_style):
    controls = [widgets.button('Add files…'), widgets.button('Install', role='primary'),
                widgets.button('Clear', role='outlined'), widgets.button('Close', role='icon'),
                QLineEdit('text'), QComboBox()]
    controls[-1].addItems(['Original quality'])
    off = widgets.button('Send to Trim')
    off.setEnabled(False)
    heights = {control.sizeHint().height() for control in controls + [off]}
    if system.IS_WINDOWS:
        assert heights == {28}
    else:
        # GitHub's Mac draws text off screen much larger than a real Mac (32-38 px seen there), so only the
        # lower limit is checked; on a real Mac's smaller text the minimum heights hold them all at 28 (check by eye).
        assert min(heights) >= 28


# ---------- the switch ----------

def test_a_switch_names_itself_and_jumps_without_motion(qtbot):
    switch = widgets.Switch('Animations')
    qtbot.addWidget(switch)
    assert switch.accessibleName() == 'Animations' and switch.isCheckable() and not switch.isChecked()
    assert switch.focusPolicy() == Qt.FocusPolicy.TabFocus
    assert switch.sizeHint().width() > widgets.Switch().sizeHint().width()       # room for its text
    switch.show()
    qtbot.waitExposed(switch)
    switch.setChecked(True)
    assert switch.thumb_position() == 1.0                     # tests run without animation
    assert widgets.Switch('On', checked=True).thumb_position() == 1.0


def test_the_thumb_slides_in_150_ms_and_ends_in_place_when_toggled_quickly(qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    switch = widgets.Switch('Tray')
    qtbot.addWidget(switch)
    switch.show()
    qtbot.waitExposed(switch)
    switch.setChecked(True)
    animation = motion.running(switch, 'thumb')
    assert animation is not None and animation.duration() == motion.QUICK == 150
    animation.setCurrentTime(75)
    assert 0 < switch.thumb_position() < 1
    switch.setChecked(False)                                  # back before it got there: starts from where it is
    again = motion.running(switch, 'thumb')
    again.setCurrentTime(again.duration())
    assert switch.thumb_position() == 0.0 and motion.running(switch, 'thumb') is None


def test_a_hidden_switch_never_animates(qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    switch = widgets.Switch('Hidden')
    qtbot.addWidget(switch)
    switch.setChecked(True)
    assert switch.thumb_position() == 1.0 and motion.running(switch, 'thumb') is None


def test_space_toggles_a_switch_and_its_colours_follow(qtbot, app_style):
    switch = widgets.Switch('Animations')
    qtbot.addWidget(switch)
    switch.show()
    qtbot.waitExposed(switch)
    switch.setFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(switch, Qt.Key.Key_Space)
    assert switch.isChecked()
    image = switch.grab().toImage()
    middle = image.height() // 2
    track = QColor(image.pixel(switch.MARGIN + 6, middle))
    assert close(track, P['inverse'], 12) or close(track, theme.mix(P['inverse'], P['ground'], 0.18), 12)
    switch.setEnabled(False)
    image = switch.grab().toImage()
    assert not close(QColor(image.pixel(switch.MARGIN + 6, middle)), P['inverse'], 30)


# ---------- check boxes ----------

def colours_in(widget) -> set[str]:
    image = widget.grab().toImage()
    return {QColor(image.pixel(x, y)).name() for x in range(image.width()) for y in range(image.height())}


def has(colours, expected, tolerance=6) -> bool:
    return any(close(QColor(colour), expected, tolerance) for colour in colours)


def test_a_ticked_check_box_is_filled_and_shows_a_check_mark(qtbot, app_style):
    box = QCheckBox('Same size')
    qtbot.addWidget(box)
    box.show()
    qtbot.waitExposed(box)
    def middle():                      # a spot inside the box, clear of the mark (the words are ink too)
        image = box.grab().toImage()
        return QColor(image.pixel(4 + style.BOX * 3 // 8, image.height() // 2 - style.BOX // 4))
    assert close(middle(), P['field'], 6)
    box.setChecked(True)
    colours = colours_in(box)
    assert box.property('check_shown') == 1.0                # tests run without animation: no in-between
    assert close(middle(), P['inverse'], 6) and has(colours, P['on_inverse'])  # the box and its mark


def test_a_check_box_fills_in_100_ms_with_motion_on(qtbot, app_style, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    box = QCheckBox('Keep the date')
    qtbot.addWidget(box)
    box.show()
    qtbot.waitExposed(box)
    box.grab()                                                # its first picture: never animated
    assert motion.running(box, 'check') is None
    box.setChecked(True)
    box.grab()                                                # (off screen, Qt paints when asked for a picture)
    animation = motion.running(box, 'check')
    assert animation is not None and animation.duration() == style.CHECK_MS == 100
    animation.setCurrentTime(50)
    assert 0 < box.property('check_shown') < 1
    animation.setCurrentTime(100)
    assert box.property('check_shown') == 1.0


def test_check_boxes_inside_lists_get_the_check_mark_too(qtbot, app_style):
    listing = QListWidget()
    qtbot.addWidget(listing)
    item = QListWidgetItem('Clip 1')
    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
    item.setCheckState(Qt.CheckState.Checked)
    listing.addItem(item)
    listing.resize(240, 80)
    listing.show()
    qtbot.waitExposed(listing)
    colours = colours_in(listing)
    assert has(colours, P['inverse']) and has(colours, P['on_inverse'])


def test_the_check_mark_can_be_drawn_part_way():
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter
    counts = []
    for amount in (0.0, 0.5, 1.0):
        image = QImage(40, 40, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.black)
        painter = QPainter(image)
        style.draw_mark(painter, QRectF(4, 4, 32, 32), '#ffffff', amount)
        painter.end()
        counts.append(sum(QColor(image.pixel(x, y)).red() > 128 for x in range(40) for y in range(40)))
    assert counts[0] == 0 < counts[1] < counts[2]


# ---------- drop-down lists ----------

def test_a_drop_down_opens_as_a_list_wide_enough_for_its_items(qtbot, app_style):
    combo = QComboBox()
    combo.addItems(['Original quality (no re-encoding)', 'Best', 'Small'])
    combo.setCurrentIndex(1)
    combo.setMinimumWidth(10)
    combo.resize(90, 32)
    qtbot.addWidget(combo)
    combo.show()
    qtbot.waitExposed(combo)
    assert not isinstance(combo.itemDelegate(), style.ComboItems)   # nothing is made before it is first opened
    QTest.mouseClick(combo, Qt.MouseButton.LeftButton)                 # opens it
    assert isinstance(combo.itemDelegate(), style.ComboItems)
    popup = combo.view().window()
    assert popup.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert popup.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    qtbot.waitUntil(popup.isVisible)
    try:
        view = combo.view()
        assert view.viewport().width() >= view.sizeHintForColumn(0)       # the longest name is not cut short
        current = view.visualRect(combo.model().index(1, 0))
        image = view.viewport().grab().toImage()
        marks = [QColor(image.pixel(x, y)) for x in range(current.left(), current.left() + 26)
                 for y in range(current.top(), current.bottom())]
        assert any(close(colour, P['inverse'], 20) for colour in marks)   # the check beside the current item
        combo.hidePopup()
        QTest.keyClick(combo, Qt.Key.Key_F4)                           # opening by key works the same way
        qtbot.waitUntil(popup.isVisible)
    finally:
        combo.hidePopup()
    QApplication.processEvents()


def test_a_switch_set_with_its_signals_blocked_still_moves_its_thumb(qtbot):
    """A page showing a remembered setting blocks the signals: the thumb follows anyway."""
    switch = widgets.Switch('Tray', checked=True)
    qtbot.addWidget(switch)
    switch.blockSignals(True)
    switch.setChecked(False)
    switch.blockSignals(False)
    assert switch.thumb_position() == 0.0


def test_a_fold_button_is_quiet_and_its_chevron_turns_when_open(qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    fold = widgets.FoldButton('Advanced')
    qtbot.addWidget(fold)
    assert fold.accessibleName() == 'Advanced' and not fold.icon().isNull()
    fold.show()
    qtbot.waitExposed(fold)
    fold.set_open(True)
    animation = motion.running(fold, 'chevron')
    assert animation is not None and animation.duration() == motion.NORMAL
    animation.setCurrentTime(animation.duration())
    assert fold.angle() == 90 and fold.is_open() and fold.accessibleDescription() == 'Open'
    monkeypatch.setenv(motion.ENV, 'off')
    fold.set_open(False)
    assert fold.angle() == 0 and fold.text() == 'Advanced'


def test_menus_and_lists_light_up_the_item_under_the_mouse(qtbot, app_style):
    """The item under the mouse is clearly lit, in menus and drop-down lists alike."""
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QMenu, QWidget
    holder = QWidget()
    qtbot.addWidget(holder)
    holder.show()
    menu = QMenu(holder)
    for text in ('One', 'Two', 'Three'):
        menu.addAction(text)
    menu.popup(holder.mapToGlobal(QPoint(20, 20)))
    qtbot.waitUntil(menu.isVisible)
    assert menu.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    menu.setActiveAction(menu.actions()[1])
    QApplication.processEvents()
    image = menu.grab().toImage()
    lit, plain = menu.actionGeometry(menu.actions()[1]), menu.actionGeometry(menu.actions()[0])
    assert close(QColor(image.pixel(lit.center().x() + 30, lit.center().y())), P['inverse'], 3)
    assert close(QColor(image.pixel(plain.center().x() + 30, plain.center().y())), P['raised'], 3)
    menu.close()
    assert P['pressed'] in theme.QSS.split('QComboBox QAbstractItemView::item:hover')[1].split('}')[0]


def test_tooltips_are_the_apps_own(qtbot, app_style):
    """The tooltip's window has no frame or shadow of the system's."""
    from PySide6.QtWidgets import QToolTip
    holder = widgets.button('Trim')
    qtbot.addWidget(holder)
    holder.show()
    qtbot.waitExposed(holder)
    QToolTip.showText(holder.mapToGlobal(QPoint(5, 5)), 'Show the full window\nShortcut: Ctrl+Shift+M', holder)
    tips = [w for w in QApplication.topLevelWidgets() if w.inherits('QTipLabel')]
    assert len(tips) == 1
    tip = tips[0]
    assert tip.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert tip.windowFlags() & Qt.WindowType.NoDropShadowWindowHint
    image = tip.grab().toImage()
    assert close(QColor(image.pixel(tip.width() // 2, 2)), P['text'], 3)     # inside: the tooltip's own (ink) shade
    QToolTip.hideText()


def test_text_drop_down_and_number_boxes_fade_their_hover_outline(qtbot, app_style, monkeypatch):
    """The outline brightens (and dims again) over 100 ms, a little with each picture; never over a box with the keyboard focus; at once
    without motion."""
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QHBoxLayout, QWidget
    monkeypatch.setenv(motion.ENV, 'on')
    holder = QWidget()
    qtbot.addWidget(holder)
    row = QHBoxLayout(holder)
    edit, combo, spin, editable = QLineEdit('https://'), QComboBox(), QSpinBox(), QComboBox()
    combo.addItems(['MP4'])
    editable.setEditable(True)
    for box in (edit, combo, spin, editable):
        row.addWidget(box)
    holder.show()
    qtbot.waitExposed(holder)
    assert all(box.property('hover_fade') for box in (edit, combo, spin, editable))     # the app's style gave it
    assert not editable.lineEdit().property('hover_fade')          # inside a box: the box draws the outline

    def outline(box):
        return QColor(box.grab().toImage().pixel(box.width() // 2, 0))

    def colour(part):
        return theme.mix(P['edge'], P['text'], part)

    def go(box, ms):
        """This many ms into the fade: how far it is."""
        motion.running(box, 'hover').setCurrentTime(ms)
        return box.property('hover_at')

    fade = style._hover_fade()
    assert close(outline(edit), P['edge'], 3)
    edit.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, True)      # as if the mouse came
    fade.eventFilter(edit, QEvent(QEvent.Type.Enter))
    assert motion.running(edit, 'hover').duration() == motion.HOVER == 100
    assert close(outline(edit), P['edge'], 3)                       # it begins where it was
    seen = []
    for ms in (10, 20, 40, 70):
        seen.append(go(edit, ms))
        assert close(outline(edit), colour(seen[-1]), 4)
    assert seen == sorted(set(seen)) and 0 < seen[0] and seen[-1] < 1
    motion.running(edit, 'hover').setCurrentTime(100)
    assert edit.property('hover_at') is None and close(outline(edit), P['text'], 3)      # the style sheet's :hover
    edit.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, False)
    fade.eventFilter(edit, QEvent(QEvent.Type.Leave))
    assert close(outline(edit), P['text'], 3)
    at = go(edit, 30)
    assert 0 < at < 1 and close(outline(edit), colour(at), 4)
    motion.running(edit, 'hover').setCurrentTime(100)
    assert edit.property('hover_at') is None and close(outline(edit), P['edge'], 3)
    for box in (combo, spin):                                       # the same for the other two kinds
        fade.eventFilter(box, QEvent(QEvent.Type.Leave))
        at = go(box, 30)
        assert 0 < at < 1 and close(outline(box), colour(at), 4)
        fade.eventFilter(box, QEvent(QEvent.Type.FocusIn))         # clicked into: its own look at once
        assert box.property('hover_at') is None and motion.running(box, 'hover') is None
    edit.hasFocus = lambda: True                                    # typing in it: its own outline stays
    fade.eventFilter(edit, QEvent(QEvent.Type.Enter))
    assert edit.property('hover_at') is None and motion.running(edit, 'hover') is None
    del edit.hasFocus
    monkeypatch.setenv(motion.ENV, 'off')                           # no motion: no steps
    fade.eventFilter(combo, QEvent(QEvent.Type.Enter))
    assert combo.property('hover_at') is None and motion.running(combo, 'hover') is None


@pytest.mark.parametrize('look', ['monitors', 'monochrome'])
@pytest.mark.parametrize('role', ['line', 'outlined', 'menu', 'primary', 'main', 'segment', 'words'])
def test_the_fade_begins_and_ends_with_the_very_look_of_the_button(qtbot, app_style, monkeypatch, look, role):
    """Pixel by pixel, letters included, and in the middle nothing is lighter or darker than both looks."""
    from PySide6.QtCore import QEvent, QPoint, QPointF
    from PySide6.QtGui import QEnterEvent, QImage, QMouseEvent, QRegion
    from PySide6.QtWidgets import QApplication, QPushButton, QWidget
    before = theme.look().key
    theme.apply('dark', look=look)
    try:
        holder = QWidget()
        qtbot.addWidget(holder)
        button = QPushButton('Add files…', holder)
        button.setProperty('role', role)
        holder.resize(200, 60)
        button.move(20, 10)
        holder.show()

        def seen():
            image = QImage(holder.size(), QImage.Format.Format_RGB32)
            image.fill(QColor(P['ground']))
            holder.render(image, QPoint(0, 0), QRegion(holder.rect()), QWidget.RenderFlag.DrawChildren)
            return image
        rest = seen()
        monkeypatch.setenv(motion.ENV, 'off')
        at, none = QPointF(12, 12), Qt.MouseButton.NoButton
        QApplication.sendEvent(button, QEnterEvent(at, at, at))
        QApplication.sendEvent(button, QMouseEvent(QEvent.Type.MouseMove, at, at, none, none, Qt.KeyboardModifier.NoModifier))
        over = seen()                                   # as Qt itself paints it
        assert over != rest
        button.setProperty('hover_at', 0.0)
        assert seen() == rest
        button.setProperty('hover_at', 1.0)
        assert seen() == over
        button.setProperty('hover_at', 0.5)
        half = seen()
        assert button.underMouse()
        for x in range(0, holder.width(), 3):
            for y in range(0, holder.height(), 2):
                a, b, c = (QColor(image.pixel(x, y)).red() for image in (rest, over, half))
                assert min(a, b) - 1 <= c <= max(a, b) + 1 and abs(c - (a + b) / 2) <= 2
    finally:
        theme.apply('dark', look=before)


def test_every_button_in_the_window_fades_its_hover_look(qtbot, app_style, monkeypatch):
    from PySide6.QtWidgets import QAbstractButton, QFileDialog, QPushButton, QToolButton
    from app.window import MainWindow
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    buttons = win.findChildren(QAbstractButton)
    for button in buttons:
        button.ensurePolished()
    missing = [f'{type(b).__name__} {b.text() or b.accessibleName()!r}' for b in buttons
               if isinstance(b, (QPushButton, QToolButton)) and not b.property('hover_fade')]
    assert missing == []
    from app.look_cards import LookCard                  # (its own fade: tests/test_look_cards.py)
    kinds = {b.metaObject().className() for b in buttons
             if not isinstance(b, (QPushButton, QToolButton, widgets.Switch, QCheckBox, LookCard))}
    assert kinds <= {'QTableCornerButton'}, kinds        # a new kind of button needs its own fade (Qt's table corner is
                                                         # the headers' empty corner, not a button anyone sees)


def test_a_switch_fades_its_hover_colours(qtbot, app_style, monkeypatch):
    from PySide6.QtCore import QEvent, QPoint, QPointF
    from PySide6.QtGui import QEnterEvent
    monkeypatch.setenv(motion.ENV, 'on')
    switch = widgets.Switch('Animations')
    qtbot.addWidget(switch)
    switch.show()
    qtbot.waitExposed(switch)
    point = QPointF(5, 5)
    switch.enterEvent(QEnterEvent(point, point, point))
    animation = motion.running(switch, 'hover')
    assert animation.duration() == motion.HOVER == 100 and switch.hover_amount() < 1.0
    animation.setCurrentTime(animation.duration())
    assert switch.hover_amount() == 1.0
    switch.leaveEvent(QEvent(QEvent.Type.Leave))
    motion.running(switch, 'hover').setCurrentTime(100)
    assert switch.hover_amount() == 0.0
    monkeypatch.setenv(motion.ENV, 'off')                              # without motion it jumps
    switch.enterEvent(QEnterEvent(point, point, point))
    assert switch.hover_amount() == 1.0 and motion.running(switch, 'hover') is None
