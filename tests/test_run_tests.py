"""How all tests are run (packager/run_tests.py): in parts, none left out, and a failure by chance is repeated once and always named."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import hidden
from packager import run_tests, share
from packager.run_tests import Result

GREEN = Result(0, '12 passed, 2 skipped in 3.21s')


def red(*names, code=1):
    return Result(code, ''.join(f'FAILED {name} - assert 1 == 2\n' for name in names) + f'{len(names)} failed, 9 passed in 3.21s')


@pytest.fixture
def one_heap_each(monkeypatch):
    monkeypatch.setattr(run_tests, 'deal', lambda names, parts: [(['tests/test_a.py'], '')] * parts)


@pytest.fixture
def summary(monkeypatch, tmp_path, one_heap_each):
    path = tmp_path / 'summary.md'
    monkeypatch.setenv('GITHUB_STEP_SUMMARY', str(path))
    monkeypatch.delenv(run_tests.CHOICE, raising=False)
    monkeypatch.setattr(run_tests, 'alone', lambda names: [])
    return path


def answers(*parts, again=None):
    """A stand-in for pytest: ``parts`` one after the other, then the repeat."""
    left, calls = list(parts), []

    def run(args, folder, share=''):
        if folder.name == 'again':
            calls.append(args)
            assert again is not None, 'it was repeated'
            return again
        return left.pop(0)
    run.calls = calls
    return run


def test_every_test_file_is_run_once_and_a_long_one_in_pieces():
    names = run_tests.files()
    parts = run_tests.split(names, 5)
    assert len(parts) == 5 and sorted(name for part in parts for name in part) == names and len(names) > 100
    dealt = run_tests.deal(names, 5)
    whole, pieces = [heap for heap, share in dealt if not share], {}
    for heap, share in dealt:
        if share:
            pieces.setdefault(heap[0], []).append(share)
            assert len(heap) == 1
    assert sorted([name for heap in whole for name in heap] + [*pieces]) == names and 'tests/test_layout.py' in pieces
    for shares in pieces.values():
        assert set(shares) == {f'{number}/{len(shares)}' for number in range(len(shares))} and len(set(shares)) == len(shares)
    assert set(run_tests.SLOW) <= set(names)                            # none was renamed
    assert run_tests.split(['a', 'b'], 5, weight=len) == [['a'], ['b']]
    assert run_tests.split(['a', 'b', 'c'], 2, weight={'a': 5, 'b': 3, 'c': 1}.get) == [['a'], ['b', 'c']]


def test_only_the_chosen_files_are_run():
    assert run_tests.files(['tests/test_media.py']) == ['tests/test_media.py']
    assert run_tests.files(['tests\\test_media.py', 'tests/test_media.py']) == ['tests/test_media.py']
    page = run_tests.files(['tools/convert'])
    assert page and all(name.startswith('tools/convert/tests/') for name in page)
    for odd in ('tests/none.py', '; echo x', '--online', 'tests/test_med'):
        with pytest.raises(SystemExit, match='no tests'):
            run_tests.files([odd])


def test_tests_that_need_the_computer_to_themselves_are_found():
    assert set(run_tests.alone(run_tests.files())) >= {'tests/test_proc_cancel.py', 'tests/test_encode_make.py'}
    assert 'tests/test_version.py' not in run_tests.alone(run_tests.files())


def test_the_result_is_read_from_pytests_own_words():
    said = Result(1, """..F.
FAILED tests/test_a.py::test_b[one - two] - assert 1 == 2
ERROR tests/test_c.py::test_d
1 failed, 12 passed, 3 skipped, 1 error in 3.21s""")
    assert said.count('passed') == 12 and said.count('skipped') == 3 and Result(5, 'no tests ran').count('passed') == 0
    assert said.failed == ['tests/test_a.py::test_b[one - two]', 'tests/test_c.py::test_d'] and not said.broken
    assert Result(1, 'something odd').broken and Result(0xC0000005, said.text).broken and Result(2, '').broken and Result(-1, '').broken
    assert not Result(0, '').broken and not Result(5, 'no tests ran').broken            # a part may hold only tests that run alone


def test_what_passes_the_second_time_is_green_and_named(summary, capsys):
    run = answers(red('tests/test_a.py::test_0', 'tests/test_a.py::test_1'), GREEN, again=GREEN)
    assert run_tests.main(['--parts', '2'], run) == 0 and run.calls == [['tests/test_a.py::test_0', 'tests/test_a.py::test_1']]
    said = capsys.readouterr().out
    assert said.count('::warning') == 2 and 'Passed only the second time' in said
    assert 'test_a.py::test_1' in summary.read_text('utf-8')


def test_a_real_failure_stays_red(summary):
    assert run_tests.main(['--parts', '1'], answers(red('tests/test_a.py::test_0'), again=red('tests/test_a.py::test_0'))) == 1
    assert not summary.exists()


@pytest.mark.parametrize('bad', [[red('a.py::t', code=3)], [red('a.py::t', code=0xC0000005), GREEN], [red(), GREEN],
                                 [red(*(f'a.py::t{n}' for n in range(3))), red(*(f'b.py::t{n}' for n in range(3)))]],
                         ids=['pytest itself', 'a crash', 'no list', 'six in all'])
def test_crashes_and_many_failures_are_not_repeated(summary, bad):
    assert run_tests.main(['--parts', str(len(bad))], answers(*bad)) == 1


def test_five_failures_are_repeated_and_the_alone_ones_count_too(summary, monkeypatch):
    monkeypatch.setattr(run_tests, 'alone', lambda names: ['tests/test_a.py'])
    four = red(*(f'a.py::t{n}' for n in range(4)))
    assert run_tests.main(['--parts', '1'], answers(four, red('b.py::x'), again=GREEN)) == 0
    assert run_tests.main(['--parts', '1'], answers(four, red('b.py::x', 'b.py::y'))) == 1


def test_with_the_real_pytest(monkeypatch, tmp_path, capsys):
    """This project's pytest.ini, a test that fails by chance, one marked alone, and a temporary folder of its own for each heap."""
    summary = tmp_path / 'summary.md'
    monkeypatch.setenv('GITHUB_STEP_SUMMARY', str(summary))
    monkeypatch.delenv(run_tests.CHOICE, raising=False)
    (tmp_path / 'pytest.ini').write_bytes((run_tests.ROOT / 'pytest.ini').read_bytes())
    (tmp_path / 'tests').mkdir()
    (tmp_path / 'tests' / 'test_chance.py').write_text(
        "from pathlib import Path\nimport tempfile\nimport pytest\nHERE = Path(__file__).parent\n\n\n"
        "def test_fine():\n    with open(HERE / 'done.txt', 'a') as out:\n        out.write(tempfile.gettempdir() + '\\n')\n\n\n"
        "@pytest.mark.alone\ndef test_alone():\n    test_fine()\n\n\n"
        "def test_by_chance():\n    tried = HERE / 'tried'\n    first = not tried.exists()\n    tried.touch()\n    assert not first\n")
    (tmp_path / 'tests' / 'test_other.py').write_text(
        "from pathlib import Path\nimport tempfile\n\n\ndef test_fine():\n"
        "    (Path(__file__).parent / 'other.txt').write_text(tempfile.gettempdir())\n")
    monkeypatch.setattr(run_tests, 'ROOT', tmp_path)
    assert run_tests.main(['--parts', '2']) == 0, capsys.readouterr().out
    done = (tmp_path / 'tests' / 'done.txt').read_text().split('\n')[:-1]
    assert len(done) == 2                                                # each once: what passed is not repeated
    folders = {*done, (tmp_path / 'tests' / 'other.txt').read_text()}
    assert len(folders) == 3 and Path(done[1]).name == 'alone' and not any(Path(folder).exists() for folder in folders)
    assert 'test_by_chance' in summary.read_text('utf-8') and 'All tests passed: 4 ' in capsys.readouterr().out


def test_a_long_files_pieces_leave_no_test_out(monkeypatch):
    import conftest
    told = []
    config = SimpleNamespace(getoption=lambda _name: True, hook=SimpleNamespace(pytest_deselected=lambda items: told.append(len(items))))
    found = []
    for piece in range(3):
        monkeypatch.setenv(run_tests.SHARE, f'{piece}/3')
        items = list(range(10))
        conftest.pytest_collection_modifyitems(config, items)
        found += items
    assert sorted(found) == list(range(10)) and told == [6, 7, 7]


COUNT = ('import ctypes; mine, all_ = ctypes.c_size_t(), ctypes.c_size_t(); ctypes.windll.kernel32.GetProcessAffinityMask('
         'ctypes.c_void_p(-1), ctypes.byref(mine), ctypes.byref(all_)); print(mine.value.bit_count())')


@pytest.mark.skipif(os.name != 'nt', reason='a rented Mac is used whole')
def test_the_tests_and_all_they_start_keep_to_half_of_the_computer():
    code = ('from packager import share; import os, sys; from core import hidden; share.take_half();'
            'hidden.run([sys.executable, "-c", ' + repr(COUNT) + '])')
    done = hidden.run([sys.executable, '-c', code], cwd=run_tests.ROOT, capture_output=True, text=True)
    assert int(done.stdout) == share.half() <= max(1, os.cpu_count() // 2), done.stderr
