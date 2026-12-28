"""The page: undo and redo, the mirror, the turn without loss, music, and waiting for another video."""
from __future__ import annotations

import time

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from conftest import ffmpeg
from core import media, moves, theme
from core.bus import busy_note
from core.errors import ConversionError, MultitoolError
from core.widgets import shortcut_text
from tools.adjust import logic, preview, save, texts, ui

from . import helpers
from .helpers import corners
from .test_page import clip, made_page, seen, settled  # noqa: F401  (fixtures)

pytestmark = pytest.mark.gui


def choose(page, key, value):
    page.options.changed.emit(key, value)


def song(path, seconds=3.0):
    ffmpeg('-f', 'lavfi', '-i', helpers.tone(seconds, pitch=1000, level=0.8), path)
    return path


# ----- undo and redo -----

def test_every_change_is_one_step_back_and_on_again(qtbot, clip, made_page):
    page = made_page(clip.path)
    assert not page.back.isEnabled() and not page.again.isEnabled()
    states = [(page.choices, page.shape)]
    for key, value in (('turn', 90), ('mirror', True), ('shape', '1:1'), ('size', 0), ('speed', 2.0), ('sound', 'volume'), ('volume', 150)):
        choose(page, key, value)
        if (page.choices, page.shape) != states[-1]:
            states.append((page.choices, page.shape))
    assert len(states) == 7                                     # the size was that already: no step
    for state in reversed(states[:-1]):
        QTest.keyClick(page, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        assert (page.choices, page.shape) == state
    assert not page.back.isEnabled() and page.again.isEnabled() and not page.has_unsaved() and page.player._rate == 1.0
    assert page.options.turn.value() == '0' and not page.options.mirror.isChecked() and page.options.speed.value() == '1'
    for state in states[1:]:
        QTest.keyClick(page, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
        assert (page.choices, page.shape) == state
    assert not page.again.isEnabled() and page.player._rate == 2.0 and page.options.mirror.isChecked()
    page.undo()
    choose(page, 'turn', 180)
    assert not page.again.isEnabled()                           # something new: what was undone is gone


def test_dragging_is_one_step(qtbot, clip, made_page):
    page = made_page(clip.path)
    choose(page, 'shape', 'free')
    start = page.choices.crop
    for x in (10, 20, 30):
        page._cropped(logic.Crop(x, 0, 100, 60))
    page.view._held = ('move',)
    page.view.mouseReleaseEvent(None)
    page._cropped(logic.Crop(50, 0, 100, 60))
    page.undo()
    assert page.choices.crop == logic.Crop(30, 0, 100, 60)
    page.undo()
    assert page.choices.crop == start
    page.view.setFocus()
    for _ in range(2):                                          # each press of a key is one
        QTest.keyClick(page.view, Qt.Key.Key_Right)
    page.undo()
    assert page.choices.crop.x == start.x + 2


def test_moving_the_volume_is_one_step_until_it_rests(qtbot, clip, made_page, monkeypatch):
    page = made_page(clip.path)
    page._settled.setInterval(30)
    choose(page, 'sound', 'volume')
    for value in (110, 120, 130):
        page.options.volume.setValue(value)
    qtbot.waitUntil(lambda: not page._settled.isActive(), timeout=2000)
    page.options.volume.setValue(200)
    page.undo()
    assert page.choices.volume == page.options.volume.value() == 130
    page.undo()
    assert (page.choices.sound, page.choices.volume) == ('volume', 100)


def test_nothing_is_undone_while_saving_or_in_another_video(qtbot, clip, tmp_path, made_page, monkeypatch):
    page = made_page(clip.path)
    choose(page, 'turn', 90)
    page.press()
    page.undo()
    assert page.choices.turn == 90 and not page.back.isEnabled()
    qtbot.waitUntil(lambda: page.outcome is not None, timeout=60000)
    assert page.back.isEnabled() and not page.anew.isVisible()
    page.undo()
    assert page.choices.turn == 0 and page.outcome is None
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: True)
    helpers.numbered(tmp_path / 'other.mp4', seconds=1)
    page.accept_files([tmp_path / 'other.mp4'])
    qtbot.waitUntil(lambda: page.clip.path.name == 'other.mp4', timeout=20000)
    assert not page.back.isEnabled() and not page.again.isEnabled()


def test_undo_brings_the_song_back(qtbot, clip, tmp_path, made_page):
    page = made_page(clip.path)
    choose(page, 'sound', 'replace')
    first, second = song(tmp_path / 'first.wav'), song(tmp_path / 'second.wav')
    for path in (first, second):
        page.use_sound(path)
        qtbot.waitUntil(lambda path=path: page.choices.new_sound == path, timeout=20000)
    page.undo()
    assert page.choices.new_sound == first
    qtbot.waitUntil(lambda: page.other.clip is not None and page.other.clip.path.name == 'first.wav', timeout=20000)
    page.undo()
    assert page.choices.new_sound is None and page.other.clip is None and page.result.text() == texts.CHOOSE_SOUND_FIRST


# ----- the mirror and the turn -----

def test_the_mirror_is_seen_at_once_and_exactly(qtbot, clip, made_page):
    page = made_page(clip.path)
    settled(qtbot, page)
    page.options.mirror.click()
    assert page.choices.mirror and corners(*seen(page)) == ('lime', 'red', 'yellow', 'blue')
    settled(qtbot, page)
    assert corners(*seen(page)) == ('lime', 'red', 'yellow', 'blue')
    choose(page, 'turn', 90)
    moves.finish(page.view)
    wanted = ('red', 'blue', 'lime', 'yellow')                  # turned, and then mirrored
    assert corners(*seen(page)) == wanted
    settled(qtbot, page)
    assert corners(*seen(page)) == wanted


def test_mirror_and_turn_keep_the_crop_on_the_same_things(qtbot, clip, made_page):
    page = made_page(clip.path)
    choose(page, 'shape', '16:9')
    page._cropped(logic.Crop(0, 0, 160, 90))                    # the red quarter
    for key, value in (('mirror', True), ('turn', 90), ('turn', 270), ('mirror', False), ('turn', 180), ('mirror', True)):
        choose(page, key, value)
        width, height = logic.result_size(page.clip, page.choices)
        drawn = preview.frame(page.clip, page.choices, 0.0, max_width=width, max_height=height)
        assert set(corners(drawn.rgb, (width, height))) == {'red'}, (key, value)


def test_the_picture_can_be_made_anew_instead(qtbot, clip, made_page):
    page = made_page(clip.path)
    assert not page.anew.isVisible()
    choose(page, 'turn', 90)
    assert page.anew.isVisible() and page.anew.text() == texts.MAKE_ANEW
    page.anew.click()
    assert page.choices.anew and texts.COPIED_TURNED not in page.result.text() and page.anew.text() == texts.COPY_INSTEAD
    page.press()
    qtbot.waitUntil(lambda: page.outcome is not None, timeout=60000)
    assert media.read(page.outcome.path).video.rotation == 0
    choose(page, 'speed', 2.0)
    assert not page.anew.isVisible()


@pytest.mark.parametrize('codec, says', [('libx265', texts.HDR_STAYS), ('libx264', texts.HDR_LOST)])
def test_what_becomes_of_hdr_is_said_before_saving(qtbot, tmp_path, made_page, codec, says):
    ffmpeg('-f', 'lavfi', '-i', 'color=gray:s=320x180:r=10:d=1,format=yuv420p10le', '-vf', 'setparams=color_primaries=bt2020:'
           'color_trc=arib-std-b67:colorspace=bt2020nc:range=tv', '-c:v', codec, '-preset', 'ultrafast', tmp_path / 'phone.mov')
    page = made_page(tmp_path / 'phone.mov')
    choose(page, 'mirror', True)
    assert says in page.result.text()


# ----- music -----

def test_music_is_chosen_heard_and_saved(qtbot, clip, tmp_path, made_page):
    page = made_page(clip.path)
    choose(page, 'sound', 'music')
    assert page.result.text() == texts.CHOOSE_SONG_FIRST and not page.save.isEnabled()
    assert page.options.choose_sound.text() == texts.CHOOSE_SONG and not page.options.music_row.isVisible()
    page.use_sound(song(tmp_path / 'song.wav'))
    assert page.result.text() == texts.LISTENING
    qtbot.waitUntil(lambda: page.choices.new_sound is not None and page.other.clip is not None, timeout=20000)
    assert page.options.music_row.isVisible() and page.options.music.value() == logic.MUSIC_START and page.save.isEnabled()
    page._go(0.0)
    qtbot.waitUntil(lambda: not page.player.busy, timeout=20000)
    page._hear()
    middle = page.other._volume / page.player._volume           # (the video's one channel is played 3 dB too quietly)
    copied = 10 ** ((page._own.music - page._played) / 20)
    assert middle == pytest.approx(logic.music_gain(page._own, logic.MUSIC_START) * copied / 2 ** 0.5, rel=0.01) and not page.player._muted
    page.options.music.setValue(100)
    assert page.other._volume / page.player._volume == pytest.approx(middle * 10 ** (18 / 20), rel=0.01)       # 18 dB more, also where
    assert max(page.other._volume, page.player._volume) <= 1                                                  # it is louder than it was made
    page.press()
    qtbot.waitUntil(lambda: page.outcome is not None, timeout=60000)
    own, music = (helpers.tone_level(page.outcome.path, pitch, 0.1, 1.2) for pitch in (440, 1000))
    assert music > own > 0.1


def test_a_replacing_sound_becomes_music(qtbot, clip, tmp_path, made_page):
    page = made_page(clip.path)
    choose(page, 'sound', 'replace')
    page.use_sound(song(tmp_path / 'song.wav'))
    qtbot.waitUntil(lambda: page.choices.new_sound is not None, timeout=20000)
    assert page._own is None and page.player._muted
    choose(page, 'sound', 'music')
    qtbot.waitUntil(lambda: page._own is not None, timeout=20000)
    assert not page.player._muted and page.save.isEnabled()


# ----- waiting -----

def test_a_second_video_waits_and_says_for_what(qtbot, clip, ctx, made_page):
    page = made_page(clip.path)
    said, busy = [], [True]
    ctx.bus.status.connect(lambda _tool, text: said.append(text))

    def other(job):
        while busy[0]:
            job.token.check()
            time.sleep(0.01)
    ctx.jobs.submit('Another film', 'Test', other, heavy=True)
    choose(page, 'mirror', True)
    page.press()
    qtbot.waitUntil(lambda: 'Another film' in page.result.text(), timeout=10000)
    assert page.save.text() == texts.STOP and 'Another film' in said[-1]
    busy[0] = False
    qtbot.waitUntil(lambda: page.outcome is not None, timeout=60000)
    assert said[-1] == '' and 'Another film' not in page.result.text()


def test_a_copy_does_not_wait_and_one_that_fails_does(qtbot, clip, ctx, made_page, monkeypatch):
    page = made_page(clip.path)
    busy = [True]

    def other(job):
        while busy[0]:
            job.token.check()
            time.sleep(0.01)
    ctx.jobs.submit('Another film', 'Test', other, heavy=True)
    choose(page, 'turn', 90)
    page.press()
    qtbot.waitUntil(lambda: page.outcome is not None, timeout=60000)            # while the other one is at work
    assert busy[0] and media.read(page.outcome.path).video.rotation != 0

    build = save._Job.build

    def fails(self, *, copy):
        if copy:
            raise ConversionError('no')
        assert not busy[0], 'made anew beside the other video'
        return build(self, copy=copy)
    monkeypatch.setattr(save._Job, 'build', fails)
    choose(page, 'turn', 180)
    page.press()
    qtbot.waitUntil(lambda: 'Another film' in page.result.text(), timeout=20000)
    busy[0] = False
    qtbot.waitUntil(lambda: page.outcome is not None, timeout=60000)
    assert media.read(page.outcome.path).video.rotation == 0


def test_a_failed_copy_that_waits_can_be_stopped(qtbot, clip, ctx, made_page, monkeypatch):
    page = made_page(clip.path)

    def other(job):
        while True:
            job.token.check()
            time.sleep(0.01)
    first = ctx.jobs.submit('Another film', 'Test', other, heavy=True)
    monkeypatch.setattr(save._Job, 'build', lambda self, *, copy: (_ for _ in ()).throw(ConversionError('no')))
    choose(page, 'turn', 90)
    page.press()
    qtbot.waitUntil(lambda: 'Another film' in page.result.text(), timeout=20000)
    page.press()
    qtbot.waitUntil(lambda: page.save.text() == texts.SAVE, timeout=10000)       # the page was told
    assert first.active and page.outcome is None and not page.saving()


# ----- the usual keys, and files it cannot use -----

def test_ctrl_o_opens_and_ctrl_s_saves_but_never_stops(qtbot, clip, made_page, monkeypatch):
    page = made_page()
    qtbot.waitUntil(page.isActiveWindow, timeout=5000)
    asked = []
    monkeypatch.setattr(ui.AdjustPage, 'choose_file', lambda self: asked.append(True))
    press = lambda key: QTest.keyClick(page, key, Qt.KeyboardModifier.ControlModifier)
    press(Qt.Key.Key_O)
    press(Qt.Key.Key_S)                                         # nothing is open: nothing happens
    assert asked == [True] and page.job is None
    page.accept_files([clip.path])
    qtbot.waitUntil(lambda: page.clip is not None, timeout=20000)
    press(Qt.Key.Key_S)
    assert page.job is None                                     # and nothing is changed
    choose(page, 'mirror', True)
    assert shortcut_text('Ctrl+S') in page.save.toolTip() and shortcut_text('Ctrl+O') in page.another.toolTip()
    press(Qt.Key.Key_S)
    assert page.saving()
    press(Qt.Key.Key_S)
    press(Qt.Key.Key_O)
    assert not page.job.token.cancelled and asked == [True]
    qtbot.waitUntil(lambda: page.outcome is not None, timeout=60000)


@pytest.mark.parametrize('name', ['notes.txt', 'broken.mp4', 'song.wav'])
def test_a_file_it_cannot_use_is_said_and_nothing_is_asked(qtbot, clip, tmp_path, made_page, monkeypatch, name):
    page = made_page(clip.path)
    choose(page, 'turn', 90)
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: pytest.fail('asked'))
    song(tmp_path / name) if name == 'song.wav' else (tmp_path / name).write_text('words')
    said = []
    page.ctx.bus.message.connect(said.append)
    page.accept_files([tmp_path / name])
    qtbot.waitUntil(lambda: bool(said), timeout=20000)
    QTest.qWait(50)
    assert len(said) == 1 and page.clip.path == clip.path and page.choices.turn == 90 and page.has_unsaved()


def test_a_video_read_while_saving_began_is_not_opened(qtbot, clip, made_page):
    page = made_page(clip.path)
    choose(page, 'mirror', True)
    said = []
    page.ctx.bus.message.connect(said.append)
    page.press()
    page.show_clip(clip)
    qtbot.waitUntil(lambda: said == [busy_note(texts.TITLE)], timeout=5000)
    assert page.choices.mirror
    qtbot.waitUntil(lambda: page.outcome is not None, timeout=60000)


# ----- for somebody who sees the page for the first time -----

def test_a_new_crop_frame_says_what_to_do_until_it_was_moved(qtbot, clip, made_page):
    page = made_page(clip.path)
    choose(page, 'shape', '1:1')
    assert page.place.text().startswith(texts.CROP_DRAG + '\n180×180')
    page._cropped(logic.Crop(0, 0, 180, 180))
    assert page.place.text().startswith('180×180')
    choose(page, 'shape', '16:9')                               # as large as the picture: nothing is cut off yet
    assert page.place.text() == texts.CROP_DRAG and page.place.isVisible()
    choose(page, 'shape', 'off')
    assert not page.place.isVisible()


def test_the_switch_begins_and_every_box_ends_where_the_others_do(qtbot, app_look, clip, made_page):
    page = made_page(clip.path)
    choose(page, 'sound', 'music')
    options = page.options

    def left(item):
        return item.mapTo(options, QPoint(0, 0)).x()
    boxes = [options.turn, options.shape, options.size, options.speed, options.sound, options.choose_sound]
    assert {left(box) for box in boxes} == {left(options.mirror) + options.mirror.MARGIN}
    assert {left(box) + box.width() for box in boxes} == {options.width()} and {box.height() for box in boxes[:-1]} == {theme.KEY}


# ----- the louder copy of a quiet song -----

def test_a_quiet_song_is_played_from_a_louder_copy_that_goes_away(qtbot, clip, tmp_path, made_page):
    page = made_page(clip.path)
    quiet = tmp_path / 'quiet.wav'
    ffmpeg('-f', 'lavfi', '-i', helpers.tone(3, pitch=1000, level=0.02), quiet)
    choose(page, 'sound', 'music')
    page.use_sound(quiet)
    qtbot.waitUntil(lambda: page.other.clip is not None, timeout=20000)
    copy = page.other.clip.path
    assert copy != quiet and copy.exists() and page.options.choose_sound.full == 'quiet.wav' and page.choices.new_sound == quiet
    page.options.music.setValue(100)
    assert page.player._volume > 0.6                            # the video's own sound need not be turned down for it
    with copy.open('rb'):                                       # as when the player has not let go of it yet: Windows keeps it then
        choose(page, 'sound', 'replace')                        # here the song is heard as it is
        qtbot.waitUntil(lambda: page.other.clip is not None and page.other.clip.path == quiet, timeout=20000)
        assert page.other._volume == 1.0
    qtbot.waitUntil(lambda: not copy.parent.exists(), timeout=5000)
    choose(page, 'sound', 'music')
    qtbot.waitUntil(lambda: page._own is not None, timeout=20000)
    copy = page.other.clip.path
    assert copy.exists()
    page.shutdown()
    qtbot.waitUntil(lambda: not copy.parent.exists(), timeout=5000)


def test_a_file_that_was_cut_off_is_refused_before_the_work(tmp_path, guard, monkeypatch):
    helpers.numbered(tmp_path / 'clip.mkv', seconds=30, sound=helpers.tone(30), extra=('-crf', '10'))
    whole = (tmp_path / 'clip.mkv').read_bytes()
    (tmp_path / 'short.mkv').write_bytes(whole[:len(whole) // 2])
    monkeypatch.setattr(save, 'run', lambda *_a, **_k: pytest.fail('the work began'))
    with pytest.raises(MultitoolError, match='Damaged at'):
        save.save(media.read(tmp_path / 'short.mkv'), logic.Choices(speed=2.0), guard, 'result')
