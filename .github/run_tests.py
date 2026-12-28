"""Run all tests; when a few failed, run those once more. A test that then passes failed by chance (a slow machine): the run is green,
and the test is named in the run's summary and as a warning, so it is not forgotten. A crash, a time limit or many failures are
never repeated.

    python .github/run_tests.py
"""
from __future__ import annotations

import configparser
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import hidden  # noqa: E402 (found only with the line above)

FAILED = 1                  # pytest's exit code for "some tests failed"; every other one is something worse
MOST = 5                    # more than this at once is no chance
LAST = Path('.pytest_cache/v/cache/lastfailed')


def pytest(*args: str) -> int:
    # pytest.ini switches off its memory (no folder of its own in the project): without that nobody knows what failed
    ini = configparser.ConfigParser()
    ini.read('pytest.ini', 'utf-8')
    options = ini['pytest']['addopts'].replace('-p no:cacheprovider', '')
    return hidden.run([sys.executable, '-m', 'pytest', '-q', '-o', f'addopts={options}', *args]).returncode


def failed_tests() -> list[str]:
    try:
        return sorted(json.loads(LAST.read_text('utf-8')))
    except (OSError, ValueError):
        return []


def tell(tests: list[str]):
    """Name them where people look: beside the run (GitHub's annotations) and in its summary."""
    for test in tests:
        print(f'::warning title=Failed once, then passed::{test}')
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as out:
            out.write('### Failed once, then passed\n' + ''.join(f'- `{test}`\n' for test in tests))


def main(run=pytest) -> int:
    code = run()
    tests = failed_tests() if code == FAILED else []
    if not tests or len(tests) > MOST:
        return code
    print(f'\n{len(tests)} failed. Once more, only those:', flush=True)
    again = run('--last-failed', '--last-failed-no-failures', 'none')
    if again == 0:
        tell(tests)
    return again


if __name__ == '__main__':
    result = main()
    print(f'pytest exit code: {result} (0x{result & 0xFFFFFFFF:08X})')
    sys.exit(result)
