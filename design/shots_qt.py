"""Pictures of the real app, taken without showing anything on the screen (development tool, not part of the app).

    python design/shots_qt.py [--out shots] [--size 1280x800] [--mode light] [--lang en] [--only settings,convert-empty] [--all-pages]

Builds the main window with a throw-away settings file and output folder on Qt's "offscreen" platform and saves one picture
per scene. A scene is ``name: function(window, temp)``: the app's own stand in ``design/scenes.py``, a page's in
``tools/<id>/tests/scenes.py`` (a dictionary ``SCENES``), so a new page brings its own. ``--all-pages`` fills the menu with
stand-ins for every planned page, to see that the bar still works.

Two runs of the same code give the same pictures (``hold_still``: no movement, one fixed time of day, one fixed folder), so ``design/compare_shots.py`` can
say what a change of the code did to them.
"""
from __future__ import annotations

import argparse
import importlib
import os
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def scenes_of_all() -> dict:
    from design import scenes
    found = dict(scenes.SCENES)
    for path in sorted((ROOT / 'tools').glob('*/tests/scenes.py')):
        found.update(importlib.import_module(f'tools.{path.parent.parent.name}.tests.scenes').SCENES)
    return found


def hold_still():
    """What would make two pictures of the same screen differ: movement, the clock, the order of random numbers."""
    import random
    from datetime import datetime
    os.environ['VIDEO_MULTITOOL_MOTION'] = 'off'
    random.seed(1)

    class Then(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, 2, 15, 4, 5, tzinfo=tz)
    from app import activity
    from core import jobs, safety
    for module in (activity, jobs, safety):
        module.datetime = Then


def own_folder(args) -> Path:
    """The same one each time, and empty: its name stands in some pictures. One per kind of run, so that several can go at once."""
    temp = Path(tempfile.gettempdir()) / 'video-multitool-shots' / f'{args.mode}-{args.lang}-{args.size}-{args.scale}-{args.part.replace("/", "of")}'
    shutil.rmtree(temp, ignore_errors=True)
    temp.mkdir(parents=True, exist_ok=True)
    return temp


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', default=str(ROOT / 'shots'))
    parser.add_argument('--size', default='1280x800')
    parser.add_argument('--scale', default='1', help='the display scale: 1, 1.5, 2')
    parser.add_argument('--mode', default='dark', choices=('light', 'dark'))
    parser.add_argument('--lang', default='en', choices=('en', 'es'))
    parser.add_argument('--only', default='', help='comma-separated scene names')
    parser.add_argument('--part', default='1/1', help='"2/3": the second of three parts, which can run at the same time')
    parser.add_argument('--all-pages', action='store_true', help='stand-ins for every planned page')
    args = parser.parse_args(argv)
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    os.environ['QT_SCALE_FACTOR'] = args.scale
    from packager import share
    share.take_half()
    share.as_in_front()
    temp = own_folder(args)
    os.environ['VIDEO_MULTITOOL_CONFIG'] = str(temp / 'settings.json')
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    width, height = (int(number) for number in args.size.lower().split('x'))

    hold_still()
    from PySide6.QtGui import QCursor
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    QCursor.setPos(-5, -5)              # (offscreen: Qt's own, not the real mouse)
    from core import fonts, language, settings, theme, volume
    from core.style import AppStyle
    settings.reset()
    settings.current().set('output_root', str(temp / 'Videos' / 'Video Multitool'))
    settings.current().set(language.SETTING, language.ENGLISH if args.lang == 'en' else language.SPANISH)
    from app.main import use_language
    use_language(app)
    fonts.load()
    app.setStyle(AppStyle())
    settings.current().set('appearance', args.mode)
    theme.apply(args.mode)
    from app.window import MainWindow
    if args.all_pages:
        from design import scenes
        scenes.fake_pages()
    wanted = [name for name in args.only.split(',') if name]
    found = scenes_of_all()
    unknown = set(wanted) - set(found)
    if unknown:
        parser.error(f'no such scene: {", ".join(sorted(unknown))}; there are {", ".join(found)}')
    number, parts = map(int, args.part.split('/'))
    names = wanted or list(found)
    kept = sorted({name.replace('_', '-').partition('-')[0] for name in names})[number - 1::parts]     # (a page's scenes stay together)
    names = [name for name in names if name.replace('_', '-').partition('-')[0] in kept]
    window = MainWindow()
    from app import window as window_module
    for broken in window.findChildren(window_module.ToolError):
        print(broken.details)
    window.resize(width, height)
    window.show()
    failed = []
    for name in names:
        volume.of(window.ctx).set_volume(100)           # (a scene before may have changed it)
        try:
            shown = found[name](window, temp) or window
        except Exception:
            failed.append(name)
            traceback.print_exc()
            continue
        settle(app)
        shown.grab().save(str(out / f'{name}-{args.mode}-{args.lang}-{width}.png'))
        if shown is not window:
            shown.close()
        if window._drawer_open:
            window.toggle_drawer()
            settle(app)
        window.strip.clear()
    print('saved', len(names) - len(failed), 'pictures in', out, *(['without', ', '.join(failed)] if failed else []))
    for page in window.tool_widgets.values():
        page.can_close = lambda: True       # nobody is there to answer a question about unsaved parts
    window.close()
    return 1 if failed else 0


def settle(app, ms: int = 450):
    """Let animations, timers and small background work finish."""
    import time
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


if __name__ == '__main__':
    sys.exit(main())
