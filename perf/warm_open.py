"""How long a double-click on a file takes to reach the app that is open already, on an invisible desktop (Windows): the second copy
only hands its file to the running one and ends; this times it from its start to its end.

    .venv\\Scripts\\python.exe perf\\warm_open.py [--runs 10] [--save] [program.exe or project folder ...]

One running copy each; the second copies take turns. What the running copy does then: open_timing/drive.py. Milliseconds."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import hidden_desktop  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runs', type=int, default=10)
    parser.add_argument('--save', action='store_true')
    parser.add_argument('places', nargs='*', default=[common.ROOT])
    args = parser.parse_args()
    apps, found = common.apart(args.places), {}
    hidden_desktop.take_turn()
    files, running = (common.clip('One', 20), common.clip('Two', 20)), []
    try:
        for app in apps:
            env, _folder = app.surroundings()
            running.append((app, env, program := hidden_desktop.run(app.command(), env, cwd=app.folder)))
            hidden_desktop.first_window(app.title, program)
        time.sleep(4)                                       # the open windows finish building their other pages
        for turn in range(args.runs + 2):
            for app, env, first in running:
                second = hidden_desktop.run(app.command(app.to_open() if app.sister else files[turn % 2]), env, cwd=app.folder)
                code = second.wait(30)
                if code != 0 or first.poll() is not None:
                    raise RuntimeError(f'{app.name}: the second copy ended with {code}')
                if turn > 1:                                # the first turns only fill Windows' memory
                    began, ended, _cpu = second.times()
                    found.setdefault(app.name, []).append((ended - began) * 1000)
                time.sleep(0.5)
    finally:
        for _app, _env, program in running:
            program.terminate()
    common.keep('handing a file to the open app', found, args.save)


if __name__ == '__main__':
    main()
