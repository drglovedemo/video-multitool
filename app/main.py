"""Start the Video Multitool window."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


WARM_UP_MS = 1000               # after start-up, when the open page gets ready for its first use (MainWindow.warm_up)
TRY_PROGRAMS_MS = 3000         # after start-up, when programs whose file changed are tried (MainWindow.try_programs)
SETUP_MS = 250                  # after start-up, when the setup window opens if a program is missing


def use_language(app):
    """Choose the language before any widget is built: the one the user chose, else the computer's own (the
    setup window then asks). Qt's own words (Yes, No, Close, a text box's right-click menu) come from the translations
    that ship with PySide6; without them those stay English. Returns Qt's translator, if one was installed."""
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

    from core import language, settings
    language.use(language.saved(settings.current()) or language.from_system(QLocale.system().uiLanguages()))
    if language.current() == language.ENGLISH:
        return None
    translator = QTranslator(app)
    if not translator.load('qtbase_' + language.current().split('-')[0],
                           QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        return None
    app.installTranslator(translator)
    return translator


def load_graphics_driver(files):
    """The first video needs it, and loading it takes longer than building the window: on a side thread, beside that (``core.playback.card``)."""
    from core import media
    if any(media.kind_of(path) == 'video' for path in files):
        from core.playback import card
        card.keep_ready()


def start_log():
    """Activity → Log also goes into a file from now on (core/applog.py), beginning with what is running where."""
    import platform

    import core
    from core import applog, running, settings

    from . import launch
    applog.start(settings.config_path().parent)
    running.start(settings.config_path().parent)
    kind = 'packaged' if launch.packaged() else 'source'
    applog.write(f'===== Video Multitool {core.shown_version()} started ({kind}, Python {platform.python_version()}, '
                 f'{sys.platform}) =====')


def leave(code: int, window) -> int:
    """The event loop ended. Wait for the jobs here too: a sign-out or Cmd+Q ends it without closing a window that is
    hidden in the tray (closing the window already waited; then this returns at once). A job that is still running after
    that hangs, and Python would wait for its worker threads for ever: end the program without them."""
    ended = window.finish_work()
    from core import applog, running, system
    if ended:
        running.stop()                      # else what the job leaves is cleared at the next start
    applog.write('Closed.' if ended else 'Closed; a job that no longer answered was ended.')
    applog.stop()
    if not ended:
        system.end_program(code)
    return code


def wait_while_moving(files, queue: bool, page: str = '') -> bool:
    """The app is just moving to its place (``app.moving``): a second start would come between the two copies. It waits for the new one and hands its
    files over. True: done, quit."""
    from . import handover
    from .update import where
    copy = where.this_copy()
    if copy is None:
        return False
    from .moving import note
    while note.under_way(copy.folder):
        time.sleep(0.2)
        if handover.send(files, queue=queue, page=page):
            return True
    return False


def may_go_on(app, other) -> bool:
    """An older copy of the app is open (``app.moving.meet``): the person says whether it closes."""
    from .moving import ask
    dress(app)
    return ask.go_on(other)


def may_start_over(app, other) -> bool:
    """The copy that is open does not answer (``app.frozen``): the person says whether it is ended. False: it answered after all, and has the files."""
    from .frozen import ask
    dress(app)
    return ask.settle(other)


def dress(app):
    """The app's look and language for a question that comes before the window."""
    from core import fonts, settings, theme
    from core.style import AppStyle
    use_language(app)
    if (icon := theme.dock_icon()) is not None:
        app.setWindowIcon(icon)
    fonts.load()
    app.setStyle(AppStyle())
    theme.apply(settings.current().get('appearance') or 'system')


def main(argv=None) -> int:
    args = argv if argv is not None else sys.argv
    hidden = '--background' in args[1:]         # started at sign-in (app.autostart): only the tray icon, no window
    # A copy started to open a video while the app runs (Explorer starts one per file) hands it over and quits before
    # Qt is loaded. If that does not work, single.claim below tries again the Qt way and may start listening.
    from . import handover
    if handover.first(args[1:]):
        return 0
    files, queue = handover.files_in(args[1:]), handover.QUEUE in args[1:]      # --queue: they only join the Player's queue
    page = handover.page_in(args[1:])                                           # --to trim: they go to that page
    if handover.silent is None and wait_while_moving(files, queue, page):
        return 0
    if handover.silent is None and (number := handover.not_closed(args[1:])):       # an update waited for it in vain
        from .frozen.silent import Silent
        other = Silent(number)
        handover.silent = other if other.is_the_app() and other.wait() == 'frozen' else None          # (it may still end by itself)
    if os.name == 'nt':
        # Own taskbar icon instead of Python's.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('VideoMultitool.App')
    from core import early, startlog, system
    system.add_program_dirs()
    system.set_mac_app_name('Video Multitool')
    if files:
        if not page:
            startlog.begin()
        early.programs([] if page else files)       # (only the Player takes a file that was read ahead)
    if not hidden:
        early.graphics()
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(args)
    startlog.note('Qt loaded')
    if handover.older is not None and not may_go_on(app, handover.older):
        return 0
    if handover.silent is not None and not may_start_over(app, handover.silent):
        return 0
    # One running copy: under a lock, hand over (if a copy started listening meanwhile) or start listening.
    # Done before the window is built.
    from . import single
    handed_over, server = single.claim(files, queue=queue, page=page)
    if handed_over:
        return 0
    incoming = single.Incoming(server, held=True)    # nothing is handed on before the window exists
    try:
        return open_window(app, incoming, files, queue=queue, hidden=hidden, page=page)
    except Exception:           # app.startfail says so and waits; a new start must not hand its files to this copy
        incoming.stop_listening()
        raise


def open_window(app, incoming, files: list[str], *, queue: bool, hidden: bool, page: str = '') -> int:
    """Build and show the window and run it until the app closes."""
    from . import focus, single
    from core import startlog
    start_log()
    single.watch_file_open(app, incoming)       # the Mac's "open these files" events (Finder, Open with)
    use_language(app)
    if files:
        load_graphics_driver(files)

    from PySide6.QtCore import QTimer

    from core import fonts
    from core.style import AppStyle
    from core import settings, theme
    from core.theme import dock_icon
    from .window import MainWindow, install_excepthook
    startlog.note('window code loaded')

    app.setApplicationName('Video Multitool')
    if (icon := dock_icon()) is not None:
        app.setWindowIcon(icon)
    fonts.load()                     # the app's own fonts (core/fonts.py), before the style sheet names them
    app.setStyle(AppStyle())         # Fusion with painted check boxes and drop-down lists (core/style.py)
    theme.apply(settings.current().get('appearance') or 'system')       # light, dark or the computer's own
    theme.follow_system(lambda: settings.current().get('appearance') or 'system')
    startlog.note('style set')
    window = MainWindow(lazy=True, files=files, queue=queue, to=page)     # only the page shown first is built before the window appears
    window.listener = incoming                  # Restart now stops it listening first
    startlog.note('window built')
    install_excepthook(window)
    if files:
        window.warm_up()
    QTimer.singleShot(WARM_UP_MS, window.warm_up)       # (only the first of the two does anything)
    incoming.ready.connect(window.open_paths)
    incoming.queued.connect(window.queue_paths)
    incoming.coming.connect(window.come_to)
    incoming.sent.connect(window.give_to)
    incoming.wake.connect(window.bring_forward)
    incoming.may_leave = window.may_make_way
    incoming.leave.connect(window.make_way)
    incoming.came.connect(window.other_started)
    if page:
        incoming.add_for(page, files)
    else:
        incoming.add(files, queue=queue)        # they go to window.OPENED_FILES_GO_TO, and are looked at while the window appears
    from . import latefiles
    for asked, late in latefiles.take():        # they came while the copy before this one asked something
        incoming.add_for(asked, late)
    incoming.release()
    if files:
        window.open_before_shown()
    forward = bool(files) and not queue and focus.enabled(settings.current())
    shown = forward or not (hidden and window.start_hidden())       # no tray on this desktop: show the window after all
    if shown:
        window.bring_forward() if forward else window.show()
    else:
        window.ask_language_when_shown()        # no language chosen yet: asked once the window is first shown
    # the other pages, one per turn of the event loop; after the first picture when files were opened
    QTimer.singleShot(0, lambda: window.build_rest(after_picture=bool(files) and not page))
    QTimer.singleShot(0, lambda: startlog.note('window shown'))
    if files:                                       # core.playback.picture ends the log with the first picture
        QTimer.singleShot(1000 * startlog.LIMIT_S, lambda: startlog.finish('no picture'))
    check = os.environ.get('VIDEO_MULTITOOL_CHECK')     # packager/check.py only (app/startcheck.py); never set otherwise
    if check:
        from . import startcheck
        QTimer.singleShot(0, lambda: startcheck.finish(window, check))
    else:
        if shown:
            # No language chosen yet (a first start) or a needed program is missing (one was removed): the
            # setup window opens once the window is up, so start-up stays fast. Not for a start hidden in the tray:
            # Settings → Advanced offers the same, and the language is asked once the window is first shown.
            QTimer.singleShot(SETUP_MS, window.offer_setup_when_checked)
        QTimer.singleShot(TRY_PROGRAMS_MS, window.try_programs)
        from . import rightclick, shortcut
        QTimer.singleShot(TRY_PROGRAMS_MS, rightclick.keep_up_in_background)        # Explorer's lines, in the app's language
        rightclick.follow(settings.current())                                       # ... and in the order of the tabs
        QTimer.singleShot(TRY_PROGRAMS_MS, shortcut.refresh_icon_in_background)     # a new logo after git pull
        # Self-update: confirm a just-finished update, then a quiet check at most once a day, a few seconds
        # later, in the background (packaged app only; never in the start-up check or the tests, which skip main()).
        QTimer.singleShot(0, window.start_updates)
    return leave(app.exec(), window)


if __name__ == '__main__':
    from app import startfail
    sys.exit(startfail.run(main))
