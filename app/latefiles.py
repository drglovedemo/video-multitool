"""Files that Explorer sent to a page while a question was open, and whose answer was a restart (another language, an update, the move to Programs): they
stand beside the settings until the next copy starts, a moment later, and shows them. Without that they would vanish without a word. No Qt."""
from __future__ import annotations

import json
import time

from core import applog, settings

NAME = 'files-for-the-next-start.json'          # it holds file names, and is gone as soon as it was read
FRESH_S = 600                                   # a start an hour later is not that restart any more


def _path():
    return settings.config_path().with_name(NAME)


def keep(waiting: list[tuple[str, list[str]]]) -> None:
    """``waiting``: (a page's id, its files)."""
    try:
        _path().write_bytes(json.dumps({'at': time.time(), 'files': [[page, [str(path) for path in paths]] for page, paths in waiting]}).encode())
    except OSError as error:
        applog.write(f'Files that waited could not be kept: {type(error).__name__}')


def take() -> list[tuple[str, list[str]]]:
    """What the copy before this one kept, once."""
    path = _path()
    try:
        saved = json.loads(path.read_bytes())
        path.unlink()
        fresh = 0 <= time.time() - saved['at'] < FRESH_S
        return [(page, paths) for page, paths in saved['files'] if isinstance(page, str) and paths and all(isinstance(one, str) for one in paths)] if fresh else []
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        return []
