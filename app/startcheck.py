"""A start-up check, only when the environment variable ``ENV`` names a file: once the window is up, write a report of
what loaded to that file and quit. ``packager/check.py`` uses it to prove that a packaged build starts on a computer
without Python and that every part of the app is inside it, and to time the start. Nothing sets that variable in normal
use, so normally this module is not even imported. No sound device is opened.
"""
from __future__ import annotations

import importlib
import json
import os
import pkgutil
import sys
import time
import traceback
from pathlib import Path

from core.identity import ENV_CHECK as ENV

from . import launch

PACKAGES = ('app', 'core', 'tools')
# Imported only when needed (never at start-up), so a packaging mistake would only show when that part is used.
LATER = ('PySide6.QtMultimedia', 'pillow_heif')
PICTURE_KINDS = {'png', 'jpg', 'webp', 'gif', 'bmp', 'svg'}


def requested() -> str:
    return os.environ.get(ENV, '')


def module_names() -> list[str]:
    """Every module of the app that this copy can find (tests and ``__main__`` left out, as in ``packager.recipe``)."""
    names = []
    for package in PACKAGES:
        names.append(package)
        found = pkgutil.walk_packages(importlib.import_module(package).__path__, package + '.', onerror=lambda name: None)
        names += [m.name for m in found if '.tests' not in m.name and not m.name.endswith('.__main__')]
    return sorted(set(names))


# ---------- the parts that only show when they are used: each returns a number for the report, or raises ----------

def media_backend() -> int:
    """Qt plays videos with an ffmpeg of its own, which is a plugin: it must be there and load with all its
    libraries."""
    from PySide6.QtCore import QLibraryInfo, QPluginLoader
    folder = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)) / 'multimedia'
    files = [path for path in folder.glob('*ffmpegmediaplugin*') if path.suffix in ('.dll', '.dylib', '.so')]
    if not files:
        raise FileNotFoundError(f'no ffmpeg plugin in {folder}')
    loader = QPluginLoader(str(files[0]))
    if not loader.load():
        raise ImportError(loader.errorString())
    return len(files)


def picture_kinds() -> int:
    """The kinds of pictures the pages open. Each is a plugin of Qt's, and a missing one makes no error, only an empty picture."""
    from PySide6.QtGui import QImageReader
    known = {bytes(kind).decode() for kind in QImageReader.supportedImageFormats()}
    missing = PICTURE_KINDS - known
    if missing:
        raise ImportError('Qt cannot open: ' + ', '.join(sorted(missing)))
    return len(known)


def equalizer() -> int:
    """The Player's equalizer uses a library that comes with Qt's player."""
    from core.playback import equalizer as sound
    sound._avutil()
    return 1


def large_pictures() -> int:
    """The preview makes 4K pictures small with another such library. Without it they would only be slow, and nothing would say why."""
    from core.playback import shrink
    if not shrink._context(3840, 2160, 1280, 720, b'nv12', b'nv12'):
        raise OSError('libswscale does not take a 4K picture')
    return 1


def fonts() -> int:
    from PySide6.QtGui import QFontDatabase
    files = [file for folder in (launch.ROOT / 'assets' / 'fonts', *sorted((launch.ROOT / 'tools').glob('*/fonts')))
             for file in sorted(folder.rglob('*.ttf'))]
    return _all_good(files, lambda path: QFontDatabase.addApplicationFont(str(path)) >= 0)


def icons() -> int:
    from PySide6.QtSvg import QSvgRenderer
    files = sorted((launch.ROOT / 'assets' / 'icons').rglob('*.svg'))
    missing = [f'{kind}/{name}.svg' for name in bar_icons() for kind in ('regular', 'fill')
               if launch.ROOT / 'assets' / 'icons' / kind / f'{name}.svg' not in files]
    if missing:
        raise FileNotFoundError('not there: ' + ', '.join(missing))
    return _all_good(files, lambda path: QSvgRenderer(str(path)).isValid())


def bar_icons() -> list[str]:
    """The pictures in the bar at the top and its menus, each needed twice: also filled, for the open page. Where one is missing the app
    shows another in its place, or none, and says nothing."""
    from core.icons import NAMES

    from . import navigator, registry
    pages = [page.spec.icon for page in registry.discover() if page.spec is not None and page.spec.icon]
    return sorted({NAMES.get(name, name) for name in [*pages, *navigator.ICONS]})


def _all_good(files: list[Path], loads) -> int:
    broken = [path.name for path in files if not loads(path)]
    if broken or not files:
        raise ValueError('did not load: ' + ', '.join(broken) if files else 'none found')
    return len(files)


def heic_saver() -> int:
    """A HEIC picture is saved; on a Mac by a program of its own, so that this one keeps its priority (core/heic.py). It must be that one, not the
    slow way for when it cannot be started."""
    from PIL import Image

    from core import heic, system
    picture = Image.new('RGB', (64, 48), 'white')
    before = os.getpriority(os.PRIO_PROCESS, 0) if system.IS_MAC else 0
    made = heic._elsewhere(picture, 60, None, None, lambda: None) if system.IS_MAC else heic.save(picture, 60)
    if made[4:8] != b'ftyp' or system.IS_MAC and os.getpriority(os.PRIO_PROCESS, 0) != before:
        raise OSError('the picture was not saved as it should be')
    return len(made)


def https_certificates() -> int:
    """How many trusted web certificates there are: the setup window and the updates download over https."""
    from core import system
    return system.ssl_context().cert_store_stats()['x509_ca']


def drawn(window) -> int:
    """How many pages were drawn. An error while drawing stops nothing in the app, and Qt only prints
    that it cannot read a style sheet: here both are errors."""
    from PySide6.QtCore import qInstallMessageHandler
    from PySide6.QtWidgets import QWidget

    from core import theme
    wrong = []
    hook, before = sys.excepthook, qInstallMessageHandler(
        lambda _kind, _where, words: wrong.append(words) if 'Could not parse' in words else None)
    sys.excepthook = lambda *error: wrong.append(''.join(traceback.format_exception(*error, limit=4)))
    try:
        sheet = QWidget()
        sheet.setStyleSheet(theme.current_qss())
        sheet.ensurePolished()
        window.build_all()                        # every page, also those still waiting
        pages = list(window.tool_widgets.values())
        overview = window.settings_page.overview
        shows = [lambda widget=widget: widget for widget in (window, *pages, window.settings_page)]
        shows += [lambda key=key: overview.open(key) or window.settings_page for key in overview.rows]
        for show in shows:
            try:
                show().grab()
            except Exception:                     # Qt hands it back here, or to the hook
                sys.excepthook(*sys.exc_info())
        overview.home()
    finally:
        sys.excepthook = hook
        qInstallMessageHandler(before)
    if wrong:
        raise RuntimeError('\n'.join(dict.fromkeys(wrong)))
    return len(pages)


def report(window) -> dict:
    """What loaded: the time the window was up, every module (and failures), the pages, a little real work."""
    from core import theme
    shown_at, styled = time.time(), theme.shown()
    failed = {}
    names = module_names()
    for name in names + list(LATER):
        try:
            importlib.import_module(name)
        except Exception:
            failed[name] = traceback.format_exc(limit=4)

    def setup_rows() -> int:
        from .setup.window import SetupWindow
        setup = SetupWindow(window.settings_page.installs, window)
        rows = len(setup.rows)
        setup.deleteLater()
        return rows

    work = {}
    for part in (media_backend, picture_kinds, equalizer, large_pictures, fonts, icons, https_certificates, heic_saver, setup_rows):
        try:
            work[part.__name__] = part()
        except Exception:
            failed[part.__name__] = traceback.format_exc(limit=4)
    try:
        work['drawn'] = drawn(window)
    except Exception as error:
        failed['drawn'] = str(error)
    from core import __version__

    from . import registry
    from .window import ToolError
    for tool in registry.discover():
        if tool.spec is not None and tool.spec.id not in window.tool_widgets:
            failed[f'page {tool.name}'] = 'the page was not built'
    return {'shown_at': shown_at, 'version': __version__, 'packaged': launch.packaged(), 'styled': styled,
            'python': sys.version.split()[0], 'imported': names, 'failed': failed, 'work': work,
            'tools': sorted(window.tool_widgets), 'tool_errors': len(window.findChildren(ToolError))}


def finish(window, path: str) -> None:
    """Write the report (or what went wrong making it) and end the event loop."""
    from PySide6.QtCore import QCoreApplication
    try:
        data = report(window)
    except Exception:
        data = {'shown_at': time.time(), 'failed': {'report': traceback.format_exc()}}
    Path(path).write_bytes(json.dumps(data, indent=1).encode())
    QCoreApplication.exit(0)
