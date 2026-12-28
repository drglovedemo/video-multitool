"""Pictures with 10 bits a colour, which Qt hands over but does not turn into colours when the processor took them apart."""
import pytest
from PySide6.QtGui import QImage

from conftest import ffmpeg
from core import media
from core.playback import Picture, Player


@pytest.fixture(scope='module')
def deep(tmp_path_factory):
    file = tmp_path_factory.mktemp('deep') / 'deep.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'color=0xC03020:s=320x180:r=10:d=3', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p10le',
           '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', file)
    return file


def shown(qtbot, deep):
    player = Player()
    picture = Picture(player)
    picture.resize(640, 360)
    qtbot.addWidget(picture)
    picture.show()
    player.open(media.read(deep))
    qtbot.waitUntil(lambda: player.frame is not None, timeout=20000)
    return player, picture


def test_a_ten_bit_video_shows_its_picture(qtbot, deep):
    player, picture = shown(qtbot, deep)
    seen = picture.shown()
    assert seen is not None and (seen.width(), seen.height()) == (320, 180)
    colour = seen.pixelColor(160, 90)
    assert colour.red() > 150 and colour.green() < 90 and colour.blue() < 90
    player.play()
    qtbot.waitUntil(lambda: player.position > 0.5, timeout=20000)
    assert picture.picture_now() is not None
    player.close()


def test_when_no_way_leads_to_a_picture_it_is_said(qtbot, deep, monkeypatch):
    from core.playback import shrink
    monkeypatch.setattr(shrink, 'anyway', lambda *_: None)
    monkeypatch.setattr(shrink, 'small', lambda *_: None)
    player = Player()
    failed = []
    player.failed.connect(failed.append)
    picture = Picture(player)
    qtbot.addWidget(picture)
    picture.resize(640, 360)

    class Empty:
        def toImage(self):          # noqa: N802
            return QImage()
    player.open(media.read(deep))
    qtbot.waitUntil(lambda: player.frame is not None, timeout=20000)
    assert picture._by_qt(Empty()) is None
    qtbot.waitUntil(lambda: failed != [], timeout=5000)
    player.close()
