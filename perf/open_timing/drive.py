"""From opening a video to its first picture, step by step: starts the real app (the source version) with a timing probe.

    .venv\\Scripts\\python.exe perf\\open_timing\\drive.py [--runs 6] [--save] [--root another/copy]

For the app closed and the app open: milliseconds from the start of the program that Windows starts for a double-click to each step.
``first_picture``: the picture was painted in the window (the screen shows it with its next refresh). On an invisible desktop, volume 0."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import common  # noqa: E402
import hidden_desktop  # noqa: E402

STEPS = ('python_up', 'window_shown', 'arrived', 'handed', 'read_start', 'read_end', 'player_open', 'multimedia_start', 'multimedia_loaded',
         'player_open_done', 'play_called', 'qt_has_loaded', 'first_frame', 'first_picture')


def events(log: Path) -> list[dict]:
    lines = log.read_text('utf-8').split('\n')[:-1] if log.exists() else []
    return [json.loads(line) for line in lines]


def wait(log: Path, step: str, since: float = 0, seconds: float = 30) -> list[dict]:
    end = time.time() + seconds
    while time.time() < end:
        found = [event for event in events(log) if event['t'] >= since]
        if any(event['ev'] == step for event in found):
            return found
        time.sleep(0.01)
    raise TimeoutError(f'{step} never came; there were: {[event["ev"] for event in events(log)]}')


def steps(found: list[dict], began: float) -> dict[str, float]:
    first = {}
    for event in found:
        first.setdefault(event['ev'], (event['t'] - began) * 1000)
    return {step: first[step] for step in STEPS if step in first}


def surroundings(app: common.App) -> tuple[dict, Path]:
    env, folder = app.surroundings()
    log = folder / 'probe.jsonl'
    return {**env, 'PYTHONPATH': os.pathsep.join([str(HERE / 'probe'), str(app.folder)]), 'PROBE_LOG': str(log)}, log


def closed(app: common.App, clip: Path) -> dict[str, float]:
    env, log = surroundings(app)
    program = hidden_desktop.run(app.command(clip), env, cwd=app.folder)
    try:
        return steps(wait(log, 'first_picture'), program.times()[0])
    finally:
        program.terminate()


def opened(app: common.App, clips: list[Path], runs: int) -> list[dict[str, float]]:
    env, log = surroundings(app)
    program, found = hidden_desktop.run(app.command(), env, cwd=app.folder), []
    try:
        hidden_desktop.first_window(app.title, program)
        time.sleep(4)                                       # it finishes building its other pages
        for turn in range(runs):
            second = hidden_desktop.run(app.command(clips[turn % len(clips)]), env, cwd=app.folder)
            began = second.times()[0]
            row = steps(wait(log, 'first_picture', began), began)
            second.wait()
            row['second_copy_ended'] = (second.times()[1] - began) * 1000
            found.append(row)
            time.sleep(1.5)
    finally:
        program.terminate()
    return found


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runs', type=int, default=6)
    parser.add_argument('--save', action='store_true')
    parser.add_argument('--root', default=str(common.ROOT))
    args = parser.parse_args()
    app = common.App(args.root)
    hidden_desktop.take_turn()
    clips = [common.clip('One', 20), common.clip('Two', 20), common.clip('Three', 20)]
    cold = [closed(app, clips[turn % 3]) for turn in range(args.runs + 1)][1:]
    warm = opened(app, clips, args.runs + 1)
    for name, rows in (('opening a video, app closed', cold), ('opening a video, app open: the first one', warm[:1]),
                       ('opening a video, app open: the next ones', warm[1:])):
        order = sorted(rows[-1], key=rows[-1].get)
        common.keep(name, {step: [row[step] for row in rows if step in row] for step in order}, args.save)


if __name__ == '__main__':
    main()
