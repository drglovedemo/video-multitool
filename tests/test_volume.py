"""The one listening volume of the app (core/volume.py): the same on every page that plays something, kept, and never in a saved file.
No sound device is opened: what would be heard is read from the player, or from a stand-in for the speaker."""
from __future__ import annotations

import json
import math
from array import array
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QEnterEvent, QShortcut
from PySide6.QtWidgets import QApplication, QLineEdit

from conftest import ffmpeg, make_clip
from core import loudness, page_texts as texts, settings, volume
from core.bus import Bus
from core.playback import Player
from tests.pages import each, need, using
from tests.test_playback import RATE, Recorder

pytestmark = pytest.mark.gui
PAGES = ('trim', 'song_video', 'gifs', 'adjust', 'subtitles')
CLASSES = {'trim': 'TrimPage', 'song_video': 'SongVideoPage', 'gifs': 'GifsPage', 'adjust': 'AdjustPage', 'subtitles': 'SubtitlesPage'}


@pytest.fixture
def film(tmp_path):
    return make_clip(tmp_path / 'film.mp4', seconds=3)


@pytest.fixture
def silent(tmp_path):
    return make_clip(tmp_path / 'silent.mp4', seconds=1, sound=False)


@pytest.fixture
def song(tmp_path):
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=64x64:d=1', '-frames:v', 1, tmp_path / 'cover.png')
    ffmpeg('-f', 'lavfi', '-i', 'sine=d=4', '-i', tmp_path / 'cover.png', '-map', 0, '-map', 1, '-c:v', 'copy', '-disposition:v', 'attached_pic',
           tmp_path / 'song.mp3')
    return tmp_path / 'song.mp3'


@pytest.fixture
def build(qtbot, ctx):
    """A page of the app, shown, with a file open."""
    made = []

    def build(name, path=None, size=(1100, 720)):
        page = getattr(need(f'{name}.ui'), CLASSES.get(name, 'PlayerPage'))(ctx)
        qtbot.addWidget(page)
        page.resize(*size)
        page.show()
        made.append(page)
        if path is not None:
            page.accept_files([str(path)])
            qtbot.waitUntil(lambda: opened(page), timeout=30000)
            qtbot.waitUntil(lambda: not ctx.jobs.active(), timeout=30000)
        return page
    yield build
    for page in made:
        page.shutdown()


def opened(page) -> bool:
    row = getattr(page, 'row', None)
    return getattr(page, 'clip', None) is not None or row is not None and row.song.clip is not None


def control(page) -> volume.PageVolume:
    return page.transport.volume if hasattr(page, 'transport') else page.volume


def player(page) -> Player:
    return page.still.player if hasattr(page, 'transport') else page.player


def share(of: Player) -> float:
    """How loud it is heard now, 0 to 1."""
    loud, fade, muted = of.heard
    return 0.0 if muted else loud * fade


# ----- the volume itself -----

def test_all_pages_share_one(ctx):
    assert volume.of(ctx) is volume.of(ctx)
    assert volume.of(SimpleNamespace(bus=Bus(), settings=ctx.settings)) is not volume.of(ctx)       # (another window)


def test_it_is_kept_where_every_version_has_it(ctx, qtbot):
    listening = volume.of(ctx)
    assert (listening.volume, listening.muted) == (100, False)
    for percent in (70, 55, 40):
        listening.set_volume(percent)
    listening.set_muted(True)
    assert 'volume' not in ctx.settings.section('player')                       # a slider that is dragged writes once
    qtbot.waitUntil(lambda: ctx.settings.section('player').get('volume') == 40, timeout=3000)
    assert ctx.settings.flush()
    saved = json.loads(ctx.settings.path.read_text('utf-8'))['player']
    assert saved == {'volume': 40, 'volume_scale': 1, 'muted': True}
    again = volume.Listening(settings.Settings(ctx.settings.path))
    assert (again.volume, again.muted) == (40, True)


@pytest.mark.parametrize('saved, found', [
    ({'volume': 40, 'volume_scale': 1, 'muted': True, 'queue': []}, (40, True)),
    ({'volume': 50}, (loudness.volume_from_before(50), False)),                 # from before the slider followed the ear
    ({}, (100, False)), ('nonsense', (100, False)), ({'volume': 'loud', 'muted': 'yes', 'volume_scale': 1}, (100, False)),
    ({'volume': -3, 'volume_scale': 1}, (100, False)), ({'volume': 900, 'volume_scale': 1}, (100, False)),
    ({'volume': None, 'muted': 1, 'volume_scale': []}, (100, False)), ({'volume': [30], 'volume_scale': 1}, (100, False)),
    ({'volume': True, 'volume_scale': 1}, (100, False))])
def test_old_and_damaged_settings(tmp_path, saved, found):
    path = tmp_path / 'settings.json'
    path.write_text(json.dumps({'player': saved}), 'utf-8')
    listening = volume.Listening(settings.Settings(path))
    assert (listening.volume, listening.muted) == found


def test_what_else_the_player_saved_stays(ctx):
    ctx.settings.update_section('player', gains=[1.0] * 10, speed=1.5)
    volume.of(ctx).set_volume(20)
    volume.of(ctx).keep()
    assert ctx.settings.section('player') == {'gains': [1.0] * 10, 'speed': 1.5, 'volume': 20, 'volume_scale': 1, 'muted': False}


def test_touching_it_ends_the_silence_and_it_stays_in_its_bounds(ctx):
    listening = volume.of(ctx)
    listening.set_muted(True)
    listening.louder(1)
    assert (listening.volume, listening.muted) == (100, False)
    for _ in range(30):
        listening.louder(-1)
    assert (listening.volume, listening.loudness) == (0, 0.0)


# ----- the engine -----

def test_a_player_multiplies_its_own_volume_with_it(qtbot, ctx):
    listening, one = volume.of(ctx), Player()
    one.set_volume(0.5)
    one.follow(listening)
    assert one.heard == (0.5, 1.0, False)
    listening.set_volume(50)
    assert one.heard == (0.5 * loudness.loudness(50), 1.0, False)
    one.set_volume(4.0)                                         # louder than it is: as far as there is room
    assert one.heard[0] == pytest.approx(4 * loudness.loudness(50))
    listening.set_volume(100)
    assert one.heard[0] == 1.0
    listening.set_muted(True)
    assert one.heard[2]
    listening.set_muted(False)
    one.set_muted(True)
    assert one.heard[2]
    one.close()


def rms(samples) -> float:
    left = array('f', samples)[::2]
    return 20 * math.log10(math.sqrt(math.sumprod(left, left) / len(left)) + 1e-9)


# ----- on the pages -----

@pytest.mark.parametrize('name', each(*PAGES))
def test_the_control_changes_what_is_heard_there(build, film, song, qtbot, name):
    page = build(name, song if name == 'song_video' else film)
    here, line = control(page), control(page).slider
    assert here.isVisible() and here.possible and line.accessibleName() == texts.LISTENING_VOLUME and line.accessibleDescription() == texts.ONLY_HEARD
    assert texts.ONLY_HEARD in line.toolTip() and texts.ONLY_HEARD in here.speaker.toolTip() and here.speaker.toolTip().startswith(texts.MUTE)
    full = share(player(page))
    assert full == 1
    qtbot.mouseClick(line, Qt.MouseButton.LeftButton, pos=QPoint(line.width() // 2, 3))
    listening = here.listening
    assert listening.volume == pytest.approx(50, abs=3) and share(player(page)) == pytest.approx(listening.loudness)
    here.speaker.click()
    assert listening.muted and share(player(page)) == 0 and line.value() == 0 and here.speaker.accessibleName() == texts.UNMUTE
    here.speaker.click()
    assert share(player(page)) == pytest.approx(listening.loudness) and line.value() == listening.volume
    line.setFocus()
    before = listening.volume
    qtbot.keyClick(line, Qt.Key.Key_Left)
    assert listening.volume == before - 1


@using('trim', 'adjust', 'player')
def test_what_is_set_on_one_page_is_heard_on_the_next(build, film, qtbot, ctx):
    """With real samples: one page plays, then another. The sound takes the equalizer's way, so that it can be caught."""
    trim, adjust = build('trim', film), build('adjust', film)
    levels, speakers = [], {}
    for page in (trim, adjust):
        player(page).make_speaker = lambda page=page: speakers.setdefault(page, Recorder())
        player(page).set_equalizer([0.0] * 9 + [0.1])

    def play(page):
        if page in speakers:
            speakers[page].pieces.clear()
        player(page).seek(0)
        player(page).play()
        qtbot.waitUntil(lambda: page in speakers and len(speakers[page].heard) > RATE, timeout=15000)
        player(page).pause()
        levels.append(rms(speakers[page].heard[RATE // 2:]) if speakers[page].volume else -180)
    play(trim)
    control(trim).slider.setValue(50)
    play(adjust)
    assert levels[1] - levels[0] == pytest.approx(20 * math.log10(loudness.loudness(50)), abs=1)
    control(adjust).slider.setValue(100)
    play(trim)
    assert levels[2] == pytest.approx(levels[0], abs=1)
    control(trim).speaker.click()
    play(adjust)
    assert levels[3] < -60 and control(adjust).slider.value() == 0
    page = build('player')
    line = page.volume.slider
    assert line.accessibleName() == line.toolTip() == texts.VOLUME and not page.volume.value.isHidden()     # as it was, without the words on files
    assert texts.ONLY_HEARD not in page.volume.speaker.toolTip() and not line.accessibleDescription()
    assert page.session.muted and page.volume.slider.value() == 0
    page.session.set_volume(30)
    assert not control(trim).listening.muted and control(trim).slider.value() == control(adjust).slider.value() == 30


@pytest.mark.parametrize('name', each(*PAGES))
def test_it_is_dimmed_without_sound(build, silent, film, qtbot, name):
    if name == 'song_video':
        page = build(name)                                      # (a song always has sound: until one is open)
    else:
        page = build(name, silent)
    here = control(page)
    assert not here.possible and not here.slider.isEnabled() and not here.speaker.isEnabled()
    assert here.slider.toolTip() == here.speaker.toolTip() == texts.NOTHING_TO_HEAR
    here.listening.set_muted(True)                              # meanwhile, on another page
    page.activateWindow()
    qtbot.keyClick(page, Qt.Key.Key_M)
    assert here.listening.muted                                 # a key for nothing one could hear does nothing
    if name not in ('song_video', 'subtitles'):
        page.accept_files([str(film)])
        qtbot.waitUntil(lambda: page.clip.path.name == 'film.mp4', timeout=20000)
        assert here.possible and here.slider.isEnabled() and here.speaker.toolTip().startswith(texts.UNMUTE + '\n')


def keys_of(page) -> dict:
    return {key.key().toString(): key.whatsThis() for key in page.findChildren(QShortcut)}


@pytest.mark.parametrize('name', each(*PAGES))
def test_the_players_keys_work_where_they_are_free(build, film, song, qtbot, name):
    page = build(name, song if name == 'song_video' else film)
    listening = control(page).listening
    page.activateWindow()
    if QApplication.focusWidget() is not None:
        QApplication.focusWidget().clearFocus()
    assert keys_of(page)['M'] == texts.LISTEN_MUTE
    qtbot.keyClick(page, Qt.Key.Key_M)
    assert listening.muted
    qtbot.keyClick(page, Qt.Key.Key_M)
    assert not listening.muted
    qtbot.keyClick(page, Qt.Key.Key_Down)
    free = name in ('adjust', 'subtitles')
    assert listening.volume == (95 if free else 100) and (keys_of(page)['Up'] == texts.LISTEN_LOUDER) is free
    qtbot.keyClick(page, Qt.Key.Key_Up)
    assert listening.volume == 100


@using('subtitles')
def test_typing_in_a_subtitle_line_does_not_change_it(build, film, qtbot):
    film.with_suffix('.srt').write_text('1\n00:00:00,200 --> 00:00:01,000\nHello\n\n2\n00:00:01,200 --> 00:00:02,000\nThere\n', 'utf-8')
    page = build('subtitles', film)
    qtbot.waitUntil(lambda: len(page.lines.cues) == 2, timeout=20000)
    listening = control(page).listening
    listening.set_volume(50)
    page.activateWindow()
    page.table.setFocus()
    page.table.choose([1])
    qtbot.keyClick(page.table, Qt.Key.Key_Up)
    assert page.chosen() == [0] and listening.volume == 50      # in the list they go through the lines
    page.table.edit(page.lines.index(0, 2))
    box = page.table.findChild(QLineEdit)
    qtbot.waitUntil(lambda: QApplication.focusWidget() is box, timeout=5000)
    for key in (Qt.Key.Key_M, Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_M):
        qtbot.keyClick(box, key)
    assert (listening.volume, listening.muted) == (50, False) and box.text().lower().count('m') == 2
    qtbot.keyClick(box, Qt.Key.Key_Escape)


# ----- Trim in a low window, Song to video beside a long time: the line opens over the speaker -----

@using('trim')
def test_in_a_low_window_the_line_opens_over_the_speaker(build, film, qtbot):
    page = build('trim', film, size=(960, 518))
    here = page.volume
    assert here.small and here.speaker.isVisible() and not here.slider.isVisible()
    assert here.speaker.mapTo(page, QPoint(0, 0)).y() == page.keys['play'].mapTo(page, QPoint(0, 0)).y()
    middle = QPointF(here.speaker.rect().center())
    QApplication.sendEvent(here.speaker, QEnterEvent(middle, middle, middle))
    assert here.slider.isVisible() and page.rect().contains(here.over.geometry())
    assert here.over.geometry().bottom() < here.speaker.mapTo(page, QPoint(0, 0)).y() + 1
    qtbot.mouseClick(here.slider, Qt.MouseButton.LeftButton, pos=QPoint(here.slider.width() // 2, 10))
    assert here.listening.volume == pytest.approx(50, abs=3)
    QApplication.sendEvent(here.speaker, QEvent(QEvent.Type.Leave))
    qtbot.waitUntil(lambda: not here.slider.isVisible(), timeout=3000)
    page.activateWindow()
    here.speaker.setFocus(Qt.FocusReason.TabFocusReason)        # with the keyboard
    assert here.slider.isVisible()
    qtbot.keyClick(here.speaker, Qt.Key.Key_Tab)
    assert here.slider.hasFocus()
    qtbot.keyClick(here.slider, Qt.Key.Key_Right)
    qtbot.wait(600)
    assert here.slider.isVisible()                              # as long as the keyboard is there
    qtbot.keyClick(here.slider, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: not here.slider.isVisible(), timeout=3000)
    page.resize(960, 700)
    assert not here.small and here.slider.isVisible() and here.slider.parentWidget() is here
    qtbot.waitUntil(lambda: here.mapTo(page, QPoint(0, 0)).y() > page.keys['play'].mapTo(page, QPoint(0, 0)).y() + 20, timeout=3000)
    page.resize(960, 518)
    assert here.small and not here.slider.isVisible()


@using('song_video')
@pytest.mark.parametrize('in_language', ['es-MX'], indirect=True)
def test_beside_the_times_of_a_very_long_song_only_the_speaker_stands(in_language, app_look, build, song):
    page = build('song_video', song, size=(960, 520))
    page.setMinimumSize(1, 1)                                   # (in the app the window keeps its size, whatever a page would like)
    assert not page.volume.small
    row, real = page.row.song, page.row.song.clip
    row.clip = SimpleNamespace(seconds=5 * 3600.0, path=row.path, audio=(1,), sound=None)
    row.start, row.end = 3600.0, 4.5 * 3600
    page._show()
    page.clock.setText('4:25:00.0')
    assert page.volume.small and page.playing_line.layout().minimumSize().width() <= 960
    row.clip, row.start, row.end = real, 0.0, real.seconds
    page._show()
    assert not page.volume.small


# ----- the song's fades, and what Adjust does to the sound -----

@using('song_video')
def test_the_fades_of_a_song_are_heard_in_it(build, song):
    page = build('song_video', song)
    one = page.row.song
    one.start, one.end, one.fade_in = 1.0, 3.0, 2
    listening = control(page).listening
    for percent in (100, 60):
        listening.set_volume(percent)
        heard = []
        for at in (1.5, 2.0, 2.99):
            page._player_moved(at)
            heard.append(share(page.player))
        assert heard == [pytest.approx(part * listening.loudness, rel=0.01) for part in (0.25, 0.5, 0.995)]
    listening.set_muted(True)
    page._player_moved(2.0)
    assert share(page.player) == 0


@using('adjust')
def test_adjust_lets_its_changes_be_heard_in_it(build, film, song, qtbot):
    page = build('adjust', film)
    listening, choose = control(page).listening, page.options.changed.emit
    listening.set_volume(50)
    base = listening.loudness
    choose('sound', 'volume')
    choose('volume', 50)
    assert share(page.player) == pytest.approx(0.5 * base)
    choose('volume', 200)
    assert share(page.player) == pytest.approx(2 * base) and page.choices.volume == 200     # the two never change each other
    listening.set_volume(100)
    assert share(page.player) == 1 and page.choices.volume == 200
    choose('sound', 'level')
    assert share(page.player) == 1
    choose('sound', 'mute')
    assert share(page.player) == 0 and not page.volume.possible
    choose('sound', 'music')
    page.use_sound(song)
    qtbot.waitUntil(lambda: page.other.clip is not None and page._own is not None, timeout=30000)
    page._go(0.0)
    page._hear()
    own, music = share(page.player), share(page.other)
    listening.set_volume(40)
    page._hear()
    assert share(page.player) == pytest.approx(own * listening.loudness) and share(page.other) == pytest.approx(music * listening.loudness)
    choose('sound', 'replace')
    qtbot.waitUntil(lambda: page.other.clip is not None and page._own is None, timeout=30000)
    assert share(page.player) == 0 and share(page.other) == pytest.approx(listening.loudness) and page.volume.possible
    listening.set_muted(True)
    assert share(page.other) == 0


# ----- the saved file -----

def content(path) -> str:
    """Every picture and every sample."""
    ffmpeg('-i', path, '-map', 0, '-f', 'streamhash', '-hash', 'md5', path.with_suffix('.md5'))
    return path.with_suffix('.md5').read_text('utf-8')


def save_trim(page):
    page._go(0.5)
    page.start_here()
    page._go(2.0)
    page.end_here()


def save_adjust(page):
    page.options.changed.emit('sound', 'volume')
    page.options.changed.emit('volume', 60)


@pytest.mark.parametrize('name, ready, paths', [
    pytest.param('trim', save_trim, lambda page: [one.path for one in page.outcome.saved], marks=using('trim')),
    pytest.param('gifs', lambda page: None, lambda page: page.outcome.paths, marks=using('gifs')),
    pytest.param('adjust', save_adjust, lambda page: [page.outcome.path], marks=using('adjust')),
    pytest.param('song_video', lambda page: None, lambda page: [row.made.path for row in page.rows.values()], marks=using('song_video'))])
def test_the_saved_file_is_the_same_at_any_volume(build, film, song, qtbot, name, ready, paths):
    page = build(name, song if name == 'song_video' else film)
    ready(page)
    found, listening = set(), control(page).listening
    for percent, muted in ((100, False), (30, False), (0, False), (30, True)):
        listening.set_volume(percent)
        listening.set_muted(muted)
        page.outcome = None
        page.press()
        qtbot.waitUntil(lambda: page.job is not None and not page.job.active, timeout=120000)
        qtbot.waitUntil(lambda: name == 'song_video' and all(row.made for row in page.rows.values()) or page.outcome is not None, timeout=20000)
        made = [content(path) for path in paths(page)]
        assert made
        found.add(tuple(made))
    assert len(found) == 1
