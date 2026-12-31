"""Saving HEIC without lowering the whole app's priority on a Mac (core/heic.py). The program of its own really runs here, on every system."""
from __future__ import annotations

import io
import os
import sys
import threading
import time

import pytest
from PIL import Image

from core import heic, system
from core.errors import Cancelled

pytest.importorskip('pillow_heif')
mac = pytest.mark.skipif(sys.platform != 'darwin', reason='Mac only')


def a_picture(size=(320, 200), mode='RGB') -> Image.Image:
    return Image.effect_noise(size, 60).convert(mode)


def opened(data: bytes) -> Image.Image:
    import pillow_heif
    pillow_heif.register_heif_opener()
    back = Image.open(io.BytesIO(data))
    back.load()
    return back


def nothing():
    pass


@pytest.mark.parametrize('mode', ['RGB', 'RGBA'])
def test_the_program_of_its_own_gives_the_same_file(mode):
    from PIL import ImageCms
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    exif = Image.Exif()
    exif[271] = 'A camera'
    picture = a_picture(mode=mode)
    there = heic._elsewhere(picture, 65, profile, exif.tobytes(), nothing)
    back, here = opened(there), opened(heic._here(picture, 65, profile, exif.tobytes()))
    assert back.size == picture.size and back.mode == mode and back.tobytes() == here.tobytes()
    assert back.info['icc_profile'] == profile and back.getexif()[271] == 'A camera'


def test_a_problem_comes_back_as_what_it_was():
    with pytest.raises(ValueError):
        heic._elsewhere(a_picture(), 65, None, b'Exif\x00\x00' + b'x' * 5, _once(ValueError('stop')))
    broken = a_picture()
    broken.tobytes = lambda: b'too little'
    with pytest.raises(ValueError):
        heic._elsewhere(broken, 65, None, None, nothing)


def _once(error):
    def check():
        raise error
    return check


def test_cancel_ends_it_at_once(monkeypatch):
    monkeypatch.setattr(heic, 'command', lambda: [sys.executable, '-c', 'import time; time.sleep(60)'])
    begun, asked = time.monotonic(), []

    def check():
        asked.append(1)
        if len(asked) > 3:
            raise Cancelled()
    with pytest.raises(Cancelled):
        heic._elsewhere(a_picture(), 65, None, None, check)
    assert time.monotonic() - begun < 10
    assert not [thread for thread in threading.enumerate() if thread.name == 'save-heic']


@pytest.mark.parametrize('command', [['no such program at all'], [sys.executable, '-c', 'raise SystemExit(7)'], [sys.executable, '-c', 'pass']])
def test_without_it_the_picture_is_saved_all_the_same(monkeypatch, command):
    monkeypatch.setattr(heic, 'command', lambda: command)
    monkeypatch.setattr(system, 'IS_MAC', True)
    asked = []
    real = heic._here
    monkeypatch.setattr(heic, '_here', lambda *args, **more: asked.append(more) or real(*args, **more))
    assert opened(heic.save(a_picture(), 65)).size == (320, 200)
    assert asked == [{'enc_params': heic.ONE_THREAD}]           # one thread: that never lowers anything


@mac
@pytest.mark.parametrize('what', ['heic', 'heic, cancelled', 'heic, without the program', 'read heic', 'avif', 'read avif', 'webp', 'jpg'])
def test_the_apps_priority_stays_what_it_is(tmp_path, monkeypatch, what):
    """Measured in a program that has done nothing else: it can only be lowered once."""
    from core import hidden
    code = f'''
import os, sys, io
sys.path.insert(0, {str(system.__file__.rsplit("core", 1)[0])!r})
from PIL import Image
from core import heic, hidden
from tools.images import convert
picture, what = Image.effect_noise((1600, 1200), 60).convert("RGB"), {what!r}
before = os.getpriority(os.PRIO_PROCESS, 0)
if what == "heic, cancelled":
    asked = []
    def check():
        asked.append(1)
        if len(asked) > 2: raise KeyError
    try: convert.encode(picture, "heic", 65, None, None, check)
    except KeyError: pass
elif what == "heic, without the program":
    heic.command = lambda: ["no such program"]
    convert.encode(picture, "heic", 65, None, None)
else:
    kind = what.removeprefix("read ")
    data = convert.encode(picture, kind, 65, None, None)
    if what.startswith("read "):
        from pathlib import Path
        path = Path({str(tmp_path)!r}) / f"a.{{kind}}"; path.write_bytes(data); convert.load(path)
print(before, os.getpriority(os.PRIO_PROCESS, 0))
'''
    done = hidden.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    before, after = map(int, done.stdout.split()[-2:])
    assert after == before, what


def test_the_page_saves_through_it(monkeypatch):
    from tools.images import convert
    asked = []
    monkeypatch.setattr(heic, 'save', lambda picture, quality, profile, details, check: asked.append((picture.size, quality, picture.info)) or b'x')
    assert convert.encode(a_picture(), 'heic', 65, None, None) == b'x' and asked == [((320, 200), 65, {})]
