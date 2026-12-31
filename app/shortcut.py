"""Create the 'Video Multitool' shortcut (no console window, own icon).

    python -m app.shortcut            -> shortcut in this project folder
    python -m app.shortcut --desktop  -> also one on the Desktop

Windows: a .lnk shortcut. Mac: a "Video Multitool.app" you can double-click or drag to the Dock.
"""
from __future__ import annotations

import argparse
import os
import sys
import plistlib
import shlex
import shutil
import threading
from pathlib import Path

from core import hidden
from core.identity import APP_ID, APP_NAME, BUNDLE_ID

ROOT = Path(__file__).resolve().parent.parent
DESCRIPTION = 'Everyday video jobs'   # in every shortcut this app makes; app.startmenu knows its own by it


def icon_path() -> Path:
    # Kept in the project folder, not AppData: when this runs from a packaged app (such as an MSIX
    # app), writes to AppData can be redirected to a private copy that Explorer cannot see.
    return ROOT / 'assets' / f'{APP_NAME}.ico'


def write_icon() -> Path:
    from PySide6.QtGui import QGuiApplication
    from core.theme import save_ico
    _app = QGuiApplication.instance() or QGuiApplication(["shortcut"])  # QImage needs an app object
    path = icon_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not save_ico(path):
        raise RuntimeError(f'Could not write {path}')
    return path


def refresh_icon() -> bool:
    """A copy run from the project folder: its icon file is written again when a new version brought another logo, and
    Explorer is told. Only a file that is there already (a shortcut or "Open with" uses it). Returns whether it was."""
    from core import system
    from core.theme import save_ico
    from . import fileassoc, launch
    path = icon_path()
    if not system.IS_WINDOWS or launch.packaged() or not path.is_file():
        return False
    fresh = path.with_name(f'{path.stem}-new.ico')
    try:
        if not save_ico(fresh):
            raise OSError(f'Could not write {fresh}')
        if fresh.read_bytes() == path.read_bytes():
            return False
        os.replace(fresh, path)
    finally:
        fresh.unlink(missing_ok=True)
    fileassoc.notify_shell()
    return True


def refresh_icon_in_background():
    """A moment after the start (``app.main``): the window does not wait for it."""
    from core import applog

    def work():
        try:
            refresh_icon()
        except OSError as error:                # in use, or a folder that cannot be written: the next start tries again
            applog.write(f'The icon file could not be written again: {error}')
    threading.Thread(target=work, name='refresh-icon', daemon=True).start()


def pythonw() -> Path:
    """The project's own ``.venv`` pythonw.exe when it exists, whichever Python runs this: the shortcut and
    "Open with" then start the same Python and Qt files, which stay in Windows' file cache. A second Python with its
    own copy of Qt would make a double-click on a file, with the app closed, read and virus-scan ~0.7 GB."""
    project = ROOT / '.venv' / 'Scripts' / 'pythonw.exe'
    if project.is_file():
        return project
    candidate = Path(sys.executable).with_name('pythonw.exe')
    return candidate if candidate.is_file() else Path(sys.executable)


def desktop_folder() -> Path:
    """The real Desktop (it can be renamed, e.g. 'Escritorio', or moved by OneDrive)."""
    result = hidden.run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                         "[Environment]::GetFolderPath('Desktop')"], capture_output=True, text=True)
    path = Path(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip() else None
    return path if path and path.is_dir() else Path.home() / 'Desktop'


def create(folder: Path) -> Path:
    """The shortcut to this copy in ``folder``: the project's pythonw.exe with run.pyw, or the downloaded app's own program."""
    from . import fileassoc
    link = folder / f'{APP_NAME}.lnk'
    program, script, icon = fileassoc.windows_paths()
    script_text = (
        '$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:MT_LINK); '
        '$s.TargetPath = $env:MT_TARGET; $s.Arguments = $env:MT_ARGS; '
        '$s.WorkingDirectory = $env:MT_DIR; $s.IconLocation = $env:MT_ICON; '
        f"$s.Description = '{DESCRIPTION}'; $s.Save()"
    )
    env = dict(os.environ, MT_LINK=str(link), MT_TARGET=str(program), MT_ARGS=f'"{script}"' if script else '',
               MT_DIR=str(ROOT if script else program.parent), MT_ICON=f'{icon},0')
    hidden.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', script_text], env=env, check=True,
               capture_output=True)
    return link


# ---------- Mac ----------

LOG_FILE = Path.home() / 'Library' / 'Logs' / f'{APP_NAME}.log'


def launcher_script(python: str) -> str:
    """The program inside the .app: starts the app with this Python and keeps its messages in a log file."""
    def quote(text):
        return shlex.quote(str(text))

    return ('#!/bin/sh\n'
            f'cd {quote(ROOT)} || exit 1\n'
            f'exec {quote(python)} {quote(ROOT / "run.pyw")} "$@" >> {quote(LOG_FILE)} 2>&1\n')


def made_here(bundle: Path) -> bool:
    """Is it a starter that ``create_mac`` made? The downloaded app has the same name and another identifier."""
    try:
        return plistlib.loads((bundle / 'Contents' / 'Info.plist').read_bytes()).get('CFBundleIdentifier') == BUNDLE_ID
    except (OSError, ValueError, AttributeError, plistlib.InvalidFileException):
        return False


def create_mac(folder: Path) -> Path:
    from .fileassoc import document_types
    from PySide6.QtGui import QGuiApplication
    from core.theme import save_icns
    _app = QGuiApplication.instance() or QGuiApplication(['shortcut'])
    bundle = folder / f'{APP_NAME}.app'
    if bundle.exists():
        if not made_here(bundle):
            raise FileExistsError(f'There is already another "{bundle.name}" in {folder}, perhaps the downloaded app. '
                                  'It was left as it is. Move it to another folder, or start that one.')
        shutil.rmtree(bundle)
    macos, resources = bundle / 'Contents' / 'MacOS', bundle / 'Contents' / 'Resources'
    macos.mkdir(parents=True)
    resources.mkdir()
    if not save_icns(resources / 'AppIcon.icns'):
        raise RuntimeError('Could not make the app icon (the macOS program "iconutil" failed).')
    launcher = macos / APP_ID
    launcher.write_bytes(launcher_script(sys.executable).encode())
    launcher.chmod(0o755)
    plist = {'CFBundleName': APP_NAME, 'CFBundleDisplayName': APP_NAME,
             'CFBundleIdentifier': BUNDLE_ID, 'CFBundleExecutable': APP_ID,
             'CFBundleIconFile': 'AppIcon', 'CFBundlePackageType': 'APPL', 'CFBundleVersion': '1',
             'NSHighResolutionCapable': True,
             # offered in Finder's "Open with" for video files (Viewer, rank Alternate: never takes a default)
             'CFBundleDocumentTypes': document_types()}
    (bundle / 'Contents' / 'Info.plist').write_bytes(plistlib.dumps(plist))
    return bundle


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='python -m app.shortcut')
    parser.add_argument('--desktop', action='store_true', help='also put a shortcut on the Desktop')
    args = parser.parse_args(argv)
    if sys.platform == 'darwin':
        make, desktop = create_mac, Path.home() / 'Desktop'
    elif os.name == 'nt':
        make, desktop = create, None
    else:
        print('Shortcuts can only be made on Windows and Mac.')
        return 1
    try:
        print(f'created: {make(ROOT)}')
        if args.desktop:
            print(f'created: {make(desktop or desktop_folder())}')
    except FileExistsError as error:
        print(error)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
