"""Start the Video Multitool window."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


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


def main(argv=None) -> int:
    args = argv if argv is not None else sys.argv
    files = [os.path.abspath(a) for a in args[1:] if Path(a).exists()]     # the running copy has another folder
    hidden = '--background' in args[1:]         # started at sign-in (app.autostart): only the tray icon, no window
    # A copy started to open a video while the app runs (Explorer starts one per file) hands it over and quits before
    # Qt is loaded. If that does not work, single.claim below tries again the Qt way and may start listening.
    from . import handover
    if handover.send(files):
        return 0
    if os.name == 'nt':
        # Own taskbar icon instead of Python's.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('VideoMultitool.App')
    from core import startlog, system
    system.add_program_dirs()
    system.set_mac_app_name('Video Multitool')
    if files:
        startlog.begin()
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(args)
    startlog.note('Qt loaded')
    # One running copy: under a lock, hand over (if a copy started listening meanwhile) or start listening.
    # Done before the window is built.
    from . import single
    handed_over, server = single.claim(files)
    if handed_over:
        return 0
    incoming = single.Incoming(server, held=True)    # nothing is handed on before the window exists
    try:
        return open_window(app, incoming, files, hidden=hidden)
    except Exception:           # app.startfail says so and waits; a new start must not hand its files to this copy
        incoming.stop_listening()
        raise


def open_window(app, incoming, files: list[str], *, hidden: bool) -> int:
    """Build and show the window and run it until the app closes."""
    from . import single
    from core import startlog
    start_log()
    single.watch_file_open(app, incoming)       # the Mac's "open these files" events (Finder, Open with)
    use_language(app)

    from PySide6.QtCore import QTimer

    from core import fonts
    from core.style import AppStyle
    from core import settings, theme
    from core.theme import app_icon
    from .window import MainWindow, install_excepthook
    startlog.note('window code loaded')

    app.setApplicationName('Video Multitool')
    app.setWindowIcon(app_icon())
    fonts.load()                     # the app's own fonts (core/fonts.py), before the style sheet names them
    app.setStyle(AppStyle())         # Fusion with painted check boxes and drop-down lists (core/style.py)
    theme.apply(settings.current().get('appearance') or 'system')       # light, dark or the computer's own
    theme.follow_system(lambda: settings.current().get('appearance') or 'system')
    startlog.note('style set')
    window = MainWindow(lazy=True)      # only the page shown first is built before the window appears
    window.listener = incoming                  # Restart now stops it listening first
    startlog.note('window built')
    install_excepthook(window)
    shown = not (hidden and window.start_hidden())     # no tray on this desktop: show the window after all
    if shown:
        window.show()
    else:
        window.ask_language_when_shown()        # no language chosen yet: asked once the window is first shown
    QTimer.singleShot(0, window.build_rest)         # the other pages, one per turn of the event loop
    QTimer.singleShot(0, lambda: startlog.note('window shown'))
    if files:                                       # core.playback.picture ends the log with the first picture
        QTimer.singleShot(1000 * startlog.LIMIT_S, lambda: startlog.finish('no picture'))
    incoming.ready.connect(window.open_paths)
    incoming.wake.connect(window.bring_forward)
    incoming.add(files)                         # they go to window.OPENED_FILES_GO_TO
    incoming.release()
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
        QTimer.singleShot(TRY_PROGRAMS_MS, rightclick.keep_up_in_background)        # Explorer's line, in the app's language
        QTimer.singleShot(TRY_PROGRAMS_MS, shortcut.refresh_icon_in_background)     # a new logo after git pull
        # Self-update: confirm a just-finished update, then a quiet check at most once a day, a few seconds
        # later, in the background (packaged app only; never in the start-up check or the tests, which skip main()).
        QTimer.singleShot(0, window.start_updates)
    return leave(app.exec(), window)


if __name__ == '__main__':
    from app import startfail
    sys.exit(startfail.run(main))
