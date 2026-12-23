"""Runs the app's own automatic tests (pytest) from Settings → Advanced, as a background job.

The tests run in a separate Python process, with their own temporary settings and output folder (see conftest.py), so
they never touch your real settings, videos or output folder. What can be tested is built from the pages that are there
(``app.registry``): a new page brings its own entry.
A packaged build has no Python and no test files: there ``unavailable`` says so and the button is off.
"""
from __future__ import annotations

import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from core import proc
from core.errors import MultitoolError

from . import launch, registry, texts

ROOT = Path(__file__).resolve().parent.parent

ALL, SHARED = 'all', 'shared'           # the two sets that are not a page (their keys; a page's key is its id)

# 'tools/convert/tests/test_convert.py::test_save PASSED     [ 42%]'
_RESULT = re.compile(r'^(?P<test>\S+::\S+)\s+(?P<outcome>PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)'
                     r'(?:\s.*?)?(?:\[\s*(?P<percent>\d+)%\])?\s*$')
# '==== 2 failed, 150 passed, 3 skipped in 95.12s (0:01:35) ===='
_COLLECTED = re.compile(r'collected (\d+) items?')
_SUMMARY = re.compile(r'^=+ (?P<text>.*\d+ (?:passed|failed|error|errors|skipped|deselected|warnings?|xfailed|'
                      r'xpassed|no tests ran).*) =+$')


@dataclass(frozen=True)
class Suite:
    key: str
    title: str               # shown in Settings, in the language in use
    folders: list[str]       # the test folders, relative to ROOT


def suites() -> list[Suite]:
    """What can be tested: everything, each page that has tests (also one that did not load), the app itself."""
    pages = []
    for tool in registry.discover():
        folder = f'tools/{tool.name}/tests'
        if (ROOT / folder).is_dir():
            pages.append(Suite(tool.name, tool.spec.title if tool.spec else tool.name, [folder]))
    return [Suite(ALL, texts.SUITE_ALL, ['tests', 'tools']), *pages, Suite(SHARED, texts.SUITE_SHARED, ['tests'])]


def _suite(key: str) -> Suite:
    found = next((suite for suite in suites() if suite.key == key), None)
    if found is None:
        raise MultitoolError(texts.UNKNOWN_SUITE.format(suite=key))
    return found


@dataclass
class Outcome:
    passed: bool
    summary: str             # pytest's own last line, e.g. '150 passed, 3 skipped in 95.12s'
    failures: list[str]      # 'file::test' of every failed or broken test


def unavailable() -> str:
    """Why Run tests cannot work in this copy of the app, or '' when it can."""
    return texts.TESTS_PACKAGED if launch.packaged() else ''


def command(key: str) -> list[str]:
    return [python(), '-m', 'pytest', *_suite(key).folders, '-v', '--tb=short', '--color=no', '-p', 'no:cacheprovider']


def python() -> str:
    """python.exe rather than pythonw.exe (the app runs under pythonw, which has no console output)."""
    exe = Path(sys.executable)
    console = exe.with_name('python.exe')
    return str(console if exe.name.lower() == 'pythonw.exe' and console.is_file() else exe)


def parse_line(line: str):
    """(test, outcome, percent or None) for a pytest -v result line, else None."""
    match = _RESULT.match(line.strip())
    if not match:
        return None
    percent = match.group('percent')
    return match.group('test'), match.group('outcome'), int(percent) if percent else None


def parse_summary(line: str) -> str | None:
    match = _SUMMARY.match(line.strip())
    return match.group('text') if match else None


def run(job, key: str) -> Outcome:
    """Body of the background job: run the tests, report progress, return (or raise) the outcome."""
    if unavailable():
        raise MultitoolError(unavailable())
    try:
        import pytest  # noqa: F401   (only to give a clear message if it is missing)
    except ImportError:
        raise MultitoolError(texts.TESTS_NOT_INSTALLED) from None
    failures: list[str] = []
    summary = ''
    counts = {'passed': 0, 'failed': 0, 'done': 0, 'total': 0}
    started = time.monotonic()
    job.log(texts.LOG_TESTS_RUNNING.format(suite=_suite(key).title))
    job.report(None, texts.TESTS_STARTING)

    def on_line(line: str):
        nonlocal summary
        collected = _COLLECTED.search(line)
        if collected and not counts['total']:
            counts['total'] = int(collected.group(1))
        result = parse_line(line)
        if result:
            test, outcome, percent = result
            counts['done'] += 1
            if percent is None and counts['total']:
                percent = min(100, 100 * counts['done'] // counts['total'])
            if outcome in ('FAILED', 'ERROR'):
                failures.append(test)
                counts['failed'] += 1
                job.log(f'✗ {outcome}: {test}')
            elif outcome in ('PASSED', 'XFAIL', 'XPASS'):
                counts['passed'] += 1
            text = texts.TESTS_PASSED_COUNT.format(count=counts['passed'])
            if counts['failed']:
                text += ', ' + texts.TESTS_FAILED_COUNT.format(count=counts['failed'])
            job.report(percent, f'{text} · {test.split("::")[-1]}')
            return
        found = parse_summary(line)
        if found:
            summary = found
        elif failures and line.strip():
            job.log(line)   # after a failure, pytest prints why: keep it in the log

    code = proc.stream(command(key), on_stdout=on_line, on_stderr=job.log, cancel=job.token, cwd=ROOT)
    summary = summary or texts.TESTS_FINISHED_IN.format(seconds=f'{time.monotonic() - started:.0f}')
    job.log(texts.LOG_TESTS_FINISHED.format(summary=summary))
    if code == 5:
        raise MultitoolError(texts.TESTS_NONE)
    if code not in (0, 1):
        raise MultitoolError(texts.TESTS_COULD_NOT_RUN.format(code=code))
    if code == 1 or failures:
        names = '\n'.join(failures[:10]) + ('\n…' if len(failures) > 10 else '')
        raise MultitoolError(f'{summary}\n{names}')
    return Outcome(True, summary, [])
