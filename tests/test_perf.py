"""The timing tools in ``perf/``: what they share. (Nothing is timed here, and no app is started.)"""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'perf'))
import common  # noqa: E402

sys.path.remove(str(ROOT / 'perf'))


def test_the_middle_and_the_spread_of_several_runs():
    assert common.row([3, 1, 2]) == {'median': 2.0, 'lowest': 1.0, 'highest': 3.0, 'runs': 3}


def test_saving_changes_only_its_own_group_and_names_no_computer(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(common, 'RESULTS', tmp_path / 'results.json')
    common.keep('one', {'a': [1, 2, 9]}, True)
    common.keep('two', {'b': [5]}, True, 'MB')
    common.keep('one', {'c': [7]}, True)
    common.keep('three', {'d': [7]}, False)
    found = json.loads(common.RESULTS.read_text('utf-8'))
    assert found['one']['rows'] == {'c': common.row([7])} and found['two']['unit'] == 'MB' and 'three' not in found
    assert set(found) == {'one', 'two', 'computer'} and 'processors' in found['computer']
    import platform
    assert platform.node().lower() not in common.RESULTS.read_text('utf-8').lower()


def test_it_knows_the_two_apps_and_gives_each_its_own_settings(monkeypatch, tmp_path):
    monkeypatch.setattr(common, 'WORK', tmp_path)
    place = tmp_path / 'sister'
    (place / 'packager').mkdir(parents=True)
    (place / 'packager' / 'recipe.py').write_text("import os\nNAME = 'Other Tool'\n")
    video, sister = common.App(ROOT), common.App(place)
    assert (video.name, sister.name, sister.title) == ('this app, source', 'sister app, source', 'Other Tool')
    assert common.App(tmp_path / 'Other Tool.exe').name == 'sister app, packaged'
    env, folder = video.surroundings()
    assert Path(env['VIDEO_MULTITOOL_CONFIG']).parent == folder and folder.is_relative_to(tmp_path)
    saved = json.loads(Path(env['VIDEO_MULTITOOL_CONFIG']).read_text('utf-8'))
    assert saved['player']['volume'] == 0 and saved['player']['muted'] and not saved['player']['media_keys']
    assert sister.surroundings()[0]['OTHER_TOOL_CONFIG'] and env['VIDEO_MULTITOOL_INSTANCE'] != video.surroundings()[0]['VIDEO_MULTITOOL_INSTANCE']


@pytest.mark.skipif(os.name != 'nt', reason='the invisible desktop is a Windows thing')
def test_a_program_on_the_invisible_desktop_is_not_slowed_down(tmp_path):
    """Windows would give it the slow cores only, and every number would be too high."""
    sys.path.insert(0, str(ROOT / 'perf'))
    try:
        import hidden_desktop
    finally:
        sys.path.remove(str(ROOT / 'perf'))
    out = tmp_path / 'out.txt'
    code = ("import ctypes, sys, time; from ctypes import wintypes as w; time.sleep(0.3)\n"
            "class T(ctypes.Structure): _fields_ = [('version', w.ULONG), ('control', w.ULONG), ('state', w.ULONG)]\n"
            "k = ctypes.WinDLL('kernel32'); t = T(1, 0, 0)\n"
            "k.GetProcessInformation(w.HANDLE(-1), 4, ctypes.byref(t), 12)\n"
            "open(sys.argv[1], 'w').write(f'{t.control} {t.state} {k.GetConsoleWindow()}')\n")
    program = hidden_desktop.run([common.PYTHON, '-c', code, out], dict(os.environ))
    assert program.wait(30) == 0 and out.read_text() == '5 0 0'
