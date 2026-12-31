"""Small films and helpers the Player's tests share."""
import json
import math
import time
from array import array

import pytest

from conftest import ffmpeg, make_clip
from core import media
from core.toolkit import ToolSpec
from tools.player import ui as page_module

RATE = 48000


@pytest.fixture
def new_page(qtbot, ctx):
    """Builds pages, each like after a new start of the app."""
    made = []

    def build(show=True):
        page = page_module.PlayerPage(ctx)
        page.resize(1000, 640)
        qtbot.addWidget(page)
        made.append(page)
        if show:
            page.show()
        return page
    yield build
    for page in made:
        page.shutdown()


@pytest.fixture
def page(new_page):
    return new_page()


@pytest.fixture
def videos(tmp_path):
    """Three short ones; the first second of each is red."""
    folder = tmp_path / 'videos'
    folder.mkdir()
    return [make_clip(folder / f'{name}.mp4', seconds=seconds) for name, seconds in (('a', 2), ('b', 2), ('c', 6))]


@pytest.fixture(scope='session')
def film(tmp_path_factory):
    """Two sound tracks (English 440 Hz, Spanish 2000 Hz) and two subtitles."""
    folder = tmp_path_factory.mktemp('film')
    for name, words in (('en', 'Hello there'), ('es', 'Hola señor')):
        (folder / f'{name}.srt').write_text(f'1\n00:00:00,100 --> 00:00:05,500\n{words}\n', 'utf-8')
    ffmpeg('-f', 'lavfi', '-i', 'color=gray:s=160x90:r=30:d=6', '-f', 'lavfi', '-i', 'sine=440:d=6', '-f', 'lavfi', '-i', 'sine=2000:d=6',
           '-i', folder / 'en.srt', '-i', folder / 'es.srt', *(part for n in range(5) for part in ('-map', n)), '-c:v', 'libx264',
           '-preset', 'ultrafast', '-c:a', 'flac', '-c:s', 'srt', *(part for kind in 'as' for n, language in enumerate(('eng', 'spa'))
                                                                 for part in (f'-metadata:s:{kind}:{n}', f'language={language}')),
           folder / 'film.mkv')
    return folder / 'film.mkv'


def add(page, qtbot, paths):
    """Hand files to the page and wait until the open one stands ready."""
    count = len(page.session.queue)
    page.accept_files(paths)
    qtbot.waitUntil(lambda: len(page.session.queue) > count, timeout=20000)
    ready(page, qtbot)


def ready(page, qtbot):
    player = page.player
    qtbot.waitUntil(lambda: not page.session.opening and page.session.clip is not None and (player._loaded or player._broken)
                    and not player.busy, timeout=20000)


def playing(page, qtbot, name: str | None = None, beyond: float = 0.0):
    qtbot.waitUntil(lambda: page.player.playing and page.player.position > beyond
                    and name in (None, page.session.current.name), timeout=20000)


def stay(qtbot, ms=400):
    qtbot.wait(ms)


def kept_list(page) -> dict:
    """The queue as it is on the disk."""
    return json.loads(page.ctx.settings.path.with_name('player-list.json').read_text('utf-8'))


def let_go(qtbot, action):
    """Windows keeps a file while a program that was just ended still holds it: try until it works."""
    def tried():
        try:
            action()
        except PermissionError:
            return False
        return True
    qtbot.waitUntil(tried, timeout=10000)


def offer_convert(page):
    page.ctx.bus.tools = [ToolSpec(id='convert', title='Convert', order=10, widget='', accepts=('video',))]


class Speaker:
    """Takes the place of the loudspeaker: keeps the samples, and "plays" them by the clock."""

    def __init__(self):
        self.heard, self.ends, self.volume = array('f'), 0.0, None

    @property
    def queued(self):
        return max(0, round((self.ends - time.perf_counter()) * RATE))

    def write(self, samples):
        self.heard.extend(samples)
        self.ends = max(self.ends, time.perf_counter()) + len(samples) / 2 / RATE

    def silence(self):
        self.ends = 0.0

    def set_volume(self, volume):
        self.volume = volume

    def close(self):
        pass


def loudness(samples) -> float:
    """Of the last second, on the left, in dB."""
    left = samples[-2 * RATE::2]
    return 10 * math.log10(math.sumprod(left, left) / len(left) + 1e-12)


def read(path):
    return media.read(path)
