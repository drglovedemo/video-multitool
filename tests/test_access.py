"""Keyboard focus and screen-reader names shared by every page. Contrasts: test_look.py.

Focus rings and colours are checked on pictures of real widgets drawn with the
app's style sheet (hidden windows). Keys are sent to the widget that has the focus, never to the real keyboard.
"""
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QRegion
from PySide6.QtWidgets import (QAbstractButton, QApplication, QCheckBox, QComboBox, QFileDialog, QLabel, QProgressBar, QPushButton,
                               QSlider, QTabBar, QTreeWidget, QWidget)

from app.window import MainWindow
from core import theme, widgets
from core.widgets import EmptyHint, keeps_key
from tests.pages import using

pytestmark = pytest.mark.gui


P = theme.PALETTE


# ---------- pictures of real widgets ----------

@pytest.fixture
def styled(qapp):
    old = qapp.styleSheet()
    qapp.setStyle('Fusion')
    qapp.setStyleSheet(theme.QSS)
    yield qapp
    qapp.setStyleSheet(old)


def picture(widget):
    return widget.grab().toImage()


def strongest_pixel(image, background):
    """The colour in the picture that differs most from the background: the middle of a letter's stroke. See-through
    pixels (a label has no background of its own) are the background, not black."""
    bg = QColor(background)
    best, best_distance = None, -1
    for y in range(image.height()):
        for x in range(image.width()):
            colour = image.pixelColor(x, y)
            if colour.alpha() < 250:
                continue
            distance = (abs(colour.red() - bg.red()) + abs(colour.green() - bg.green())
                        + abs(colour.blue() - bg.blue()))
            if distance > best_distance:
                best, best_distance = colour, distance
    return best


def close(colour: QColor, expected: str, tolerance=8) -> bool:
    other = QColor(expected)
    return max(abs(colour.red() - other.red()), abs(colour.green() - other.green()),
               abs(colour.blue() - other.blue())) <= tolerance


def test_empty_table_hint_is_drawn_in_the_readable_secondary_colour(qtbot, styled):
    tree = QTreeWidget()
    tree.setHeaderLabels(['Name'])
    widgets.style_table(tree)
    EmptyHint(tree, 'Add videos to see them here.')
    qtbot.addWidget(tree)
    tree.resize(500, 200)
    tree.show()
    qtbot.waitExposed(tree)
    hint = tree.findChild(EmptyHint)
    assert close(strongest_pixel(picture(hint), P['ground']), P['muted'])


def test_a_warning_label_is_drawn_in_the_warning_colour(qtbot, styled):
    warning = widgets.label('Warning: the output is shorter than the original.', 'warning')
    qtbot.addWidget(warning)
    warning.show()
    qtbot.waitExposed(warning)
    assert close(strongest_pixel(picture(warning), P['ground']), P['warning'])


def ring_colour(widget, x=0):
    """The colour ``x`` px from the middle of the widget's left edge, on the window's own ground."""
    image = QImage(widget.size(), QImage.Format.Format_RGB32)
    image.fill(QColor(P['ground']))
    widget.render(image, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
    return QColor(image.pixel(x, image.height() // 2))


def focused_picture(qtbot, widget):
    window = widget.window()
    window.show()
    qtbot.waitExposed(window)
    widgets._key_guard()._use_keys(True)                       # as after the Tab key
    widget.setFocus(Qt.FocusReason.TabFocusReason)
    QApplication.processEvents()
    assert QApplication.focusWidget() is widget
    return widget


@pytest.mark.parametrize('role', [None, 'primary', 'outlined', 'line', 'main', 'icon'])
def test_a_button_has_a_visible_ring_with_keyboard_focus_and_does_not_change_size(qtbot, styled, role):
    box = QPushButton()                 # a window of its own so the button can take the focus
    qtbot.addWidget(box)
    button = widgets.button('Open folder', None, role)
    button.setParent(box)
    box.resize(200, 80)
    button.move(20, 20)
    box.show()
    qtbot.waitExposed(box)
    before_size, before = button.sizeHint(), picture(button)
    focused_picture(qtbot, button)
    assert picture(button) != before
    if role in ('main', 'primary'):
        assert close(ring_colour(button, theme.RING), P['on_inverse'])      # inside the filled button
    else:
        assert close(ring_colour(button), P['text'])
    assert button.sizeHint() == before_size           # the ring uses space the border and padding already had


def test_the_parts_of_a_choice_show_the_ring_too(qtbot, styled):
    switch = widgets.Segmented([('a', 'Exact'), ('b', 'Lossless')], 'a')
    qtbot.addWidget(switch)
    switch.show()
    qtbot.waitExposed(switch)
    for key, x, colour in (('a', theme.RING_LOW, 'on_inverse'), ('b', 2, 'text')):       # the chosen one inside its fill, the other on its edge
        item = switch.buttons[key]
        focused_picture(qtbot, item)
        assert close(ring_colour(item, x), P[colour]), key


def test_check_boxes_text_boxes_and_lists_show_where_the_focus_is(qtbot, styled):
    box = QCheckBox('Keep the date')
    qtbot.addWidget(box)
    before = ring_colour(box, 0)
    focused_picture(qtbot, box)
    assert close(ring_colour(box, 0), P['text']) and not close(before, P['text'])
    tree = QTreeWidget()
    widgets.style_table(tree)
    qtbot.addWidget(tree)
    tree.resize(300, 150)
    before = ring_colour(tree, 0)
    focused_picture(qtbot, tree)
    assert close(ring_colour(tree, 0), P['text']) and not close(before, P['text'])


@using('convert')
def test_buttons_take_focus_from_the_tab_key_only(qtbot, window):
    assert widgets.button('x').focusPolicy() == Qt.FocusPolicy.TabFocus
    switch = widgets.Segmented([('a', 'A'), ('b', 'B')])
    assert switch.buttons['a'].focusPolicy() == Qt.FocusPolicy.TabFocus
    assert all(shown.button.focusPolicy() == Qt.FocusPolicy.TabFocus for shown in window.tabs.pages if shown.button)
    # a text box still takes the focus from a click: typing needs that
    assert window.tool_widgets['convert'].command.fit.focusPolicy() == Qt.FocusPolicy.StrongFocus


# ---------- which control keeps a plain key ----------

@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    win.activateWindow()
    qtbot.waitExposed(win)
    return win


def set_keyboard_mode(window, on):
    window.setAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange, on)


def test_keeps_key_decides_which_control_owns_space_and_the_arrows(qtbot, window):
    button, combo, slider, tabs = QPushButton('b'), QComboBox(), QSlider(Qt.Orientation.Horizontal), QTabBar()
    for item in (button, combo, slider, tabs):
        item.setParent(window)
    set_keyboard_mode(window, False)
    assert not keeps_key(button, Qt.Key.Key_Space) and not keeps_key(combo, Qt.Key.Key_Space)   # mouse / start-up focus
    assert keeps_key(slider, Qt.Key.Key_Left) and keeps_key(slider, Qt.Key.Key_Right) and keeps_key(tabs, Qt.Key.Key_Right)
    assert not keeps_key(slider, Qt.Key.Key_Space)             # a slider does not use Space
    set_keyboard_mode(window, True)
    assert keeps_key(button, Qt.Key.Key_Space) and keeps_key(combo, Qt.Key.Key_Space)
    assert keeps_key(button, Qt.Key.Key_Left)                   # the arrows move the focus from button to button
    set_keyboard_mode(window, False)
    assert not keeps_key(button, Qt.Key.Key_Left)               # but not for a button the mouse clicked


@using('convert')
def test_a_mouse_click_ends_keyboard_mode_so_space_is_free_again(qtbot, window):
    box = window.tool_widgets['convert'].command.fit
    set_keyboard_mode(window, True)
    qtbot.mouseClick(box, Qt.MouseButton.LeftButton)
    assert not window.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)
    window.bottom_bar.button.setFocus(Qt.FocusReason.OtherFocusReason)      # still the focused button from earlier
    assert not keeps_key(window.bottom_bar.button, Qt.Key.Key_Space)


@using('convert')
def test_a_text_box_keeps_its_own_keys_and_a_window_shortcut_never_takes_ctrl_keys(qtbot, window):
    assert not keeps_key(window.tool_widgets['convert'].command.fit, Qt.Key.Key_Space)   # Qt's own rule handles text boxes
    # the guard only watches plain keys: Ctrl+number shortcuts still switch pages from any focused control
    window.tool_widgets['convert'].command.fit.setFocus()
    from PySide6.QtGui import QKeySequence
    combo = QKeySequence('Ctrl+2')[0]
    qtbot.keyClick(window.tool_widgets['convert'].command.fit, combo.key(), combo.keyboardModifiers())
    qtbot.keyRelease(window, Qt.Key.Key_Control)
    assert window.tabs.current() == [number for number, shown in enumerate(window.tabs.pages) if shown.button][1]


# ---------- the Activity drawer and the keyboard ----------

@using('convert')
def test_opening_activity_with_the_keyboard_moves_the_focus_in_and_closing_gives_it_back(qtbot, window):
    box = window.tool_widgets['convert'].command.fit
    box.setFocus()
    set_keyboard_mode(window, True)
    window.toggle_drawer()
    assert window.drawer.isVisible() and QApplication.focusWidget() is window.drawer.tree
    window.toggle_drawer()
    assert not window.drawer.isVisible() and QApplication.focusWidget() is box


def test_escape_closes_activity_from_inside_it_and_the_focus_goes_back_to_the_button(qtbot, window):
    button = window.bottom_bar.button
    button.setFocus(Qt.FocusReason.TabFocusReason)
    set_keyboard_mode(window, True)
    window.toggle_drawer()
    assert QApplication.focusWidget() is window.drawer.tree
    qtbot.keyClick(window.drawer.tree, Qt.Key.Key_Escape)
    assert not window.drawer.isVisible() and QApplication.focusWidget() is button


@using('convert')
def test_activity_does_not_grab_the_focus_when_the_mouse_opens_it(qtbot, window):
    box = window.tool_widgets['convert'].command.fit
    box.setFocus()
    set_keyboard_mode(window, False)
    window.toggle_drawer()
    assert window.drawer.isVisible() and QApplication.focusWidget() is box
    window.toggle_drawer()
    assert QApplication.focusWidget() is box


# ---------- names for screen readers ----------

def test_settings_controls_have_names_and_their_labels_point_at_them(qtbot, window):
    page = window.settings_page
    assert page.files.output.accessibleName() == 'Output folder'
    for name in ('ffmpeg', 'ffprobe'):
        assert page.advanced.paths[name].accessibleName() == f'Where {name} is'
    browse = {button.accessibleName() for button in page.findChildren(QAbstractButton)}
    assert {'Choose the file of ffmpeg', 'Choose the file of ffprobe', 'Choose the output folder',
            'Open the output folder', 'Check the programs again', 'Refresh the list of created files'} <= browse
    assert page.advanced.parallel_files.accessibleName() == 'Videos at once'
    assert page.advanced.test_suite.accessibleName() == 'Which tests to run'
    assert page.files.table.accessibleName() == 'Files created in this output folder'
    buddies = {label.text(): label.buddy() for label in page.findChildren(QLabel) if label.buddy()}
    assert buddies['ffmpeg'] is page.advanced.paths['ffmpeg'] and buddies['Videos at once'] is page.advanced.parallel_files
    assert buddies['Test'] is page.advanced.test_suite


def test_program_check_results_say_which_program_they_belong_to(qtbot, window):
    page = window.settings_page
    page.advanced.show_programs(page.advanced._check_number, {'ffmpeg': (True, 'ffmpeg 7.1'), 'ffprobe': (False, 'not found')})
    assert page.advanced.status['ffmpeg'].accessibleName() == 'ffmpeg: found, ffmpeg 7.1'
    assert page.advanced.status['ffprobe'].accessibleName() == 'ffprobe: problem: not found'


def test_each_activity_job_has_its_own_cancel_and_progress_names(qtbot, window):
    first = window.jobs.submit('Convert 12 videos', 'Convert', lambda job: None, start=False,
                              ask_before_close=False)
    second = window.jobs.submit('Save 3 parts', 'Trim', lambda job: None, start=False,
                              ask_before_close=False)
    panel = window.drawer.panel
    names = {}
    for job in (first, second):
        item = panel.items[job]
        names[job.title] = (panel.cancel_button(job).accessibleName(),
                            panel.tree.itemWidget(item, 2).findChildren(QProgressBar)[0].accessibleName())
    assert names['Convert 12 videos'] == ('Cancel job: Convert 12 videos',
                                                  'Progress of Convert 12 videos')
    assert names['Save 3 parts'][0] == 'Cancel job: Save 3 parts'
    assert panel.tree.accessibleName() == 'Jobs' and window.log_view.accessibleName() == 'Log'
    assert window.drawer.tabs.accessibleName() == 'Activity'
    assert all(tab_widget.accessibleName() for tab_widget in window.drawer.findChildren(QAbstractButton))


def test_the_activity_button_says_whether_the_drawer_is_shown_without_the_arrow_sign(qtbot, window):
    button = window.bottom_bar.button
    assert button.accessibleName().endswith('hidden') and button.property('open') is False
    window.toggle_drawer()
    # open = the lit button, no ▾ sign in the words
    assert button.accessibleName().endswith('shown') and button.property('open') is True and '▾' not in button.text()
    window.jobs.submit('Check', 'Convert', lambda job: None, start=False,
                              ask_before_close=False)
    window.bottom_bar.refresh()
    assert button.accessibleName() == 'Activity, hidden' or button.accessibleName().startswith('Activity')


def read_out(bar, monkeypatch) -> list[str]:
    """What a screen reader is told from here on, without one running."""
    from PySide6.QtGui import QAccessible
    from app import activity
    heard = []

    class Reader:
        Event = QAccessible.Event
        isActive = staticmethod(lambda: True)
        updateAccessibility = staticmethod(lambda event: heard.append(bar.text.text()))
    monkeypatch.setattr(activity, 'QAccessible', Reader)
    return heard


def test_a_finished_job_or_new_message_is_announced_once(qtbot, window, monkeypatch):
    bar = window.bottom_bar
    alerts = read_out(bar, monkeypatch)
    bar.show_message('Saved 3 files.')
    bar.refresh()
    bar.refresh()
    assert alerts == ['Saved 3 files.']                       # refreshing again says nothing new
    bar.show_message('Saved 3 files.')                         # the same words from a new action: heard again
    assert len(alerts) == 2
    bar.show_message('')
    assert len(alerts) == 2                                    # nothing to say


def test_a_message_can_be_shown_without_the_alert_sound(qtbot, window, monkeypatch):
    """The start-up "Ready" must not make Windows play its alert sound, but the next message still does."""
    bar = window.bottom_bar
    alerts = read_out(bar, monkeypatch)
    bar.show_message('Ready', announce=False)
    bar.refresh()
    assert bar.text.text() == 'Ready' and alerts == []
    bar.show_message('Saved 3 files.')
    assert alerts == ['Saved 3 files.']


def test_the_startup_ready_message_makes_no_alert(qtbot, window, monkeypatch):
    bar = window.bottom_bar
    alerts = read_out(bar, monkeypatch)
    window.check_programs()
    if bar.text.text() == 'Ready':                             # only when the programs are installed
        assert alerts == []


def test_nothing_is_announced_while_a_job_is_running(qtbot, window, monkeypatch):
    bar = window.bottom_bar
    alerts = read_out(bar, monkeypatch)
    job = window.jobs.submit('Long job', 'Convert', lambda job: None, start=False,
                              ask_before_close=False)
    job.state = 'Running'
    for percent in (10, 20, 30):
        job.progress = percent
        bar.refresh()
    assert alerts == []
