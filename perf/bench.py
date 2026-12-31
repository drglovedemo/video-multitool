"""Two thousand files on the four pages with a list: how long until they are there, how long the window stands still, and the memory
(Windows, on an invisible desktop).

    .venv\\Scripts\\python.exe perf\\bench.py [--only convert,library,player,images] [--count 2000] [--runs 3] [--save]

Every run is a new copy of the app with one page. For each: until all files stand in the list, until each has been read, the longest standstill of
the window meanwhile and the window's own part of it (``design.smooth.Meter``), the same for clearing the list, and the memory before, with the
files and after clearing. Real small files, each read by ffprobe as usual. Milliseconds and MB."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import inside  # noqa: E402
import memory  # noqa: E402

PAGES = ('convert', 'library', 'player', 'images')
SLOW = 900              # s: longer than anything measured so far; then the run is given up


def lists(page, name: str) -> tuple:
    """(how many files stand in the list, whether all of them have been read, clearing it) of this page."""
    if name == 'player':            # it reads only the rows in sight
        session = page.session
        return lambda: len(session.queue), lambda: not page.ctx.jobs.active() and session.loader._thread is None, session.clear
    if name == 'library':
        def count():
            return sum(1 for video in page.list.model().videos.values())

        def forget():
            for place in list(page.places):
                page.forget_folder(place)
        return count, lambda: not page.ctx.jobs.active() and all(video.ready for video in page.list.model().videos.values()), forget
    reading = (lambda: page._reading) if name == 'convert' else (lambda: page.reading)
    return lambda: len(page.rows), lambda: not reading(), page.clear_list


def measure(stage, name: str, count: int) -> dict:
    window = stage.window
    stage.until(lambda: window._settings_page is not None)
    window.show_tool(name)
    stage.rest(1.5)
    page, found = window.tool_widgets[name], {}
    listed, all_read, clear = lists(page, name)
    found['memory before (MB)'], _ = memory.megabytes()
    stage.meter.start()
    began = time.perf_counter()
    page.accept_files([str(common.many('image' if name == 'images' else 'video', count))])
    returned = time.perf_counter() - began
    stage.until(lambda: listed() >= count, SLOW)
    there = time.perf_counter() - began
    stage.until(lambda: listed() >= count and all_read(), SLOW)
    done = time.perf_counter() - began
    stage.rest(0.3)
    met = stage.meter.stop()
    found |= {'adding: the page takes them': returned * 1000, 'adding: all in the list': there * 1000, 'adding: all read': done * 1000,
              'adding: longest standstill': met['still'], 'adding: own work in one go': met['work'], 'adding: standstills over 100 ms': met['stills']}
    stage.rest(1)
    found['memory with the files (MB)'], _ = memory.megabytes()
    window.show_tool('trim')
    stage.rest(1)
    began = time.perf_counter()
    window.show_tool(name)
    stage.painted()
    found['opening the page with the files'] = (time.perf_counter() - began) * 1000
    stage.rest(1)
    stage.meter.start()
    began = time.perf_counter()
    clear()
    stage.painted()
    stage.until(lambda: not listed(), SLOW)
    found['clearing: empty'] = (time.perf_counter() - began) * 1000
    stage.rest(1)
    met = stage.meter.stop()
    found |= {'clearing: longest standstill': met['still'], 'clearing: own work in one go': met['work']}
    stage.rest(2)
    found['memory after clearing (MB)'], found['memory at most (MB)'] = memory.megabytes()
    return found


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--only', default=','.join(PAGES))
    parser.add_argument('--count', type=int, default=2000)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--save', action='store_true')
    args = parser.parse_args()
    import hidden_desktop
    hidden_desktop.take_turn()
    for name in args.only.split(','):
        common.many('image' if name == 'images' else 'video', args.count)
        rows: dict[str, list] = {}
        for _ in range(args.runs):
            for what, value in inside.run(__file__, 'measure', name, args.count, moves=True, seconds=2 * SLOW).items():
                rows.setdefault(what, []).append(value)
        common.keep(f'{args.count} files in {name}', rows, args.save, 'ms, MB')


if __name__ == '__main__':
    main()
