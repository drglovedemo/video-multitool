"""The app's own scenes for ``design/shots_qt.py``: Settings, Activity, a problem, the setup window. Pages bring theirs in
``tools/<id>/tests/scenes.py``."""
from __future__ import annotations

PLANNED = [('convert', 'Convert', 'Convertir', 10, 'video'), ('trim', 'Trim', 'Recortar', 20, 'video'),
           ('song_video', 'Song to video', 'Canción a video', 30, 'video'), ('gifs', 'GIFs & frames', 'GIF y cuadros', 40, 'video'),
           ('player', 'Player', 'Reproductor', 50, 'video'), ('library', 'Library', 'Biblioteca', 60, 'video'),
           ('adjust', 'Adjust', 'Ajustar', 70, 'video'), ('join', 'Join', 'Unir', 80, 'video'),
           ('subtitles', 'Subtitles', 'Subtítulos', 90, 'video'), ('qr', 'QR codes', 'Códigos QR', 10, 'extras'),
           ('images', 'Image converter', 'Convertir imágenes', 20, 'extras'), ('private_info', 'Remove private info', 'Quitar datos privados', 30, 'extras'),
           ('palette', 'Colour palette', 'Paleta de colores', 40, 'extras'),
           ('size_calc', 'Size calculator', 'Calculadora de tamaño', 50, 'extras')]


def fake_pages():
    """Every planned page in the menu; the ones that do not exist yet as empty stand-ins."""
    from PySide6.QtWidgets import QWidget

    from app import registry
    from core import language
    from core.toolkit import ToolSpec

    class StandIn(QWidget):
        def __init__(self, _ctx):
            super().__init__()

    real = {loaded.name: loaded for loaded in registry.discover()}
    real_class = registry.widget_class
    spanish = language.current() == language.SPANISH
    listed = [real.get(name) or registry.LoadedTool(name, ToolSpec(
        id=name, title=es if spanish else en, order=order, widget='stand-in', section=section))
        for name, en, es, order, section in PLANNED]
    registry.discover = lambda: listed
    registry.widget_class = lambda spec: StandIn if spec.widget == 'stand-in' else real_class(spec)


def settings_page(window, _temp):
    window.show_tool('settings')
    window.settings_page.home()
    _answered(window.settings_page)


def _answered(page):
    """The programs have said their versions, and the list of files is there."""
    from design import clips
    clips.wait_for(lambda: page.advanced.missing is not None and page.files.created_count.text())


def _section(key: str):
    def scene(window, _temp):
        settings_page(window, _temp)
        window.settings_page.overview.open(key)
        for fold in window.settings_page.overview.bodies[key].findChildren(_fold_row()):
            fold.set_open(True)
        shown = _photo(_whole(window.settings_page.scroll), window.settings_page.overview.bodies[key].findChildren(_fold_row()))
        window.settings_page.home()
        return shown
    return scene


def _fold_row():
    from core.widgets import FoldRow
    return FoldRow


def settings_section(window, _temp):
    """One section in the window."""
    settings_page(window, _temp)
    window.settings_page.overview.open('player')


def settings_find(window, _temp):
    from core import language
    settings_page(window, _temp)
    window.settings_page.overview.box.setText('modo oscuro' if language.current() == language.SPANISH else 'dark mode')


def settings_find_many(window, _temp):
    from core import language
    settings_page(window, _temp)
    window.settings_page.overview.box.setText('iniciar' if language.current() == language.SPANISH else 'start')


def settings_find_nothing(window, _temp):
    settings_page(window, _temp)
    window.settings_page.overview.box.setText('karaoke')


def settings_missing(window, _temp):
    """ffprobe is not there."""
    settings_page(window, _temp)
    advanced = window.settings_page.advanced
    advanced.show_programs(advanced._check_number, {'ffmpeg': (True, '8.0'), 'ffprobe': (False, 'Not found. Click Install, or choose its file with Browse…')})
    page = window.settings_page
    page.home()
    advanced._check_number += 1


def activity(window, _temp):
    """Activity with a job that is done and one that failed."""
    from core.errors import MultitoolError
    window.tabs.open(0)

    def good(job):
        return 'Saved beach.mp4, 118 MB'

    def bad(job):
        raise MultitoolError('The disk is full. Free some space and try again.')
    for title, work in (('Convert beach.mov', good), ('Convert birthday.mov', bad)):
        window.jobs.submit(title, 'convert', work)
    window.open_drawer()


def tab_pulled(window, _temp):
    """A tab in the hand, half-way to the front. (Whatever opens a page next puts it back.)"""
    from tests.tab_hand import Hand
    window.show_tool('convert')
    bar, hand = window.tabs, Hand(window.tabs)
    pulled = bar.seen_line()[-1]
    hand.press(bar.pages[pulled].button)
    hand.to(bar.pages[pulled].button.x() // 2)


def tab_let_go(window, _temp):
    """The same tab in its new place, the first."""
    window.settings.set('tab_order', None)
    window.tabs.open(window.tabs.seen_line()[-1])
    window.tabs.move_page(window.tabs.current(), 0)


def tab_menu(window, _temp):
    """Its right-click menu."""
    window.settings.set('tab_order', None)
    bar = window.tabs
    return bar.ask_about(bar.pages[bar.line[1]].button, None)


def problem(window, _temp):
    """A page that could not be loaded."""
    from app.window import ToolError
    page = ToolError('Convert', 'Traceback (most recent call last):\n  File "tools/convert/tool.py", line 3\nImportError: core.gone')
    page.resize(window.size())
    return page


def update_ready(window, _temp):
    """The quiet line over the bottom bar: a new version waits for the restart."""
    from tests.test_layout import _Ready

    from app.update import panel
    window.show_tool('convert')
    panel.show_line(window.strip, _Ready(window))


def setup(window, _temp):
    """The first start: choosing the language."""
    return window.settings_page.open_setup()


def setup_programs(window, _temp):
    return window.settings_page.open_setup(language_step=False)


def _whole(scroll):
    from PySide6.QtWidgets import QApplication
    content = scroll.widget()
    scroll.setWidgetResizable(False)
    content.resize(scroll.viewport().width(), content.layout().heightForWidth(scroll.viewport().width()))
    for _ in range(4):
        QApplication.processEvents()
    picture = _bare(content)
    scroll.setWidgetResizable(True)
    return picture


def _bare(widget):
    """The widget on the window's own ground, also where it paints nothing itself."""
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QColor, QPixmap, QRegion
    from PySide6.QtWidgets import QWidget

    from core import theme
    picture = QPixmap(widget.size())
    picture.fill(QColor(theme.PALETTE['ground']))
    widget.render(picture, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)
    return picture


def _photo(picture, folds=()):
    from PySide6.QtWidgets import QLabel
    for fold in folds:
        fold.set_open(False)
    shown = QLabel()
    shown.setPixmap(picture)
    shown.resize(picture.deviceIndependentSize().toSize())
    return shown


def setup_look(window, _temp):
    """The first start: the second step."""
    setup = window.settings_page.open_setup()
    setup.language_continue.click()
    return setup


def setup_options(window, _temp):
    """The first start: the third step."""
    setup = window.settings_page.open_setup()
    setup.language_continue.click()
    setup.look_step.go_on.click()
    return setup


def controls(window, _temp):
    """Every kind of control in every state it can have, on one sheet: what the style sheet does to each of them."""
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QColor, QEnterEvent, QHoverEvent, QMouseEvent, QPainter, QPixmap
    from PySide6.QtWidgets import QApplication, QCheckBox, QFrame, QLabel, QLineEdit, QMenu, QPlainTextEdit, QSlider, QTabBar, QTableWidget, QWidget

    from core import theme, widgets
    from core.stepper import Stepper
    from core.widgets import MenuButton, Segmented, Switch, button, label
    host = QWidget(window)
    host.setGeometry(0, 0, 900, 700)
    host.show()
    window.activateWindow()

    def marked(widget, **more):
        for name, value in more.items():
            widget.setProperty(name, value)
        return widget

    def table():
        made = QTableWidget(3, 2)
        made.setHorizontalHeaderLabels(['Name', 'Length'])
        made.selectRow(1)
        made.setFixedSize(260, 130)
        return made

    def tabs():
        made = QTabBar()
        made.addTab('Jobs')
        made.addTab('Log')
        return made

    def menu():
        made = QMenu(host)
        for words in ('First', 'Second'):
            made.addAction(words)
        made.addSeparator()
        made.addAction('Off').setEnabled(False)
        made.setActiveAction(made.actions()[0])
        return made

    def combo():
        from PySide6.QtWidgets import QComboBox
        made = QComboBox()
        made.addItems(['First', 'Second'])
        return made

    def slider():
        made = QSlider(Qt.Orientation.Horizontal)
        made.setValue(40)
        made.setFixedWidth(160)
        return made
    kinds = [lambda role=role: button(str(role), role=role) for role in (None, 'outlined', 'line', 'menu', 'main', 'primary', 'words')]
    kinds += [lambda: button('', role='icon', icon='gear'), lambda: button('Icon', role='outlined', icon='folder'),
              lambda: marked(button('low'), low='true'), lambda: marked(button('Stop', role='line'), strong='true'),
              lambda: marked(button('open'), open='true'), lambda: MenuButton('MP4', 'menu'),
              lambda: Segmented([('a', 'Exact'), ('b', 'Lossless')]), lambda: Segmented([('a', 'Smaller'), ('b', 'As it is')], big=True),
              lambda: QLineEdit('words'), lambda: marked(QLineEdit('2:10'), big='true'), lambda: marked(QLineEdit('wrong'), error='true'),
              lambda: marked(QLineEdit('0:02'), role='figures'), combo, Stepper, slider, lambda: QCheckBox('Check'),
              lambda: Switch('Switch', True), lambda: Switch('Switch'), lambda: QPlainTextEdit('Some words'), table, tabs, menu]
    kinds += [lambda role=role: label(f'{role} 0:12', role) for role in ('big_title', 'title', 'heading', 'strong', 'problem', 'dim', 'small', 'data', 'figures',
                                                                        'clock', 'error')]
    kinds += [lambda kind=kind: marked(QLabel(kind), kind=kind) for kind in ('percent', 'row', 'strong')]

    def frame(**more):
        made = marked(QFrame(host), **more)
        made.setFixedSize(120, 40)
        return made
    kinds += [lambda: frame(role='drop'), lambda: frame(role='divider')]

    def under_mouse(widget):
        at = QPointF(9, 9)
        widget.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, True)
        QApplication.sendEvent(widget, QEnterEvent(at, at, at))
        QApplication.sendEvent(widget, QHoverEvent(QEvent.Type.HoverEnter, at, at, QPointF(-1, -1)))
        QApplication.sendEvent(widget, QMouseEvent(QEvent.Type.MouseMove, at, at, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
                                                   Qt.KeyboardModifier.NoModifier))

    def part(widget):
        return widget.buttons['a'] if isinstance(widget, Segmented) else widget
    states = {
        'rest': lambda widget: None,
        'hover': lambda widget: under_mouse(part(widget)),
        'down': lambda widget: hasattr(part(widget), 'setDown') and part(widget).setDown(True),
        'checked': lambda widget: hasattr(part(widget), 'setCheckable') and (part(widget).setCheckable(True), part(widget).setChecked(True)),
        'off': lambda widget: widget.setEnabled(False),
        'keyboard': lambda widget: part(widget).setFocus(Qt.FocusReason.TabFocusReason),
        'keyboard, checked': lambda widget: (states['checked'](widget), states['keyboard'](widget))}
    shots = []
    widgets._key_guard()._use_keys(True)        # as after Tab: only then a button shows that it has the focus
    for make in kinds:
        row = []
        for change in states.values():
            widget = make()
            if widget.parentWidget() is None:
                widget.setParent(host)
            widget.adjustSize()
            if widget.isWindow():
                widget.resize(widget.sizeHint())
            else:
                widget.show()
            change(widget)
            for _ in range(3):
                QApplication.processEvents()
            row.append(_bare(widget))
            widget.clearFocus()
            widget.hide()
            widget.deleteLater()
        shots.append(row)
    wide = [max(row[number].width() for row in shots) + 16 for number in range(len(states))]
    sheet = QPixmap(sum(wide) + 16, sum(max(one.height() for one in row) + 12 for row in shots) + 12)
    sheet.fill(QColor(theme.PALETTE['ground']))
    painter, y = QPainter(sheet), 12
    for row in shots:
        x = 16
        for number, one in enumerate(row):
            painter.drawPixmap(x, y, one)
            x += wide[number]
        y += max(one.height() for one in row) + 12
    painter.end()
    widgets._key_guard()._use_keys(False)
    host.deleteLater()
    return _photo(sheet)


def _from_downloads(window):
    """As the app that was just unpacked in Downloads."""
    from pathlib import Path

    from app.update.where import Copy, program_in
    folder = Path.home() / 'Downloads' / 'Video-Multitool-0.14.0-windows' / 'Video Multitool'
    mover = window.settings_page.mover
    mover.copy, mover.standing = Copy(folder, program_in(folder)), 'loose'
    return mover


def setup_moves(window, _temp):
    """The first start of the downloaded app: the third step, with the row about its place."""
    _from_downloads(window)
    setup = setup_options(window, _temp)
    setup.options_step.switches['move'].setChecked(True)
    return setup


def move_line(window, _temp):
    from app.moving import panel, work
    window.show_tool('convert')
    window.strip.clear()
    panel.show(window.strip, _from_downloads(window), 'offer', work.There(work.NOTHING))


def move_kept(window, _temp):
    from app.moving import arrive, panel
    mover = _from_downloads(window)
    window.show_tool('convert')
    window.strip.clear()
    panel.show(window.strip, mover, 'arrived', arrive.Result(arrive.KEPT, str(mover.copy.folder), 'others', ('film.mp4',)))


def move_row(window, _temp):
    from app.moving.panel import MoveRow
    row = MoveRow(_from_downloads(window))
    row.resize(820, row.sizeHint().height())
    return _photo(_bare(row))


def open_with(window, _temp):
    """The small window beside Windows' own page."""
    from app.openwith import beside, standard
    every = standard.types()
    ours = ('.mp4', '.mkv', '.mov', '.3g2', '.f4v', '.m4v', '.mpeg')
    made = beside.Beside(window, ask=lambda: standard.Now(tuple(e for e in every if e in ours), tuple(e for e in every if e not in ours)), page=lambda: None,
                         open_page=lambda: None)
    made.begin()
    return made


SCENES = {'settings': settings_page, 'settings-section': settings_section,
          **{f'settings-{key}': _section(key) for key in ('general', 'look', 'player', 'files', 'computer', 'advanced')},
          'settings-find': settings_find, 'settings-find-many': settings_find_many, 'settings-find-nothing': settings_find_nothing,
          'settings-missing': settings_missing, 'controls': controls, 'activity': activity, 'tab-pulled': tab_pulled, 'tab-let-go': tab_let_go, 'tab-menu': tab_menu,
          'problem': problem, 'update-ready': update_ready,
          'setup': setup, 'setup-look': setup_look, 'setup-options': setup_options, 'setup-programs': setup_programs,
          'setup-moves': setup_moves, 'move-line': move_line, 'move-kept': move_kept, 'move-row': move_row, 'open-with': open_with}
