"""How much of a processor the app uses while nobody does anything with it (Windows, on an invisible desktop).

    .venv\\Scripts\\python.exe perf\\idle_cpu.py [--seconds 5] [--save]

Four states: the window open with nothing in it, a video paused on the Player's page, a video playing (for comparison), and the window put away as in the
tray. Processor time of the whole app divided by the time that passed: 100 % is one of the computer's processors, all of it. Also the
memory in each state."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import inside  # noqa: E402
import memory  # noqa: E402

ROUNDS = 3


def measure(stage, seconds: float, clip: str) -> dict:
    window, used, held, worked = stage.window, {}, {}, memory.cpu_seconds()

    def state(name: str):
        stage.rest(3)
        for _ in range(ROUNDS):
            began, cpu = time.perf_counter(), worked()
            stage.rest(seconds)
            used.setdefault(name, []).append(100 * (worked() - cpu) / (time.perf_counter() - began))
        held[name] = [memory.megabytes()[0]]
    stage.until(lambda: window._settings_page is not None)
    state('window open, nothing in it')
    window.open_paths([clip])
    player = window.tool_widgets['player'].session.player
    stage.until(lambda: player.playing and player.frame is not None)
    state('a video plays (1920x1080)')
    player.pause()
    state('the video is paused')
    window.hide()
    state('put away, as in the tray, with the paused video')
    window.tool_widgets['player'].session.clear()
    state('put away, nothing in it')
    return {'used': used, 'held': held}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seconds', type=float, default=5)
    parser.add_argument('--save', action='store_true')
    args = parser.parse_args()
    import hidden_desktop
    hidden_desktop.take_turn()
    found = inside.run(__file__, 'measure', args.seconds, str(common.clip('Long', 180)), moves=True, seconds=300)
    common.keep('processor while nothing is done', found['used'], args.save, '% of one processor')
    common.keep('memory', found['held'], args.save, 'MB')


if __name__ == '__main__':
    main()
