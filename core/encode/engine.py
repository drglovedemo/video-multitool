"""What this computer's ffmpeg can do."""
from __future__ import annotations

import os
import re
import threading

from .. import proc
from ..errors import MultitoolError, ToolMissing
from .codecs import GRAPHICS, SOFTWARE, graphics
from .settings import FORMATS

_TEST_TIME = 30         # s; a graphics driver that hangs must not hold the job


class Engine:
    def __init__(self, ffmpeg: str):
        self.ffmpeg = ffmpeg
        self.encoders = frozenset(re.findall(r'^\s*[VA][.A-Z]{5}\s+(?!=)(\S+)', self._ask('-encoders'), re.M))
        self.filters = frozenset(re.findall(r'^\s*[.A-Z]{2,3}\s+(\S+)\s+\S+->\S+', self._ask('-filters'), re.M))
        self._works: dict[str, bool] = {}
        self._graphics: dict[str, str | None] = {}
        self._deep: dict[str, bool] = {}
        self._lock = threading.Lock()

    def _ask(self, *what: str) -> str:
        return proc.run([self.ffmpeg, '-hide_banner', *what], timeout=_TEST_TIME).stdout

    def has(self, encoder: str) -> bool:
        return encoder in self.encoders

    def works(self, encoder: str) -> bool:
        """A real one-second encode, once. A graphics-card encoder is listed also where the card or driver cannot do it."""
        with self._lock:
            if encoder not in self._works:
                self._works[encoder] = self.has(encoder) and self._try(encoder)
            return self._works[encoder]

    def _try(self, encoder: str) -> bool:
        try:
            software = encoder in SOFTWARE.values()
            how = ['-c:v:0', encoder] if software else graphics(encoder, 'good', False)
            done = proc.run([self.ffmpeg, '-hide_banner', '-nostdin', '-v', 'error', '-f', 'lavfi', '-i',
                             'color=gray:s=640x360:r=30:d=1', '-pix_fmt', 'yuv420p' if software else 'nv12',
                             *how, '-f', 'null', '-'], timeout=_TEST_TIME, check=False)
        except ToolMissing:
            raise
        except MultitoolError:          # it hangs
            return False
        return not done.returncode

    def deep(self, codec: str) -> bool:
        """Whether its software encoder makes more than 8 bits for each colour, as HDR needs. VP9 for the Mac often cannot."""
        if codec not in self._deep:
            self._deep[codec] = 'p10le' in self._ask('-h', f'encoder={SOFTWARE[codec]}')
        return self._deep[codec]

    def find_graphics(self, codec: str) -> str | None:
        """The graphics-card encoder that really works here for this codec. Tries them the first time (a second or so)."""
        if codec not in self._graphics:
            self._graphics[codec] = next((name for name in GRAPHICS.get(codec, ()) if self.works(name)), None)
        return self._graphics[codec]

    def graphics(self, codec: str) -> str | None:
        """What ``find_graphics`` found, without starting anything; None before."""
        return self._graphics.get(codec)

    def formats(self) -> dict[str, tuple[str, ...]]:
        """The formats to offer, each with the codecs this ffmpeg can make."""
        offered = {name: tuple(codec for codec in codecs if self.has(SOFTWARE[codec])) for name, codecs in FORMATS.items()}
        return {name: codecs for name, codecs in offered.items() if codecs}


_engines: dict[tuple, Engine] = {}
_engines_lock = threading.Lock()


def engine() -> Engine:
    """Asked once per ffmpeg file; again after another one was installed or chosen."""
    path = proc.exe('ffmpeg')
    stat = os.stat(path)
    key = (path, stat.st_size, stat.st_mtime_ns)
    with _engines_lock:
        if key not in _engines:
            _engines[key] = Engine(path)
        return _engines[key]


def known_deep(codec: str) -> bool:
    """What ``Engine.deep`` last found, without starting anything; True before."""
    return all(found._deep.get(codec, True) for found in list(_engines.values())[-1:])
