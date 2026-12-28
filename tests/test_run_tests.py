"""How GitHub runs the tests (.github/run_tests.py): a failure by chance is repeated once and always named."""
import importlib.util
import json
from pathlib import Path

import pytest

PLACE = Path(__file__).resolve().parents[1] / '.github' / 'run_tests.py'


@pytest.fixture
def script(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location('run_tests', PLACE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'LAST', tmp_path / 'lastfailed')
    monkeypatch.setenv('GITHUB_STEP_SUMMARY', str(tmp_path / 'summary.md'))
    module.failed = lambda count: module.LAST.write_text(json.dumps({f'tests/test_a.py::test_{n}': True for n in range(count)}))
    return module


def answers(*codes):
    calls, left = [], list(codes)

    def run(*args):
        calls.append(args)
        return left.pop(0)
    run.calls = calls
    return run


def test_what_passes_the_second_time_is_green_and_named(script, capsys, tmp_path):
    script.failed(2)
    run = answers(1, 0)
    assert script.main(run) == 0 and run.calls[1][0] == '--last-failed'
    assert capsys.readouterr().out.count('::warning') == 2
    assert 'test_a.py::test_1' in (tmp_path / 'summary.md').read_text('utf-8')


def test_a_real_failure_stays_red(script, tmp_path):
    script.failed(1)
    assert script.main(answers(1, 1)) == 1 and not (tmp_path / 'summary.md').exists()


@pytest.mark.parametrize('code, count', [(0, 0), (3, 1), (0xC0000005, 1), (1, 6), (1, 0)])
def test_crashes_and_many_failures_are_not_repeated(script, code, count):
    script.failed(count)
    assert script.main(run := answers(code)) == code and len(run.calls) == 1
