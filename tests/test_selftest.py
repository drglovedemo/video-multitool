"""Settings → Advanced → Run tests: building the pytest command and reading its output.

These never start pytest themselves (that would run the tests inside the tests).
"""
from types import SimpleNamespace

import pytest

from app import selftest
from core.errors import MultitoolError
from tests.pages import using


def test_command_per_suite():
    suites = selftest.suites()
    for suite in suites:
        args = selftest.command(suite.key)
        assert args[1:3] == ['-m', 'pytest'] and args[3:3 + len(suite.folders)] == suite.folders
        assert suite.title and '--online' not in args
        for folder in suite.folders:
            assert (selftest.ROOT / folder).is_dir(), (suite.key, folder)
    with pytest.raises(MultitoolError):
        selftest.command('Nope')


@using('convert')
def test_there_is_a_suite_for_everything_each_page_and_the_shared_parts(monkeypatch):
    """A new page is in the list by itself, under its own title; one without tests is not."""
    def page(name, title):
        return SimpleNamespace(name=name, spec=SimpleNamespace(title=title) if title else None)
    monkeypatch.setattr(selftest.registry, 'discover', lambda: [page('convert', 'Convert'), page('untested', None)])
    found = {suite.key: suite for suite in selftest.suites()}
    assert list(found)[0] == selftest.ALL and list(found)[-1] == selftest.SHARED
    assert found['convert'].title == 'Convert' and found['convert'].folders == ['tools/convert/tests']
    assert 'untested' not in found
    assert set(found[selftest.ALL].folders) >= {'tests', 'tools'}


def test_parse_result_lines():
    assert selftest.parse_line('tools/convert/tests/test_convert.py::test_save PASSED            [ 42%]') == \
        ('tools/convert/tests/test_convert.py::test_save', 'PASSED', 42)
    assert selftest.parse_line('tests/test_media.py::test_x[mp4] FAILED [100%]') == \
        ('tests/test_media.py::test_x[mp4]', 'FAILED', 100)
    assert selftest.parse_line('tests/test_a.py::test_b SKIPPED (needs --online)  [  3%]') == \
        ('tests/test_a.py::test_b', 'SKIPPED', 3)
    assert selftest.parse_line('collecting ... collected 168 items') is None


def test_parse_summary():
    assert selftest.parse_summary('===== 2 failed, 150 passed, 3 skipped in 95.12s (0:01:35) =====') == \
        '2 failed, 150 passed, 3 skipped in 95.12s (0:01:35)'
    assert selftest.parse_summary('============ FAILURES ============') is None
