"""What the timing tools share: made-up clips, throw-away settings, this app and a sister app, and saving what was measured. Not part of the app.

Everything lies in one temporary folder. The apps are started on a desktop nobody sees (``hidden_desktop``), with the volume at 0 and muted."""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import statistics
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
from core import hidden, identity  # noqa: E402

WORK = Path(tempfile.gettempdir()) / 'video-multitool-perf'
RESULTS = ROOT / 'perf' / f'results-{"windows" if os.name == "nt" else "mac"}.json'


# The pythonw.exe of a virtual environment only starts the real one and waits for it (a few hundredths of a second, the same for every app). The
# real one is started here, told the same as it would be told: only a program started directly can be asked to run as if it were in front.
PYTHON = Path(getattr(sys, '_base_executable', sys.executable)).with_name('pythonw.exe')
VENV = Path(sys.executable).with_name('pythonw.exe') if sys.prefix != sys.base_prefix else None


def in_venv(program: Path | None) -> dict[str, str]:
    return {'__PYVENV_LAUNCHER__': str(program)} if program else {}


# ----- made-up files -----
def make(path: Path, *options) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        half = path.with_name('half-' + path.name)
        hidden.run([shutil.which('ffmpeg') or 'ffmpeg', '-loglevel', 'error', '-y', *map(str, options), str(half)], check=True)
        half.rename(path)
    return path


def clip(name: str = 'Clip', seconds: int = 60, size: str = '1920x1080') -> Path:
    """An ordinary video of today: H.264 with AAC sound, 30 frames a second, moving all over."""
    return make(WORK / 'clips' / f'{name} {size}.mp4', '-f', 'lavfi', '-i', f'testsrc2=size={size}:rate=30:duration={seconds}', '-f', 'lavfi', '-i',
                f'sine=frequency=330:sample_rate=48000:duration={seconds}', '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
                '-g', '60', '-c:a', 'aac', '-movflags', '+faststart')


def song() -> Path:
    return make(WORK / 'clips' / 'Song.mp3', '-f', 'lavfi', '-i', 'sine=frequency=330:duration=60', '-b:a', '192k', '-metadata', 'title=Song')


def many(kind: str, count: int) -> Path:
    """A folder with ``count`` small files of their own, 100 in each subfolder: 'video' or 'image'."""
    folder = WORK / f'{count} {kind}'
    if (folder / 'whole').exists():
        return folder / 'files'
    if kind == 'video':
        one = make(WORK / 'clips' / 'tiny.mp4', '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=10:duration=2', '-f', 'lavfi', '-i',
                   'sine=duration=2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac')
    else:
        one = make(WORK / 'clips' / 'tiny.jpg', '-f', 'lavfi', '-i', 'testsrc2=size=1200x800:rate=1:duration=1', '-frames:v', '1')
    data = one.read_bytes()
    for number in range(count):
        place = folder / 'files' / f'Folder {number // 100:02}'
        place.mkdir(parents=True, exist_ok=True)
        (place / f'File {number:04}{one.suffix}').write_bytes(data)
    (folder / 'whole').touch()
    return folder / 'files'


# ----- the apps -----
class App:
    """This app or a sister app built on the same base: a project folder, or a packaged program. It is asked for its name, which decides what its
    settings, its window and its files are called. ``folder@pythonw.exe``: a project folder with the Python of another environment; what that
    compiles is kept in the temporary folder, so nothing is written there."""

    def __init__(self, place):
        place, _, venv = str(place).partition('@')
        self.place, self.venv, self.foreign = Path(place).resolve(), Path(venv).absolute() if venv else VENV, bool(venv)
        self.packaged = self.place.suffix == '.exe'
        self.title = self.place.stem if self.packaged else self._title()
        self.sister = self.title != identity.APP_NAME
        self.prefix = self.title.upper().replace(' ', '_')
        self.name = ('sister app' if self.sister else 'this app') + (', packaged' if self.packaged else ', source')
        self.folder = self.place.parent if self.packaged else self.place

    def _title(self) -> str:
        for place in ('core/identity.py', 'packager/recipe.py'):
            if (self.place / place).is_file() and (found := re.search(r"^(?:APP_)?NAME = '(.+?)'", (self.place / place).read_text('utf-8'), re.M)):
                return found[1]
        raise SystemExit(f'{self.place} is not an app of this kind.')

    def to_open(self) -> Path:
        """What it is started with: a video, or for the sister app a song."""
        return song() if self.sister else clip()

    def command(self, *files) -> list[str]:
        return [str(part) for part in (*([self.place] if self.packaged else [PYTHON, self.place / 'run.pyw']), *files)]

    def surroundings(self, **more) -> tuple[dict, Path]:
        """(environment, folder of its settings) for one copy with new settings."""
        folder = WORK / 'settings' / uuid.uuid4().hex[:8]
        folder.mkdir(parents=True)
        player = {'volume': 0, 'muted': True, 'volume_scale': 1, 'media_keys': False, 'eq_on': False}
        saved = {'language': 'en', 'output_root': str(WORK / 'out'), 'player_media_keys': False, 'update_checked': time.time(), 'player': player,
                 'appearance': 'dark', **more}
        (folder / 'settings.json').write_text(json.dumps(saved), 'utf-8')
        env = {**os.environ, f'{self.prefix}_CONFIG': str(folder / 'settings.json'), f'{self.prefix}_INSTANCE': f'perf-{folder.name}'}
        env.pop('QT_QPA_PLATFORM', None)
        if not self.packaged:
            env |= in_venv(self.venv) | ({'PYTHONPYCACHEPREFIX': str(WORK / 'compiled')} if self.foreign else {})
        return env, folder


def apart(places) -> list[App]:
    """The apps at these places; two of the same kind (before and after a change) get a number behind their name."""
    apps = [App(place) for place in places]
    names = [app.name for app in apps]
    for number, app in enumerate(apps, 1):
        if names.count(app.name) > 1:
            app.name += f' #{number}'
    return apps


def fresh_copy(app: App) -> App:
    """The packaged app as a new copy that Windows has never read: it is written past Windows' memory for files (robocopy /J), so its first start
    comes from the disk, and the virus scanner looks at every file. ``throw_away`` it afterwards."""
    folder = WORK / 'fresh' / uuid.uuid4().hex[:8] / app.folder.name
    done = hidden.run(['robocopy', str(app.folder), str(folder), '/E', '/J', '/NFL', '/NDL', '/NJH', '/NJS', '/NP'], capture_output=True)
    if done.returncode >= 8:                                # (below that, robocopy means it went well)
        raise RuntimeError(f'the copy failed ({done.returncode})')
    return App(folder / app.place.name)


def throw_away(app: App):
    """Only ever a copy made by ``fresh_copy``."""
    if app.folder.is_relative_to(WORK / 'fresh'):
        shutil.rmtree(app.folder.parent, ignore_errors=True)


# ----- what was found -----
def row(values) -> dict:
    values = [float(value) for value in values]
    return {'median': round(statistics.median(values), 2), 'lowest': round(min(values), 2), 'highest': round(max(values), 2), 'runs': len(values)}


def keep(group: str, rows: dict[str, list | dict], save: bool, unit: str = 'ms'):
    """Print the rows of one measurement, and with ``save`` put them into the results file (in the place of the group's earlier ones)."""
    rows = {name: values if isinstance(values, dict) else row(values) for name, values in rows.items()}
    print(f'\n{group} ({unit}){"":<8}median   lowest  highest  runs')
    for name, one in rows.items():
        print(f'  {name:<58}{one["median"]:>9}{one["lowest"]:>9}{one["highest"]:>9}{one["runs"]:>6}', flush=True)
    if save:
        from core import __version__
        found = json.loads(RESULTS.read_text('utf-8')) if RESULTS.exists() else {}
        found[group] = {'unit': unit, 'version': __version__, 'date': time.strftime('%Y-%m-%d'), 'rows': rows}
        found['computer'] = f'{platform.system()} {platform.release()}, {os.cpu_count()} processors, Python {platform.python_version()}'
        RESULTS.write_bytes((json.dumps(found, indent=1, ensure_ascii=False) + '\n').encode())
