"""Build the Windows app for a release on this PC (docs/packaging.md, "Publishing a release"). packager/release.py runs it by itself.

    python packager/windows_build.py [--anyway]

It builds the files of the commit that is checked out here, in an environment of its own (build/win-env, exactly the locked packages), starts
the app hidden with its start-up check, looks for private names of this computer in it and writes dist/windows-build.json: which files the app
was made from. ``--anyway``: a test copy, also with changes that are not committed; release.py does not take that one. Not part of the app.
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import hidden  # noqa: E402
from packager import recipe, share  # noqa: E402

ENV = recipe.BUILD / 'win-env'
PAPER = recipe.DIST / 'windows-build.json'


def folder_sum(folder: Path) -> str:
    """One number for a folder's files, names and contents."""
    total = hashlib.sha256()
    for path in sorted(path for path in folder.rglob('*') if path.is_file()):
        total.update(path.relative_to(folder).as_posix().encode() + b'\0' + hashlib.sha256(path.read_bytes()).digest())
    return total.hexdigest()


def problem(paper: dict, version: str, tree: str, folder: Path) -> str:
    """Why the app in ``folder`` cannot be released ('' if it can)."""
    if paper.get('version') != version or paper.get('tree') != tree:
        return 'The Windows app here was built from other files than the target.'
    if not folder.is_dir() or folder_sum(folder) != paper.get('sum'):
        return 'The Windows app here is not the one that was built and checked.'
    return ''


def private_names() -> list[str]:
    """What says whose computer this is, as it can stand in a file: the home folder, the user's name as a folder, the computer's name."""
    home, user, computer = str(Path.home()), getpass.getuser(), platform.node()
    return [home, home.replace('\\', '/'), home.replace('\\', '\\\\'), f'\\{user}\\', f'/{user}/', *([computer] if len(computer) > 4 else [])]


def names_in(folder: Path, names: list[str]) -> list[str]:
    """The files in ``folder`` that hold one of these names, in any case, as plain text or as Windows writes it (UTF-16)."""
    wanted = [text.lower().encode(coding) for text in names if text for coding in ('utf-8', 'utf-16-le')]
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob('*') if path.is_file() and not path.is_symlink()
                  and any(name in data for data in [path.read_bytes().lower()] for name in wanted))


def run(*args) -> None:
    if hidden.run([str(arg) for arg in args], cwd=ROOT).returncode:
        sys.exit(f'Failed: {" ".join(map(str, args[:4]))}…')


def git(*args) -> str:
    return hidden.run(['git', *args], cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf-8').stdout.strip()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--anyway', action='store_true', help='a test copy, also of changes that are not committed')
    args = parser.parse_args(argv)
    if sys.platform != 'win32':
        sys.exit('This builds the Windows app: run it on Windows.')
    wanted = (ROOT / '.python-version').read_text('utf-8').strip()
    if platform.python_version_tuple()[:2] != tuple(wanted.split('.')[:2]):
        sys.exit(f'This is Python {platform.python_version()}, but the app is built with {wanted}.')
    changes = git('status', '--porcelain')
    if changes and not args.anyway:
        sys.exit('There are changes here that are not committed. Nothing was built.')
    share.take_half()
    PAPER.unlink(missing_ok=True)
    own = ENV / 'Scripts' / 'python.exe'
    if not own.exists():
        run(sys.executable, '-m', 'venv', ENV)
    run(own, '-m', 'pip', 'install', '-q', '--disable-pip-version-check', '-r', ROOT / 'packager' / 'requirements-build.txt')
    run(own, ROOT / 'packager' / 'build.py')
    app = recipe.DIST / recipe.NAME
    if found := names_in(app, private_names()):
        sys.exit('The app holds a name of this computer, so it is not for a release:\n  ' + '\n  '.join(found[:20]))
    if not changes:
        PAPER.write_bytes(json.dumps({'version': recipe.version(), 'tree': git('rev-parse', 'HEAD^{tree}'), 'sum': folder_sum(app)},
                                     indent=1).encode())
    print('The Windows app is ready and starts: dist/' + recipe.NAME)
    return 0


if __name__ == '__main__':
    sys.exit(main())
