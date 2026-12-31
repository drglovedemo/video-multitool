"""All of the app's tests on this computer, in parts that run beside each other (docs/packaging.md, "Tests").

    python packager/run_tests.py [files or folders] [--parts 6]

The files are dealt out in heaps, the longest first, and whichever part is free takes the next one. Each heap has a temporary folder of its
own. On Windows all of it stays on half of the processors (packager/share.py). Tests marked ``alone`` measure time or need the graphics
card: they run after the heaps, one after the other, with nothing beside them.

When a few tests fail, those run once more on their own. One that then passes failed by chance: the run is green, and the test is always
named. A crash, a time limit or more than ``MOST`` failures are never repeated. In the Mac workflow the names also stand in the run's summary, and
``TESTS_ONLY`` says which files to run. Not part of the app.
"""
from __future__ import annotations

import argparse
import math
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as xml
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import hidden, winjob  # noqa: E402 (found only with the line above)
from packager import share  # noqa: E402

MOST = 5                        # more failures than this at once are no chance
FAILED, NOTHING = 1, 5          # pytest's exit codes for "some tests failed" and "no test was chosen"; every other one is something worse
LIMIT_S = 40 * 60               # a heap that takes longer hangs
CHOICE = 'TESTS_ONLY'
SHARE = 'TESTS_SHARE'           # read by conftest.py: a long file is run in several pieces
# Seconds of the files that take longest, to deal them out evenly; for the others their size says enough. Every run prints its own.
SLOW = {'tests/test_layout.py': 1390, 'tools/join/tests/test_join.py': 187, 'tests/test_save_details.py': 94, 'tools/song_video/tests/test_making.py': 86,
        'tests/test_encode_make.py': 85, 'tools/adjust/tests/test_music.py': 75, 'tools/gifs/tests/test_animate.py': 72, 'tests/test_frame.py': 66,
        'tools/song_video/tests/test_page.py': 66, 'tests/test_playback.py': 64, 'tools/adjust/tests/test_keeping.py': 63,
        'tests/test_encode_parts.py': 63}
PIECE_S = 120                   # a file that takes longer is run in pieces of about this


@dataclass
class Result:
    code: int
    text: str
    seconds: float = 0

    @property
    def failed(self) -> list[str]:
        """The names of the tests that failed, from pytest's own list."""
        return re.findall(r'^(?:FAILED|ERROR) (\S.*?::\w+(?:::\w+)?(?:\[.*?\])?)(?= - |$)', self.text, re.MULTILINE)

    @property
    def broken(self) -> bool:
        """It ended in another way than with a list of what failed."""
        return self.code not in (0, FAILED, NOTHING) or self.code == FAILED and not self.failed

    def count(self, word: str) -> int:
        found = re.findall(rf'(\d+) {word}', self.text[-400:])
        return int(found[-1]) if found else 0


def files(chosen: list[str] = ()) -> list[str]:
    """Every test file, or those in ``chosen`` (files and folders of the project)."""
    every = sorted(path.relative_to(ROOT).as_posix() for folder in ('tests', 'tools') for path in (ROOT / folder).rglob('test_*.py'))
    if not chosen:
        return every
    found = []
    for name in (name.replace('\\', '/').strip('/') for name in chosen):
        mine = [path for path in every if path == name or path.startswith(name + '/')]
        if not mine:
            sys.exit(f'There are no tests in "{name}".')
        found += mine
    return sorted(set(found))


def seconds_of(name: str) -> float:
    return SLOW.get(name) or (ROOT / name).stat().st_size / 1000


def split(names: list[str], parts: int, weight=seconds_of) -> list[list[str]]:
    """The files in ``parts`` heaps of about the same weight, the heaviest first. None is left out."""
    made: list[list[str]] = [[] for _ in range(max(1, parts))]
    heavy = [0] * len(made)
    for name in sorted(names, key=lambda name: (-weight(name), name)):
        least = heavy.index(min(heavy))
        made[least].append(name)
        heavy[least] += weight(name)
    return [sorted(part) for part in made if part]


def deal(names: list[str], parts: int) -> list[tuple[list[str], str]]:
    """(files, which piece of them) for every pytest that is started: more heaps than parts, so that all end at about the same time."""
    long = [name for name in names if seconds_of(name) > PIECE_S]
    heaps = [(sum(map(seconds_of, heap)), heap, '') for heap in split([name for name in names if name not in long], 3 * parts)]
    for name in long:
        pieces = math.ceil(seconds_of(name) / PIECE_S)
        heaps += [(seconds_of(name) / pieces, [name], f'{piece}/{pieces}') for piece in range(pieces)]
    return [(heap, share) for _weight, heap, share in sorted(heaps, key=lambda heap: -heap[0])]


def pytest(args: list[str], folder: Path, share: str = '') -> Result:
    """One pytest with its own temporary folder."""
    folder.mkdir(parents=True)
    environment = {**os.environ, SHARE: share, 'QT_QPA_PLATFORM': 'offscreen', 'PYTHONUTF8': '1', **dict.fromkeys(('TEMP', 'TMP', 'TMPDIR'), str(folder))}
    began = time.monotonic()
    with open(folder.with_suffix('.txt'), 'w+', encoding='utf-8', errors='replace') as out:
        program = hidden.popen([sys.executable, '-m', 'pytest', '-q', '-rfE', f'--junitxml={folder}.xml', *args], cwd=ROOT, env=environment, stdout=out, stderr=out)
        try:
            code = program.wait(LIMIT_S)
        except Exception:                       # it hangs, or this script was stopped
            program.kill()
            code = -1
        out.seek(0)
        text = out.read()
    return Result(code, text, time.monotonic() - began)


def beside_each_other(heaps: list[tuple[list[str], str]], parts: int, folder: Path, run) -> list[Result]:
    """``parts`` of them at any time."""
    results: list[Result | None] = [None] * len(heaps)
    left = iter(enumerate(heaps))

    def work():
        for number, (names, share) in left:
            results[number] = run(['-m', 'not alone', *names], folder / str(number), share)
            done = sum(result is not None for result in results)
            print(f'  {done} of {len(heaps)} heaps, {results[number].count("passed")} passed in {results[number].seconds:.0f} s'
                  + (f', failed: {", ".join(results[number].failed)}' if results[number].failed else ''), flush=True)
    threads = [threading.Thread(target=work) for _ in range(parts)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def tell(tests: list[str]):
    """Name them where people look: here, beside the run in GitHub's list (annotations) and in its summary."""
    print('Passed only the second time, on their own:\n  ' + '\n  '.join(tests))
    if not (summary := os.environ.get('GITHUB_STEP_SUMMARY')):
        return
    for test in tests:
        print(f'::warning title=Failed once, then passed::{test}')
    with open(summary, 'a', encoding='utf-8') as out:
        out.write('### Failed once, then passed\n' + ''.join(f'- `{test}`\n' for test in tests))


def longest(folder: Path, count: int = 12) -> str:
    """The files that took longest, from pytest's own reports."""
    took: dict[str, float] = {}
    for report in folder.glob('*.xml'):
        for case in xml.parse(report).iter('testcase'):
            parts = case.get('classname', '').split('.')
            name = '/'.join(parts[:next((n for n, part in enumerate(parts, 1) if part.startswith('test_')), len(parts))]) + '.py'
            took[name] = took.get(name, 0) + float(case.get('time', 0))
    return ', '.join(f'{name} {seconds:.0f} s' for name, seconds in sorted(took.items(), key=lambda one: -one[1])[:count])


def alone(names: list[str]) -> list[str]:
    """The files that hold tests marked ``alone``."""
    return [name for name in names if 'mark.alone' in (ROOT / name).read_text('utf-8')]


def main(argv=None, run=pytest) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('only', nargs='*', help='test files or folders (none: all)')
    parser.add_argument('--parts', type=int, default=6 if os.name == 'nt' else 3)
    args = parser.parse_args(argv)
    if missing := [name for name in ('ffmpeg', 'ffprobe') if shutil.which(name) is None]:
        print('The tests need these programs: ' + ', '.join(missing))
        return 2
    names = files(args.only or os.environ.get(CHOICE, '').split())
    heaps, began = deal(names, args.parts), time.monotonic()
    print(f'{len(names)} test files, {args.parts} at a time…', flush=True)
    with tempfile.TemporaryDirectory(prefix='vt-', ignore_cleanup_errors=True) as temp:         # (short: a Mac's socket names have little room)
        folder = Path(temp)
        results = beside_each_other(heaps, args.parts, folder, run)
        if single := alone(names):
            results.append(run(['-m', 'alone', *single], folder / 'alone'))
            print(f'  alone: {results[-1].seconds / 60:.1f} minutes, {results[-1].count("passed")} passed', flush=True)
        failed = [name for result in results for name in result.failed]
        print('Longest: ' + longest(folder))
        if any(result.broken for result in results) or len(failed) > MOST:
            for result in results:
                if result.broken:
                    print(f'\nA part stopped before its end (exit code {result.code}, 0x{result.code & 0xFFFFFFFF:08X}):\n{result.text[-6000:]}')
                elif result.failed:
                    print('\n' + result.text[-8000:])
            print(f'\n{len(failed)} failed:\n  ' + '\n  '.join(failed))
            return 1
        if failed:
            for result in results:
                if result.failed:
                    print('\n' + result.text[-8000:])
            print(f'\n{len(failed)} failed. Once more, only those:', flush=True)
            again = run(failed, folder / 'again')
            if again.code:
                print(again.text[-8000:])
                print('\nFailed twice:\n  ' + '\n  '.join(again.failed or failed))
                return 1
            tell(failed)
    passed, skipped = (sum(result.count(word) for result in results) for word in ('passed', 'skipped'))
    print(f'All tests passed: {passed + len(failed)} ({skipped} skipped) in {(time.monotonic() - began) / 60:.1f} minutes.')
    return 0


if __name__ == '__main__':
    if os.name == 'nt' and (everything := winjob.Job.new()) is not None:
        everything.add_this_program()           # stopping this script stops the parts too
    share.take_half()
    sys.exit(main())
