"""HEIC is saved through core/heic.py, which keeps the app's priority on a Mac (tests/test_heic.py)."""
from PIL import Image

from core import heic
from tools.images import convert


def test_the_page_saves_through_it(monkeypatch):
    asked = []
    monkeypatch.setattr(heic, 'save', lambda picture, quality, profile, details, check: asked.append((picture.size, quality, picture.info)) or b'x')
    picture = Image.new('RGB', (320, 200))
    picture.info['something'] = 1
    assert convert.encode(picture, 'heic', 65, None, None) == b'x' and asked == [((320, 200), 65, {})]
