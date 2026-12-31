"""No window of a program the app, its tests or its tools start may ever show: all starts go through ``core.hidden``."""
import ast
import os
import re
import sys
from pathlib import Path

import pytest

from core import hidden

ROOT = Path(__file__).resolve().parent.parent
SKIPPED = {'.venv', 'dist', 'build', '.git', '.claude', '__pycache__'}
STARTS = {'run', 'call', 'check_call', 'check_output', 'getoutput', 'getstatusoutput'}
# What only one file may use, and for what.
ALLOWED = {('core/hidden.py', 'subprocess.Popen'), ('core/hidden.py', 'subprocess.run'),
           ('core/winjob.py', 'CreateProcessW'),                    # Popen, but in a job from the first moment
           ('perf/hidden_desktop.py', 'CreateProcessW'),            # on a desktop nobody sees, which Popen cannot do
           ('core/widgets.py', 'os.startfile')}                     # opens a folder in Explorer when the user asks for it


def files():
    for folder, folders, names in os.walk(ROOT):
        folders[:] = [name for name in folders if name not in SKIPPED]
        yield from (Path(folder) / name for name in names)


def starts(code: str):
    """The ways to start a program in this Python code that could open a window."""
    tree = ast.parse(code)
    called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            owner = node.value.id if isinstance(node.value, ast.Name) else ''
            name = node.attr
            if owner in ('subprocess', 'sp') and (name in STARTS or name == 'Popen' and id(node) in called):
                yield f'subprocess.{name}'
            elif owner == 'os' and re.fullmatch(r'system|popen|startfile|(spawn|exec|posix_spawn)\w*', name):
                yield f'os.{name}'
            elif name in ('DETACHED_PROCESS', 'CREATE_NEW_CONSOLE', 'startDetached', 'create_subprocess_exec',
                          'create_subprocess_shell', 'ProcessPoolExecutor'):
                yield name
            elif re.fullmatch(r'CreateProcess\w*|ShellExecute\w*|WinExec', name):
                yield name
        elif isinstance(node, ast.ImportFrom) and node.module in ('subprocess', 'os', 'concurrent.futures'):
            yield from (f'from {node.module} import {alias.name}' for alias in node.names
                        if alias.name in STARTS | {'Popen', 'system', 'popen', 'startfile', 'ProcessPoolExecutor'})
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [alias.name for alias in node.names] + [getattr(node, 'module', None) or '']
            yield from (name for name in names if name.split('.')[0] == 'multiprocessing' or name == 'QProcess')
        elif isinstance(node, ast.keyword) and node.arg == 'shell' and getattr(node.value, 'value', None) is not False:
            yield 'shell='
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            for line in node.value.splitlines():                # code that a test hands to another Python, or PowerShell
                if re.search(r'subprocess\.(run|call|Popen|check_\w+)\(', line) and 'creationflags=0x08000000' not in node.value:
                    yield 'a start inside a text'
                if re.search(r'Start-Process\s+-', line) and '-NoNewWindow' not in line:
                    yield 'Start-Process'


def test_every_program_is_started_without_a_window():
    found = []
    for path in files():
        name = path.relative_to(ROOT).as_posix()
        if path.suffix in ('.py', '.pyw', '.spec') and name != 'tests/test_hidden.py':
            found += [(name, start) for start in starts(path.read_text(encoding='utf-8')) if (name, start) not in ALLOWED]
        elif path.suffix in ('.bat', '.cmd', '.vbs', '.ps1'):
            found.append((name, 'a script with a window of its own'))
    assert found == []


@pytest.mark.parametrize('code', ['subprocess.run(["x"])', 'subprocess.Popen(["x"])', 'f(run=subprocess.run)', 'os.system("x")',
                                  'os.startfile("x")', 'x(creationflags=subprocess.DETACHED_PROCESS)', 'import multiprocessing',
                                  'from subprocess import run', 'from PySide6.QtCore import QProcess', 'hidden.run("x", shell=True)',
                                  'CODE = "subprocess.run([1])"', 'S = "Start-Process -FilePath x"', 'k.CreateProcessW(1)'])
def test_the_check_finds(code):
    assert list(starts(code))


def test_the_check_lets_through():
    code = 'def f(p: subprocess.Popen): return hidden.run(["x"], stdin=subprocess.DEVNULL)\nS = "Start-Process -FilePath x -NoNewWindow"'
    assert list(starts(code)) == []


CONSOLE = 'import ctypes; k = ctypes.windll.kernel32; print(k.GetConsoleWindow(), k.GetConsoleCP() > 0)'
# This one also starts a program of its own the careless way: it must share the console without a window.
CARELESS = f'import subprocess, sys; subprocess.run([sys.executable, "-c", {CONSOLE!r}])'  # noqa


@pytest.mark.skipif(os.name != 'nt', reason='Windows only')
@pytest.mark.parametrize('code', [CONSOLE, CARELESS], ids=['the program', 'what it starts'])
@pytest.mark.parametrize('start', [hidden.popen, hidden.on_its_own], ids=['popen', 'on its own'])
def test_a_program_gets_a_console_without_a_window(tmp_path, code, start):
    out = tmp_path / 'out.txt'
    with open(out, 'w') as file:
        assert start([sys.executable, '-c', code], stdout=file).wait(60) == 0
    assert out.read_text().split() == ['0', 'True']         # no window, and a console that its own programs share
