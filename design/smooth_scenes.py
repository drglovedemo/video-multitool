"""What ``design/smooth.py`` measures. A scene is ``function(bench)`` and gives (words, numbers, how long it moves in ms)."""
from __future__ import annotations

import time
from pathlib import Path


class Bench:
    def __init__(self, app, window, temp: Path, meter):
        self.app, self.window, self.temp, self.meter = app, window, temp, meter

    def rest(self, seconds: float):
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            self.app.processEvents()
            time.sleep(0.001)

    def until(self, condition, seconds: float = 60) -> bool:
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            if condition():
                return True
            self.app.processEvents()
            time.sleep(0.001)
        return False

    def measure(self, words: str, action, seconds: float = 0.45, moves: int = 250):
        """``action()``, then the app runs by itself for ``seconds`` (a real event loop: nothing here slows it down)."""
        from PySide6.QtCore import QEventLoop, QTimer
        loop = QEventLoop()
        self.meter.start()
        QTimer.singleShot(0, action)
        QTimer.singleShot(round(seconds * 1000), loop.quit)
        loop.exec()
        return words, self.meter.stop(), moves

    def page(self, name: str):
        self.window.show_tool(name)
        self.rest(0.4)
        return self.window.tool_widgets[name]

    def clip(self, name: str, *, size=(1280, 720), fps=30, seconds=12, codec=('-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt',
                                                                            'yuv420p'), sound=True) -> Path:
        """A made-up video whose picture moves everywhere."""
        from conftest import ffmpeg
        folder = self.temp / 'clips'
        folder.mkdir(exist_ok=True)
        path = folder / f'{name}.mp4'
        if not path.exists():
            ffmpeg('-f', 'lavfi', '-i', f'testsrc2=s={size[0]}x{size[1]}:r={fps}:d={seconds}',
                   *(('-f', 'lavfi', '-i', f'sine=440:d={seconds}', '-c:a', 'aac') if sound else ()), *codec, '-g', str(fps), path)
        return path

    def clips(self, count: int) -> list[Path]:
        from conftest import make_clip
        folder = self.temp / 'many'
        folder.mkdir(exist_ok=True)
        made = [folder / f'clip {number:02}.mp4' for number in range(count)]
        for path in made:
            if not path.exists():
                make_clip(path, seconds=3)
        return made


def pages(bench):
    for name in ('trim', 'convert', 'player', 'settings', 'library'):
        yield bench.measure(f'page: to {name}', lambda name=name: bench.window.show_tool(name))
        bench.rest(0.3)


def tabs(bench):
    """A tab pulled along the whole bar and back, with a mouse that says where it is every 4 ms."""
    from PySide6.QtCore import QTimer

    from tests.tab_hand import Hand
    bench.page('convert')
    bar, hand = bench.window.tabs, Hand(bench.window.tabs)
    for words, page in (('the last', -1), ('one in the middle', 4)):
        button = bar.pages[bar.line[page]].button
        hand.press(button)
        bench.rest(0.4)
        start, timer = button.x() + 20, QTimer(interval=4)
        began = []

        def step(start=start, began=began):
            began = began or began.append(time.perf_counter()) or began
            part = min(1.0, (time.perf_counter() - began[0]) / 0.6)
            hand.to(round(start + (10 - start) * part), 20)
        timer.timeout.connect(step)
        yield bench.measure(f'tab: {words} is pulled to the front', timer.start, 0.7, 600)
        timer.stop()
        yield bench.measure('tab: Esc, all go back', lambda: hand.key(), 0.3)
        hand.let_go()
        bench.rest(0.3)
    yield bench.measure('tab: moved by its menu', lambda: bar.move_page(bar.line[-1], 0), 0.3)
    bench.window.settings.set('tab_order', None)
    bench.rest(0.3)


def activity(bench):
    bench.page('convert')
    yield bench.measure('Activity opens', bench.window.toggle_drawer)
    yield bench.measure('Activity closes', bench.window.toggle_drawer)


def rows(bench):
    page = bench.page('convert')
    files = bench.clips(12)
    yield bench.measure('Convert: first 6 videos', lambda: page.accept_files(files[:6]), 1.5)
    bench.until(lambda: all(row.clip for row in page.rows.values()))
    bench.rest(2)
    yield bench.measure('Convert: 6 more', lambda: page.accept_files(files[6:]), 1.5)
    bench.until(lambda: all(row.clip for row in page.rows.values()))
    bench.rest(2)
    yield bench.measure('Convert: one is taken off', lambda: page.take_off(list(page.rows.values())[1]))
    yield bench.measure('Convert: options open', lambda: page.command.more.click())
    yield bench.measure('Convert: options close', lambda: page.command.more.click())
    yield bench.measure('Convert: cleared', page.clear_list)


def join(bench):
    page = bench.page('join')
    files = bench.clips(8)
    yield bench.measure('Join: 6 clips', lambda: page.accept_files(files[:6]), 1.5)
    bench.until(lambda: all(row.ready for row in page.list.rows))
    bench.rest(2)
    yield bench.measure('Join: a clip moves down', lambda: page.list.rows[0].down.click())
    yield bench.measure('Join: cleared', page.clear_list)


def opening(bench):
    path = bench.clip('hd')
    for name in ('trim', 'gifs', 'adjust'):
        page = bench.page(name)
        yield bench.measure(f'{name}: a video opens', lambda page=page: page.accept_files([path]), 2.0)
        bench.rest(1)
        page.player.pause()


def _player(bench, *paths):
    page = bench.page('player')
    page.session.clear()
    bench.rest(0.3)
    page.accept_files(list(paths))
    bench.until(lambda: page.session.clip is not None and not page.player.busy)
    bench.rest(1.5)
    return page


def _full_screen(bench, page, words):
    """The full screen's own window is measured too: it is there from the first frame on."""
    def enter():
        page.toggle_big()
        bench.meter.listen_to(page.big)
    yield bench.measure(f'{words}: full screen opens', enter, 0.7)
    yield bench.measure(f'{words}: full screen closes', page.toggle_big, 0.7)


def player(bench):
    page = _player(bench, bench.clip('hd'), bench.clip('hd2'), bench.clip('hd3'))
    page.session.toggle()
    bench.rest(1)
    yield bench.measure('Player 720p: plays', lambda: None, 2.0, 100)
    yield bench.measure('Player 720p: next video', lambda: page.session.go(1), 1.5)
    yield bench.measure('Player: equalizer opens', lambda: page.show_equalizer(True))
    yield bench.measure('Player: equalizer closes', lambda: page.show_equalizer(False))
    yield bench.measure('Player: a row is removed', lambda: page.session.remove([page.session.queue.entries[2]]))
    yield from _full_screen(bench, page, 'Player 720p')
    page.session.pause()


HEVC10 = ('-c:v', 'libx265', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p10le', '-x265-params', 'log-level=error')


def player4k(bench):
    one = bench.clip('uhd', size=(3840, 2160), seconds=8)
    two = bench.clip('uhd2', size=(3840, 2160), seconds=8, codec=HEVC10)
    page = _player(bench, one, two)
    page.session.toggle()
    bench.rest(1)
    yield bench.measure('Player 4K: plays', lambda: None, 2.5, 100)
    yield bench.measure('Player 4K: Activity over it', bench.window.toggle_drawer)
    bench.window.toggle_drawer()
    bench.rest(0.5)
    yield bench.measure('Player 4K: next (HEVC 10 bit)', lambda: page.session.go(1), 2.5)
    yield bench.measure('Player 4K 10 bit: plays', lambda: None, 2.0, 100)
    yield from _full_screen(bench, page, 'Player 4K')
    page.session.pause()


def songs(bench):
    from conftest import ffmpeg
    folder = bench.temp / 'songs'
    folder.mkdir(exist_ok=True)
    made = [folder / f'song {number}.m4a' for number in range(4)]
    for path in made:
        if not path.exists():
            ffmpeg('-f', 'lavfi', '-i', 'sine=440:d=60', '-c:a', 'aac', path)
    page = bench.page('song_video')
    yield bench.measure('Song to video: 4 songs', lambda: page.accept_files(made), 1.5)
    bench.rest(1)
    yield bench.measure('Song to video: one is taken off', lambda: page.take_off(list(page.rows.values())[1]))


SCENES = {'pages': pages, 'tabs': tabs, 'activity': activity, 'rows': rows, 'join': join, 'songs': songs, 'opening': opening, 'player': player,
          'player4k': player4k}
