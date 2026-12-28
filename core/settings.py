"""User settings, stored as JSON in %APPDATA%\\Video Multitool\\settings.json (Windows) or
~/Library/Application Support/Video Multitool/settings.json (Mac).

Set the VIDEO_MULTITOOL_CONFIG environment variable to use a different file
(the tests do this so they never touch your real settings).
"""
from __future__ import annotations

import copy
import json
import logging
import math
import os
import re
import threading
import time
from pathlib import Path

from . import identity, looks, system

APP_NAME = identity.APP_NAME
SAVE_TRIES, SAVE_STEP_S = 3, 0.02       # a save tries this often at once (it runs on the window's thread: never long),
RETRY_S, RETRY_STEP_S = 5.0, 0.25       # then goes on in the background for this long

KEEP_DATE = 'keep_original_date'       # new files get the date of the file they were made from (core.safety)
TELL_WHEN_DONE = 'tell_when_done'     # a sign in the taskbar when long work is done and the window is not in front
PLAY_OPENED = 'play_opened_files'       # files opened with the app (a double-click, "Open with") play at once in Player

DEFAULTS = {
    'output_root': str(system.videos_dir() / APP_NAME),
    # Optional full paths; empty means "find it on PATH".
    'tool_paths': {'ffmpeg': '', 'ffprobe': ''},
    # How many videos are worked on at the same time; 0 = automatic (see core.parallel).
    'parallel_files': 0,
    # Small animations that soften things appearing or moving (core.motion); off also when the computer asks
    # for reduced motion.
    'animations': True,
    PLAY_OPENED: True,
    KEEP_DATE: False,
    TELL_WHEN_DONE: True,
    # Look of the window (core.theme): 'system' (follow Windows/macOS), 'light' or 'dark'.
    'appearance': 'system',
    # Its look: one of core.looks.KEYS. (Not for a new installation: see Settings.load.)
    looks.SETTING: looks.DEFAULT,
    # Self-update of the packaged app (app/update): when GitHub was last asked (seconds since 1970; at most once
    # a day at start-up), and the newer release found then (None: none).
    'update_checked': 0,
    'update_found': None,
}


def config_path() -> Path:
    override = os.environ.get(identity.ENV_CONFIG)
    if override:
        return Path(override)
    return system.app_data_dir(APP_NAME) / 'settings.json'


def as_json(data, **options) -> bytes:
    """``data`` as the text of a file. A name with half a character in it (Windows allows that, and a program that shortens
    names can leave one) cannot be written as it is; it is then written in \\u signs, which read back as the same name."""
    try:
        return json.dumps(data, ensure_ascii=False, **options).encode('utf-8')
    except UnicodeEncodeError:
        return json.dumps(data, **options).encode('ascii')


def _same(old, new) -> bool:
    """Would ``new`` be saved exactly as ``old`` is? Compared as written to settings.json, so True and 1, or 1 and 1.0,
    count as different (a plain ``==`` says they are equal)."""
    try:
        return json.dumps(old, sort_keys=True) == json.dumps(new, sort_keys=True)
    except (TypeError, ValueError):
        return False


def _fits(standard, value) -> bool:
    """Is ``value`` the kind of thing this setting holds? A number may be whole or not; a setting that is empty (None) as
    standard takes anything."""
    if standard is None:
        return True
    if isinstance(standard, bool) or isinstance(value, bool):
        return isinstance(standard, bool) and isinstance(value, bool)
    if isinstance(standard, (int, float)):
        return isinstance(value, (int, float)) and math.isfinite(value)
    return isinstance(value, type(standard))


def _look_in(damaged: bytes) -> str:
    """The look a damaged settings file names, if that part can still be read."""
    found = re.search(rb'"%s":\s*"(\w+)"' % looks.SETTING.encode(), damaged)
    return looks.usable(found.group(1).decode('ascii', 'replace') if found else None)


def _merge(defaults, saved, wrong: list | None = None, inside: str = ''):
    """``saved`` over ``defaults``. A value of another kind than its standard one is left out, at any depth, and its name goes
    into ``wrong``: whoever edited settings.json by hand gets the standard value there, not an app or a page that fails."""
    result = copy.deepcopy(defaults)
    for key, value in saved.items():
        if not _fits(defaults.get(key), value):
            if wrong is not None:
                wrong.append(f'{inside}{key}')
        elif isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value, wrong, f'{inside}{key}.')
        else:
            result[key] = value
    return result


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else config_path()
        self._lock = threading.RLock()
        self._data = copy.deepcopy(DEFAULTS)
        self._listeners = []
        self.problem: tuple[str, Path | None, str] | None = None   # set by load(), see there
        self._hold_saves = False
        self._unsaved = False                       # the newest values are not in the file yet (save() failed)
        self._save_error: OSError | None = None
        self._told = False                          # save_failed was called and nothing could be saved since
        self._retry: threading.Thread | None = None
        self.save_failed = None                     # called with the error (on any thread) when saving keeps failing
        self.load()

    def load(self):
        """Read settings.json. A file that is damaged (not valid settings) is moved aside as
        ``settings.broken-<date>.json`` and the standard settings are used, so the next save does not destroy it;
        ``problem`` then says what happened (the window shows it once), as it does for single values that cannot be
        used (their standard values are used). Where nothing was ever saved, the app is new here and starts in the look for
        new installations (``core.looks.FOR_NEW``); whoever used it before keeps their look, also when the file is damaged and the
        look can still be read in it. A file that cannot be read right now (in use,
        no permission) is left as it is and is not written over during this run."""
        with self._lock:
            self.problem = None
            self._hold_saves = False
            try:
                raw = self.path.read_bytes()
            except FileNotFoundError:           # first start: nothing saved yet, or a damaged file was moved aside and nothing saved since
                aside = self._last_damaged()
                self._data[looks.SETTING] = looks.FOR_NEW if aside is None else _look_in(aside)
                return
            except OSError as error:
                self._data = copy.deepcopy(DEFAULTS)
                self._hold_saves = True
                self.problem = ('unreadable', None, str(error))
                return
            try:
                saved = json.loads(raw.decode('utf-8'))
                if not isinstance(saved, dict):
                    raise ValueError('settings.json does not hold a list of settings')
            except (ValueError, RecursionError) as error:         # includes bad text encoding, and lists in lists without end
                self._data = copy.deepcopy(DEFAULTS)
                self._data[looks.SETTING] = _look_in(raw)
                self.problem = ('damaged', self._move_aside(), str(error))
                return
            # A value of the wrong kind (settings.json edited by hand, say) would stop the window from opening
            saved = {key: value for key, value in saved.items() if value is not None or DEFAULTS.get(key) is None}
            wrong: list[str] = []
            self._data = _merge(DEFAULTS, saved, wrong)
            if not Path(self._data['output_root']).expanduser().is_absolute():     # results would go wherever the app was started
                self._data['output_root'] = DEFAULTS['output_root']
                wrong.append('output_root')
            if wrong:
                self.problem = ('values', None, ', '.join(wrong))

    def _last_damaged(self) -> bytes | None:
        """What the last damaged file held that was moved aside; None if there is none."""
        try:
            kept = max(self.path.parent.glob(f'{self.path.stem}.broken-*{self.path.suffix}'), default=None)
            return None if kept is None else kept.read_bytes()
        except OSError:
            return b''

    def _move_aside(self) -> Path | None:
        """Keep a damaged settings file under a new name next to it; None if even that failed."""
        stamp = time.strftime('%Y%m%d-%H%M%S')
        for number in range(100):
            suffix = '' if number == 0 else f'-{number + 1}'
            target = self.path.with_name(f'{self.path.stem}.broken-{stamp}{suffix}{self.path.suffix}')
            if target.exists():
                continue
            try:
                os.replace(self.path, target)
                return target
            except OSError:
                break
        self._hold_saves = True             # could not keep a copy: do not write over the damaged file
        return None

    def save(self):
        """Write settings.json. A file that is busy for a moment (a virus scanner, a backup) is not an error:
        the values stay in use, a few quick tries follow, then more in the background, and only when those fail too is
        ``save_failed`` told. The next change and closing the app (``flush``) try again."""
        with self._lock:
            if self._hold_saves:            # the saved file could not be read or kept: leave it alone
                return
            self._unsaved = True
            for attempt in range(SAVE_TRIES):
                if self._write():
                    return
                if attempt < SAVE_TRIES - 1:
                    time.sleep(SAVE_STEP_S)
            if self._retry is None:
                self._retry = threading.Thread(target=self._keep_trying, name='save-settings', daemon=True)
                self._retry.start()

    def _write(self) -> bool:
        """One try at writing the file; False when the system refuses. Call with the lock held."""
        text = as_json(self._data, indent=2)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix('.tmp')
            with open(temp, 'wb') as out:
                out.write(text)
                out.flush()
                os.fsync(out.fileno())      # else a power cut can leave an empty file under the real name
            os.replace(temp, self.path)
        except OSError as error:
            self._save_error = error
            return False
        self._unsaved = self._told = False
        return True

    def _keep_trying(self):
        end = time.monotonic() + RETRY_S
        while True:
            time.sleep(RETRY_STEP_S)
            with self._lock:
                if not self._unsaved or self._write():
                    self._retry = None
                    return
                if time.monotonic() < end:
                    continue
                self._retry = None
                tell, self._told = not self._told, True
                error = self._save_error
            break
        if tell:
            if self.save_failed is not None:
                self.save_failed(error)
            else:
                logging.getLogger(__name__).warning('The settings could not be saved: %s', error)

    def flush(self, seconds: float = 1.0) -> bool:
        """Closing the app: values that could not be saved yet get a last chance. False: they are lost."""
        end = time.monotonic() + seconds
        while True:
            with self._lock:
                if self._hold_saves or not self._unsaved or self._write():
                    return True
            if time.monotonic() >= end:
                return False
            time.sleep(RETRY_STEP_S / 5)

    def get(self, key, default=None):
        with self._lock:
            return copy.deepcopy(self._data.get(key, default))

    def set(self, key, value):
        with self._lock:
            self._data[key] = copy.deepcopy(value)
            self.save()
        for listener in list(self._listeners):
            listener(key)

    def section(self, name: str, defaults: dict | None = None) -> dict:
        """A tool's own settings block, merged over the tool's defaults."""
        saved = self.get(name, {}) or {}
        return _merge(defaults or {}, saved if isinstance(saved, dict) else {})

    def update_section(self, name: str, **values):
        """Change some settings of a tool's block. Nothing is written when they already have these values
        (a page stores its choices as it is built: that would write settings.json at every start with nothing changed)."""
        with self._lock:
            block = self._data.get(name)
            if not isinstance(block, dict):
                block = {}
            elif all(key in block and _same(block[key], value) for key, value in values.items()):
                return
            block.update(copy.deepcopy(values))
            self._data[name] = block
            self.save()
        for listener in list(self._listeners):
            listener(name)

    def on_change(self, listener):
        self._listeners.append(listener)


_current: Settings | None = None
_current_lock = threading.Lock()


def current() -> Settings:
    global _current
    with _current_lock:
        if _current is None or _current.path != config_path():
            _current = Settings()
        return _current


def reset():
    """Forget the cached settings (used by tests)."""
    global _current
    with _current_lock:
        _current = None
