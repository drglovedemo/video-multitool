"""Where each long film was left, so that it goes on there: ``player.json`` beside the settings. No Qt.

It is written in the background and while something plays: the settings, which hold the whole queue, are only written when something
changes, so after a power cut the newest place is here."""
from __future__ import annotations

import json
import os
import threading
from collections import OrderedDict
from pathlib import Path

from . import logic

VERSION = 1
MOST = 200                      # films
LONG = 600.0                    # seconds: shorter ones start at their beginning
FROM = 30.0                     # nobody misses the first seconds
UNTIL = 0.95                    # after that it was seen


class Places:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._films: OrderedDict[str, float] = OrderedDict()
        self._last: tuple[str, float] = '', 0.0         # the file that was open, however short
        self._lock = threading.Lock()
        self._asked = self._written = 0                 # which saving is the newest
        self._load()

    def _load(self):
        """Somebody may have edited it: what does not fit is left out."""
        try:
            saved = json.loads(self.path.read_text('utf-8'))
            if saved['version'] != VERSION:
                return
            name, seconds = saved['last']
            if isinstance(name, str) and logic.seconds_of(seconds) is not None:
                self._last = name, float(seconds)
            self._films.update((name, float(seconds)) for name, seconds in saved['films'].items() if logic.seconds_of(seconds))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass

    def of(self, path) -> float:
        """0.0: from the beginning."""
        return self._films.get(str(path), 0.0)

    def last(self, path) -> float | None:
        return self._last[1] if self._last[0] == str(path) else None

    def keep(self, path, seconds: float, length: float, film: bool):
        name = str(path)
        self._last = name, seconds
        self._films.pop(name, None)
        if film and length >= LONG and FROM <= seconds <= UNTIL * length:
            self._films[name] = seconds
            while len(self._films) > MOST:
                self._films.popitem(last=False)

    def forget(self, path):
        self._films.pop(str(path), None)

    def save(self, wait: bool = False):
        data = json.dumps({'version': VERSION, 'last': [self._last[0], round(self._last[1], 3)],
                           'films': {name: round(seconds, 1) for name, seconds in self._films.items()}}, ensure_ascii=False)
        self._asked += 1
        if wait:
            self._write(data, self._asked)
        else:
            threading.Thread(target=self._write, args=(data, self._asked), name='player-places', daemon=True).start()

    def _write(self, data: str, number: int):
        with self._lock:
            if number < self._written:              # a newer one was quicker
                return
            self._written = number
            temp = self.path.with_suffix('.tmp')
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with open(temp, 'w', encoding='utf-8') as out:
                    out.write(data)
                    out.flush()
                    os.fsync(out.fileno())          # else a power cut can leave an empty file under the real name
                os.replace(temp, self.path)
            except (OSError, ValueError):           # it is only a help: the next time writes it again
                pass
