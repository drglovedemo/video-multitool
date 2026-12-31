"""How long a start takes, on an invisible desktop (Windows): until the window is there, and with a video until its first picture.

    .venv\\Scripts\\python.exe perf\\cold_start.py [--runs 7] [--cold 3] [--save] [program.exe or project folder ...]

Several programs or folders take turns, so a busy moment on the computer hits all of them alike; the sister app's too. Three things:
  - without a file: from the start of the program to its window being shown, and to the window answering (looked at from outside)
  - with a video (the sister app: a song): every step the app itself notes in startup-times.log, up to the first picture (first sound)
  - cold (``--cold``, packaged apps only): the same first number for a copy Windows has never read, so from the disk and past the virus scanner, as after
    an update or, about, after switching the computer on
A place can be ``folder@another\\pythonw.exe`` (see ``common.App``). Settings, files and the one-copy name are temporary; the volume is 0. Milliseconds."""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import hidden_desktop  # noqa: E402


def without_a_file(app: common.App) -> tuple[float, float]:
    env, _folder = app.surroundings()
    program = hidden_desktop.run(app.command(), env, cwd=app.folder)
    try:
        shown, answered = hidden_desktop.first_window(app.title)
        began = program.times()[0]
        return (shown - began) * 1000, (answered - began) * 1000
    finally:
        program.terminate()


def with_a_file(app: common.App) -> dict[str, float]:
    env, folder = app.surroundings()
    program = hidden_desktop.run(app.command(app.to_open()), env, cwd=app.folder)
    log = folder / 'startup-times.log'
    try:
        end = time.time() + 70
        while not log.exists():
            if time.time() > end or program.poll() is not None:
                raise RuntimeError(f'no start-up log from {app.name}')
            time.sleep(0.02)
        time.sleep(0.1)
        text = log.read_text(encoding='utf-8')
    finally:
        program.terminate()
    return {name.strip(): float(s) * 1000 for name, s in re.findall(r'([^|]+?) (\d+\.\d+) s', text.split('  ', 1)[1])}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runs', type=int, default=7)
    parser.add_argument('--cold', type=int, default=0, metavar='RUNS')
    parser.add_argument('--save', action='store_true')
    parser.add_argument('places', nargs='*', default=[common.ROOT])
    args = parser.parse_args()
    apps = [common.App(place) for place in args.places]
    hidden_desktop.take_turn()
    bare: dict[str, list] = {}
    steps: dict[str, list[dict]] = {}
    for turn in range(args.runs + 1):
        for app in apps:
            shown, answered = without_a_file(app)
            noted = with_a_file(app)
            if turn:                                    # the first turn only fills Windows' memory
                bare.setdefault(f'{app.name}: window shown', []).append(shown)
                bare.setdefault(f'{app.name}: window answers', []).append(answered)
                steps.setdefault(app.name, []).append(noted)
            time.sleep(0.5)
    if bare:
        common.keep('start, warm', bare, args.save)
    for name, rows in steps.items():
        order = sorted(rows[-1], key=rows[-1].get)
        common.keep(f'start with a file, {name}', {step: [row[step] for row in rows if step in row] for step in order}, args.save)
    cold: dict[str, list] = {}
    for _ in range(args.cold):
        for app in (app for app in apps if app.packaged):
            copy = common.fresh_copy(app)
            time.sleep(2)
            shown, answered = without_a_file(copy)
            time.sleep(0.5)
            common.throw_away(copy)
            cold.setdefault(f'{app.name}: window shown', []).append(shown)
            cold.setdefault(f'{app.name}: window answers', []).append(answered)
    if cold:
        common.keep('start, cold (a new copy, from the disk)', cold, args.save)


if __name__ == '__main__':
    main()
