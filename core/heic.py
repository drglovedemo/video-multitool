"""Saving a picture as HEIC. No Qt.

On a Mac the encoder (x265, inside pillow-heif) calls ``nice()`` in each of its threads. macOS counts that for the whole program, and nobody but an
administrator can take it back: after one picture everything the app did, and every program it started, ran at the lowest priority until it was closed.
So on a Mac the encoder works in a program of its own: this app once more, with ``ASKED`` on its command line, without a window and without Qt
(``run.pyw``). It gets the pixels, gives the file back and ends. (On Windows x265 lowers only its own threads.) If that program cannot be started, the
encoder works here with one thread: about four times slower, but then it never calls ``nice()``."""
from __future__ import annotations

import io
import json
import os
import struct
import subprocess
import sys
import threading
from pathlib import Path

from . import applog, hidden, system

ASKED = '--save-heic'
ONE_THREAD = {'x265:pools': 'none'}         # no threads of x265's own, and so no ``nice()``
LOOK_S = 0.1                                # how often it is looked whether the person has cancelled
_ERRORS = {'ValueError': ValueError, 'MemoryError': MemoryError}        # the caller tells these from the others


def save(picture, quality: int, profile: bytes | None = None, details: bytes | None = None, check=lambda: None) -> bytes:
    """The file's bytes. ``check()`` raises when it was cancelled; it is asked while the encoder works."""
    if system.IS_MAC:
        try:
            return _elsewhere(picture, quality, profile, details, check)
        except _NoHelper as error:
            applog.write(f'HEIC is saved here, more slowly: {error}')
            return _here(picture, quality, profile, details, enc_params=dict(ONE_THREAD))
    return _here(picture, quality, profile, details)


class _NoHelper(Exception):
    """The program that saves could not be started, or gave no answer."""


def _here(picture, quality: int, profile, details, **more) -> bytes:
    import pillow_heif
    pillow_heif.register_heif_opener()
    out = io.BytesIO()
    picture.save(out, 'HEIF', quality=quality, **({'icc_profile': profile} if profile else {}), **({'exif': details} if details else {}), **more)
    return out.getvalue()


# ----- the program of its own -----

def command() -> list[str]:
    root = Path(__file__).resolve().parent.parent
    return [sys.executable, ASKED] if getattr(sys, 'frozen', False) else [sys.executable, str(root / 'run.pyw'), ASKED]


def _elsewhere(picture, quality: int, profile, details, check) -> bytes:
    pixels, profile, details = picture.tobytes(), profile or b'', details or b''
    head = json.dumps({'mode': picture.mode, 'size': picture.size, 'quality': quality, 'profile': len(profile), 'details': len(details)}).encode()
    check()
    try:
        helper = hidden.popen(command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              env={**os.environ, 'PYINSTALLER_RESET_ENVIRONMENT': '1'})
    except OSError as error:
        raise _NoHelper(type(error).__name__) from None
    answer: list = []

    def talk():
        try:
            answer.extend(helper.communicate(b''.join((struct.pack('>I', len(head)), head, profile, details, pixels))))
        except (OSError, ValueError):           # it has ended, or was ended
            pass
    talking = threading.Thread(target=talk, name='save-heic', daemon=True)
    talking.start()
    try:
        while talking.is_alive():
            talking.join(LOOK_S)
            check()
    finally:
        if helper.poll() is None:
            helper.kill()
        talking.join(5)
    made, said = answer or (b'', b'')
    if helper.returncode == 0 and made:
        return made
    name, _, words = said.decode('utf-8', 'replace').strip().rpartition('\n')[2].partition(': ')
    if name not in _ERRORS and name != 'RuntimeError':
        raise _NoHelper(f'code {helper.returncode}')
    raise _ERRORS.get(name, RuntimeError)(words)


def child() -> int:
    """What ``ASKED`` does: one picture from the input to the output. A problem is the last line of the error output, "ValueError: …"."""
    try:
        from PIL import Image
        with os.fdopen(0, 'rb') as inside:
            head = json.loads(inside.read(struct.unpack('>I', inside.read(4))[0]))
            profile, details, pixels = inside.read(head['profile']), inside.read(head['details']), inside.read()
        made = _here(Image.frombytes(head['mode'], tuple(head['size']), pixels), head['quality'], profile, details)
        with os.fdopen(1, 'wb') as outside:
            outside.write(made)
        return 0
    except Exception as error:
        name = type(error).__name__ if type(error).__name__ in _ERRORS else 'RuntimeError'
        os.write(2, f'{name}: {" ".join(str(error).split())[:300]}\n'.encode('utf-8', 'replace'))
        return 1
