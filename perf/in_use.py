"""How long the window takes to react while it is used: opening a page, and changing between light and dark (Windows, on an invisible desktop).

    .venv\\Scripts\\python.exe perf\\in_use.py [--save]

Each number is the time until the window is painted again, animations off, in milliseconds. (The pages themselves are
built one after the other right after the start.) How even the movements themselves are: ``design/smooth.py``."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import inside  # noqa: E402

ROUNDS = 5


def measure(stage) -> dict:
    window, found = stage.window, {}

    def timed(name, action):
        stage.painted()
        began = time.perf_counter()
        action()
        stage.painted()
        found.setdefault(name, []).append((time.perf_counter() - began) * 1000)

    def rounds(when: str):
        for _ in range(ROUNDS):
            for name in names:
                timed(f'open page {name}{when}', lambda: window.show_tool(name))
        for _ in range(ROUNDS):
            for mode in ('light', 'dark'):
                timed(f'change to {mode}{when}', lambda: stage.theme.apply(mode))
    stage.until(lambda: window._settings_page is not None)        # the other pages are built one by one after the start, Settings last
    stage.rest(1)
    for name in [spec.id for spec in window.bus.tools if spec.id not in window.tool_widgets]:
        timed('open a page under Extras for the first time (it is built then)', lambda: window.show_tool(name))
    names = [*window.tool_widgets, 'settings']
    for name in names:
        timed('show a page for the first time (each page once)', lambda: window.show_tool(name))
    rounds('')
    window.show_tool('convert')
    window.tool_widgets['convert'].accept_files([str(common.many('video', 200))])
    stage.until(lambda: ready(window.tool_widgets['convert'], 200))
    stage.rest(0.5)
    for mode in ('light', 'dark') * 3:
        timed(f'change to {mode}, 200 videos in Convert', lambda: stage.theme.apply(mode))
    for _ in range(ROUNDS):
        window.show_tool('trim')
        timed('open page convert, 200 videos in it', lambda: window.show_tool('convert'))
    return found


def ready(page, count: int) -> bool:
    return len(page.rows) == count and not page._reading


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--save', action='store_true')
    args = parser.parse_args()
    import hidden_desktop
    hidden_desktop.take_turn()
    common.many('video', 200)
    common.keep('in use', inside.run(__file__, 'measure', seconds=150), args.save)


if __name__ == '__main__':
    main()
