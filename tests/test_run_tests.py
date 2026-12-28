"""How GitHub runs the tests (.github/run_tests.py): a failure by chance is repeated once and always named."""
import importlib.util
import json
import shutil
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


def test_pytest_really_repeats_only_what_failed(script, monkeypatch, tmp_path):
    """With the real pytest and this project's pytest.ini, which switches off what it needs to remember a failure."""
    shutil.copy(PLACE.parents[1] / 'pytest.ini', tmp_path)
    (tmp_path / 'tests').mkdir()
    (tmp_path / 'tests' / 'test_chance.py').write_text(
        "from pathlib import Path\nDONE = Path(__file__).with_name('done.txt')\n\n\ndef test_fine():\n"
        "    DONE.write_text((DONE.read_text() if DONE.exists() else '') + 'x')\n\n\ndef test_by_chance():\n"
        "    tried = DONE.with_name('tried')\n    first = not tried.exists()\n    tried.touch()\n    assert not first\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(script, 'LAST', Path('.pytest_cache/v/cache/lastfailed'))
    assert script.main() == 0
    assert (tmp_path / 'tests' / 'done.txt').read_text() == 'x'         # the one that passed ran once
    assert 'test_by_chance' in (tmp_path / 'summary.md').read_text('utf-8')


@pytest.mark.parametrize('code, count', [(0, 0), (3, 1), (0xC0000005, 1), (1, 6), (1, 0)])
def test_crashes_and_many_failures_are_not_repeated(script, code, count):
    script.failed(count)
    assert script.main(run := answers(code)) == code and len(run.calls) == 1
