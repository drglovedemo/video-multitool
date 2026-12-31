"""Runs a measurement inside the real window, on the invisible desktop: ``run(file, name, ...)`` starts Python again there, and that copy calls the
function ``name`` of ``file`` with a ``Stage``. What it returns comes back through a file. Not part of the app."""
from __future__ import annotations

import importlib
import json
import os
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402


class Stage:
    """The app as ``app.main`` builds it, with new settings, and ways to wait and to measure."""

    def __init__(self, *, moves: bool):
        from design import silent
        silent.mute()               # whatever the app does: nobody hears it
        os.environ['VIDEO_MULTITOOL_MOTION'] = 'on' if moves else 'off'
        from PySide6.QtWidgets import QApplication
        self.app = QApplication(sys.argv[:1])
        from core import fonts, theme
        from core.style import AppStyle
        from design import smooth
        smooth.ask_for_precise_timers()
        fonts.load()
        self.app.setStyle(AppStyle())
        self.theme = theme
        theme.apply('dark')
        from app.window import MainWindow
        self.window = MainWindow(lazy=True)
        self.window.resize(1280, 800)
        self.window.show()
        self.window.build_rest()
        self.meter = smooth.Meter(self.app)
        self.meter.listen_to(self.window)

    def rest(self, seconds: float):
        """Let the app run on, as it does by itself."""
        from PySide6.QtCore import QEventLoop, QTimer
        loop = QEventLoop()
        QTimer.singleShot(round(1000 * seconds), loop.quit)
        loop.exec()

    def until(self, condition, seconds: float = 60) -> float:
        """Seconds until it is so."""
        from PySide6.QtCore import QEventLoop, QTimer
        began, loop = time.perf_counter(), QEventLoop()

        def look():
            if condition() or time.perf_counter() - began > seconds:
                loop.quit()
        timer = QTimer(interval=5, timeout=look)
        timer.start()
        loop.exec()
        timer.stop()
        if not condition():
            raise TimeoutError(f'not after {seconds} s')
        return time.perf_counter() - began

    def painted(self):
        """Everything that was asked for is done and painted."""
        for _ in range(6):
            self.app.sendPostedEvents()
            self.app.processEvents()


def run(file: str, name: str, *args, moves: bool = False, seconds: float = 120) -> dict:
    import hidden_desktop
    app = common.App(common.ROOT)
    env, folder = app.surroundings()
    out = folder / 'found.json'
    program = hidden_desktop.run([common.PYTHON, __file__, Path(file).stem, name, out, int(moves), json.dumps(args)], env, cwd=common.ROOT)
    try:
        program.wait(seconds)
    finally:
        program.terminate()
    found = json.loads(out.read_text('utf-8')) if out.exists() else {'error': f'{name} ended without a word'}
    if 'error' in found:
        sys.exit(found['error'])
    return found


if __name__ == '__main__':
    module, name, out, moves, args = sys.argv[1:]
    try:
        found = getattr(importlib.import_module(module), name)(Stage(moves=moves == '1'), *json.loads(args))
        from design import silent
        if silent.muted_calls:
            raise RuntimeError(f'the app asked Windows for {silent.muted_calls} sounds (tests/test_no_alert_sounds.py)')
    except BaseException:
        found = {'error': traceback.format_exc()}
    Path(out).write_text(json.dumps(found), 'utf-8')
    from core import system
    system.end_program(0)           # nothing of what was made up has to be saved
