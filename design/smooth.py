"""Measures how smoothly the app moves, without showing anything (development tool, not part of the app).

    python design/smooth.py [--only pages,rows] [--hz 240] [--size 1280x800] [--root another/copy] [--save numbers.json] [--stacks] [--card]

Each scene does one thing in the real window (hidden, throw-away settings) and counts three things while it moves:

- **frames**: when the window was painted. The gaps between two paintings say how smooth a movement is.
- **standstill**: how long the window's own thread did not answer. Nothing can move meanwhile. Other programs make it longer.
- **own work**: how much of such a stretch the thread itself worked. This is what the app is to blame for, on a busy computer too.

``--root``: the same scenes with another copy of the app (an older one), to compare. ``--stacks`` says what the window was busy with
in each standstill over 80 ms. Hidden windows never reach a screen, so Windows' own part (putting it on the screen) is not in the numbers.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

LONG = 0.080                # s: a standstill worth a look at what caused it
BEAT = 2                    # ms between two heartbeats of the window's thread


def own_work():
    """A function: seconds this thread itself has worked so far. Other programs on a busy computer do not count, unlike in a standstill."""
    if sys.platform != 'win32':
        return time.thread_time
    import ctypes
    kernel, cycles = ctypes.WinDLL('kernel32'), ctypes.c_ulonglong()
    kernel.GetCurrentThread.restype = ctypes.c_void_p
    kernel.QueryThreadCycleTime.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulonglong)]
    thread = kernel.GetCurrentThread()

    def count():
        kernel.QueryThreadCycleTime(thread, ctypes.byref(cycles))
        return cycles.value
    rates = []                      # Windows' own figure moves in steps of 15.6 ms; the cycles are exact, but how many make a second?
    for _ in range(12):
        start, began = count(), time.perf_counter()
        while time.perf_counter() - began < 0.01:
            pass
        rates.append((count() - start) / (time.perf_counter() - began))
    rate = max(rates)               # the one that nobody interrupted
    return lambda: count() / rate


class Meter:
    """Listens to one or more windows from ``start`` to ``stop``."""

    def __init__(self, app, stacks: bool = False):
        from PySide6.QtCore import QEvent, QObject, Qt, QTimer
        paints = self.paints = []
        meter = self

        class Listener(QObject):
            def eventFilter(self, _window, event):      # noqa: N802 (Qt's name)
                if event.type() == QEvent.Type.UpdateRequest:
                    paints.append((time.perf_counter(), meter.moves()))
                return False
        self.app, self.listener, self.watched = app, Listener(), []
        self.heart = QTimer(interval=BEAT)
        self.heart.setTimerType(Qt.TimerType.PreciseTimer)
        self.heart.timeout.connect(self._beat)
        self.last = self.began = 0.0
        self.beats: list[float] = []
        self.causes: collections.Counter = collections.Counter()
        self.work, self.works, self.worked = own_work(), [], 0.0
        from core import motion
        at_rest = getattr(motion, 'at_rest', None)      # an older copy cannot say whether something moves
        self.moves = (lambda: not at_rest()) if at_rest else (lambda: None)
        self.stacks, self.window_thread, self.on = stacks, threading.get_ident(), False
        if stacks:
            threading.Thread(target=meter._watch, daemon=True).start()

    def listen_to(self, *windows):
        for window in windows:
            if window is not None and window not in self.watched:
                window.installEventFilter(self.listener)
                self.watched.append(window)

    def start(self):
        self.paints.clear()
        self.beats, self.works = [], []
        self.causes.clear()
        self.began = self.last = time.perf_counter()
        self.worked = self.work()
        self.on = True
        self.heart.start()

    def stop(self) -> dict:
        self._beat()
        self.on = False
        self.heart.stop()
        pairs = list(zip(self.paints, self.paints[1:]))
        gaps = [1000 * (after[0] - before[0]) for before, after in pairs if before[1] is not False]     # else a pause, not a gap
        return {'frames': len(self.paints), 'gaps': [round(gap, 1) for gap in gaps],
                'first': round(1000 * (self.paints[0][0] - self.began), 1) if self.paints else None,
                'work': round(1000 * max(self.works, default=0.0), 1),
                'still': round(1000 * max(self.beats, default=0.0) - BEAT, 1),
                'stills': sum(beat > 0.1 for beat in self.beats), 'causes': dict(self.causes.most_common(6))}

    def _beat(self):
        now, worked = time.perf_counter(), self.work()
        self.beats.append(now - self.last)
        self.works.append(worked - self.worked)
        self.last, self.worked = now, worked

    def _watch(self):
        """What the window's thread does when it has not answered for long."""
        noted = 0.0
        while True:
            time.sleep(0.01)
            if self.on and time.perf_counter() - self.last > LONG and self.last != noted:
                noted = self.last
                frame = sys._current_frames().get(self.window_thread)
                lines = [f'{Path(one.filename).name}:{one.lineno} {one.name}' for one in traceback.extract_stack(frame)
                         if 'smooth.py' not in one.filename]
                self.causes[' < '.join(reversed(lines[-4:]))] += 1


def summary(name: str, found: dict, hz: float, moves: int) -> str:
    """One line. ``moves``: ms the movement takes; pauses beyond it are no gaps."""
    refresh = 1000 / hz
    gaps = sorted(gap for gap in found['gaps'] if gap <= 3 * max(moves, 100))
    if not gaps:
        return f'{name:<34} no movement ({found["frames"]} paintings)   longest standstill {found["still"]:>5.0f} ms, own work {found["work"]:>4.0f} ms'
    middle = gaps[len(gaps) // 2]
    late = sum(gap > 2 * refresh for gap in gaps)
    return (f'{name:<34} {len(gaps) + 1:>4} frames  usual gap {middle:>5.1f}  worst {gaps[-1]:>6.1f} ms  over 2 refreshes {late:>3}  '
            f'over 33 ms {sum(gap > 33.4 for gap in gaps):>3}  longest standstill {found["still"]:>5.0f} ms, own work {found["work"]:>4.0f} ms')


def ask_for_precise_timers():
    """Windows may give a program that shows no window only a timer of 15.6 ms. A visible app has the precise one, so this asks for it."""
    if sys.platform != 'win32':
        return
    import ctypes
    from ctypes import wintypes

    class Throttling(ctypes.Structure):
        _fields_ = [('version', wintypes.ULONG), ('control', wintypes.ULONG), ('state', wintypes.ULONG)]
    kernel = ctypes.WinDLL('kernel32')
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    wish = Throttling(1, 4, 0)          # PROCESS_POWER_THROTTLING_IGNORE_TIMER_RESOLUTION: off
    kernel.SetProcessInformation(kernel.GetCurrentProcess(), 4, ctypes.byref(wish), ctypes.sizeof(wish))


def timer_step(app, count: int = 40) -> float:
    """ms between two beats of a 4 ms timer. Much more than 5: the numbers of this run say more about the timer than about the app."""
    from PySide6.QtCore import QEventLoop, Qt, QTimer
    beats, loop = [], QEventLoop()
    timer = QTimer(singleShot=True, interval=4)
    timer.setTimerType(Qt.TimerType.PreciseTimer)

    def beat():
        beats.append(time.perf_counter())
        timer.start() if len(beats) <= count else loop.quit()
    timer.timeout.connect(beat)
    timer.start()
    loop.exec()
    return 1000 * sorted(after - before for before, after in zip(beats, beats[1:]))[count // 2]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--only', default='')
    parser.add_argument('--hz', type=float, default=240.0, help='the refresh rate to measure against')
    parser.add_argument('--size', default='1280x800')
    parser.add_argument('--root', default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument('--save', default='')
    parser.add_argument('--stacks', action='store_true')
    parser.add_argument('--platform', default='offscreen', help='"windows": real windows; only on a desktop that nobody sees')
    parser.add_argument('--card', action='store_true', help='videos may use the graphics card')
    args = parser.parse_args(argv)
    sys.path.insert(0, args.root)
    os.chdir(args.root)
    os.environ['QT_QPA_PLATFORM'] = args.platform
    os.environ['VIDEO_MULTITOOL_MOTION'] = 'on'
    if not args.card:
        os.environ['QT_FFMPEG_DECODING_HW_DEVICE_TYPES'] = ','
    temp = Path(tempfile.mkdtemp(prefix='video-multitool-smooth-'))
    os.environ['VIDEO_MULTITOOL_CONFIG'] = str(temp / 'settings.json')

    from PySide6.QtWidgets import QApplication
    ask_for_precise_timers()
    app = QApplication(sys.argv[:1])
    from core.playback import player
    player._may_sound = lambda: False
    step = timer_step(app)
    print(f'timer of 4 ms: {step:.1f} ms' + (' - TOO COARSE, do not use these numbers' if step > 6 else ''))
    from core import fonts, language, settings, theme
    from core.style import AppStyle
    settings.reset()
    settings.current().set('output_root', str(temp / 'Results'))
    settings.current().set(language.SETTING, language.ENGLISH)
    from app.main import use_language
    use_language(app)
    fonts.load()
    app.setStyle(AppStyle())
    theme.apply('dark')
    from core import motion
    if hasattr(motion, 'hertz'):                        # a hidden screen says 60
        motion.hertz = lambda _owner=None: min(motion.FASTEST, args.hz)
    from app.window import MainWindow
    window = MainWindow()
    window.resize(*(int(number) for number in args.size.split('x')))
    window.show()
    here = Path(__file__).resolve().parent
    import importlib.util
    spec = importlib.util.spec_from_file_location('smooth_scenes', here / 'smooth_scenes.py')      # not the other copy's
    scenes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scenes)
    meter = Meter(app, args.stacks)
    meter.listen_to(window)
    bench = scenes.Bench(app, window, temp, meter)
    bench.rest(1.5)
    wanted = [name for name in args.only.split(',') if name] or list(scenes.SCENES)
    kept = {}
    for name in wanted:
        for said, found, moves in scenes.SCENES[name](bench):
            kept[said] = found
            print(summary(said, found, args.hz, moves), flush=True)
            for cause, count in found['causes'].items():
                print(f'      {count}x {cause}')
    if args.save:
        Path(args.save).write_text(json.dumps(kept, indent=1), 'utf-8')
    for page in window.tool_widgets.values():
        page.can_close = lambda: True
    window.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
