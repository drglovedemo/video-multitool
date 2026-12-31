"""The page with real small files. Nothing is played aloud: hidden runs open no sound device."""
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt

from conftest import make_clip, snapshot
from core import page_texts, theme
from core.playback import equalizer
from tools.player import logic, texts
from tools.player.rows import state_of
from tools.player.names import track_names
from tools.player.tests.helpers import (Speaker, add, film, kept_list, let_go, loudness, new_page, offer_convert, page, playing, read, ready,  # noqa: F401
                                        stay, videos)

pytestmark = pytest.mark.gui


# ----- nothing plays by itself -----

def test_files_that_arrive_stand_ready_and_do_not_play(page, qtbot, videos):
    said = []
    page.ctx.bus.message.connect(said.append)
    assert page.stack.currentIndex() == 0
    add(page, qtbot, [videos[0].parent])                # a folder
    stay(qtbot)
    assert [entry.path for entry in page.session.queue.entries] == [path.resolve() for path in videos]
    assert not page.player.playing and page.player.position == 0 and page.stack.currentIndex() == 1
    assert page.name.text() == 'a.mp4' and page.picture.shown() is not None
    assert said == ['Added 3 files.']


def test_files_that_arrive_while_it_plays_only_join_the_queue(page, qtbot, videos):
    add(page, qtbot, [videos[2]])
    page.session.toggle()
    playing(page, qtbot)
    page.accept_files([videos[0]])
    qtbot.waitUntil(lambda: len(page.session.queue) == 2, timeout=10000)
    assert page.session.current.name == 'c.mp4' and page.player.playing


def test_a_file_that_is_there_already_is_only_chosen(page, qtbot, videos):
    add(page, qtbot, videos)
    page.accept_files([videos[1]])
    qtbot.waitUntil(lambda: page.session.current.name == 'b.mp4', timeout=10000)
    ready(page, qtbot)
    assert len(page.session.queue) == 3 and not page.player.playing


def test_what_is_no_video_and_no_sound_is_said(page, qtbot, tmp_path):
    (tmp_path / 'notes.txt').write_text('x')
    page.accept_files([tmp_path / 'notes.txt', tmp_path / 'lost.mp4'])
    qtbot.waitUntil(lambda: page.session.notice != '' or len(page.session.queue) == 0 and not page.ctx.jobs.active(), timeout=10000)
    assert not page.player.playing


# ----- playing -----

def test_it_goes_on_with_the_next_file_and_stops_after_the_last(page, qtbot, videos):
    add(page, qtbot, videos[:2])
    page.session.toggle()
    playing(page, qtbot, 'b.mp4')
    qtbot.waitUntil(lambda: not page.player.playing, timeout=20000)
    stay(qtbot)
    assert page.session.current.name == 'b.mp4' and not page.session.playing
    page.session.toggle()                               # from its start again
    playing(page, qtbot, 'b.mp4')
    assert page.player.position < 1.5


def test_repeating_one_file(page, qtbot, videos):
    add(page, qtbot, videos[:2])
    page.session.set_repeat(logic.ONE)
    page.session.seek(1.7)
    page.session.toggle()
    playing(page, qtbot, 'a.mp4', 1.6)
    qtbot.waitUntil(lambda: page.player.playing and page.player.position < 1, timeout=20000)
    assert page.session.current.name == 'a.mp4'


def test_next_and_previous_keep_playing_or_paused(page, qtbot, videos):
    add(page, qtbot, videos)
    page.session.go(1)
    ready(page, qtbot)
    assert page.session.current.name == 'b.mp4' and not page.player.playing
    page.session.toggle()
    playing(page, qtbot)
    page.session.go(1)
    playing(page, qtbot, 'c.mp4')
    assert not page.keys.next.isEnabled()
    page.session.seek(4)
    page.session.go(-1)                                 # far inside: first to its own start
    assert page.session.current.name == 'c.mp4'
    qtbot.waitUntil(lambda: page.player.position < 2, timeout=10000)
    page.session.go(-1)
    playing(page, qtbot, 'b.mp4')


def test_a_broken_file_is_skipped_while_playing_and_explained_when_chosen(page, qtbot, videos, tmp_path):
    broken = videos[0].parent / 'b1.mp4'
    broken.write_bytes(b'this is no video at all')
    add(page, qtbot, [videos[0], broken, videos[2]])
    page.session.toggle()
    playing(page, qtbot, 'c.mp4')
    entry = page.session.queue.entries[1]
    assert entry.problem and state_of(page.session, entry) == texts.ROW_PROBLEM
    page.session.play_entry(entry)
    qtbot.waitUntil(lambda: bool(page.session.notice), timeout=10000)
    assert page.problem.isVisibleTo(page) and page.reason.text() == entry.problem and not page.player.playing
    assert not page.convert.isVisibleTo(page)           # nothing Convert could do with it


def test_of_several_opened_files_the_first_that_can_be_read_plays(page, qtbot, videos):
    broken = videos[0].parent / 'a0.mp4'
    broken.write_bytes(b'this is no video at all')
    page.play_files([broken, *videos[1:]])
    playing(page, qtbot, 'b.mp4')
    assert page.session.queue.entries[0].problem and not page.session.notice


def test_a_single_opened_file_that_cannot_be_read_is_explained(page, qtbot, videos):
    add(page, qtbot, videos[:2])
    broken = videos[0].parent / 'a0.mp4'
    broken.write_bytes(b'this is no video at all')
    page.play_files([broken])
    qtbot.waitUntil(lambda: bool(page.session.notice), timeout=10000)
    assert page.session.current.name == 'a0.mp4' and page.problem.isVisibleTo(page)


def test_a_format_qt_cannot_play_offers_convert(page, qtbot, videos):
    offer_convert(page)
    add(page, qtbot, videos[:1])
    sent = []
    page.ctx.bus.files.connect(lambda target, paths: sent.append((target, paths)))
    page.player._media.errorOccurred.emit(type(page.player._media).Error.FormatError, 'unsupported')
    qtbot.waitUntil(lambda: page.problem.isVisibleTo(page), timeout=10000)
    assert page.reason.text() == texts.CANNOT_PLAY.format(name='a.mp4') and page.convert.isVisibleTo(page)
    page.session.seek(1.5, exact=True)                  # its pictures can still be looked at
    qtbot.waitUntil(lambda: page.player.still is not None and not page.player.busy, timeout=20000)
    page.convert.click()
    assert sent == [('convert', [str(videos[0].resolve())])]


def test_a_missing_file_is_said_and_plays_when_it_is_back(page, qtbot, videos):
    away = videos[1].with_name('away.mp4')
    add(page, qtbot, videos[:2])
    let_go(qtbot, lambda: videos[1].rename(away))
    entry = page.session.queue.entries[1]
    page.session.play_entry(entry)
    qtbot.waitUntil(lambda: bool(page.session.notice), timeout=10000)
    assert page.reason.text() == texts.GONE.format(name='b.mp4') and entry.gone and state_of(page.session, entry) == texts.ROW_GONE
    away.rename(videos[1])
    page.session.toggle()
    playing(page, qtbot, 'b.mp4')
    assert not entry.gone and not page.problem.isVisibleTo(page)


def test_sound_alone_plays_and_says_so(page, qtbot, tmp_path):
    from conftest import ffmpeg
    ffmpeg('-f', 'lavfi', '-i', 'sine=440:d=3', '-c:a', 'flac', tmp_path / 'song.flac')
    add(page, qtbot, [tmp_path / 'song.flac'])
    assert page.picture.hint.text() == texts.ONLY_SOUND and page.strip.frames is None
    page.session.toggle()
    playing(page, qtbot, beyond=0.3)
    assert not page.session._awake.on                   # music does not keep the screen on


# ----- hidden, closed, remembered -----

def test_it_stops_when_the_page_is_hidden(page, qtbot, videos):
    add(page, qtbot, videos[2:])
    page.session.toggle()
    playing(page, qtbot)
    assert page.session._awake.on
    page.hide()
    assert not page.player.playing and not page.session._awake.on
    page.show()
    stay(qtbot)
    assert not page.player.playing


def test_hiding_it_while_a_file_is_still_being_opened_stops_that_too(page, qtbot, videos):
    add(page, qtbot, videos)
    page.session.play_entry(page.session.queue.entries[2])
    page.hide()
    ready(page, qtbot)
    stay(qtbot)
    assert not page.player.playing


def test_after_a_new_start_everything_is_there_and_paused(new_page, qtbot, videos, ctx):
    first = new_page()
    add(first, qtbot, videos)
    first.session.play_entry(first.session.queue.entries[2])
    playing(first, qtbot, 'c.mp4', 2.0)
    first.session.set_volume(40)
    first.session.set_muted(True)
    first.session.set_equalizer(True, logic.PRESETS['bass'])
    first.session.set_repeat(logic.ALL)
    first.shutdown()
    where = first.ctx.settings.section('player')['position']
    assert where >= 2.0 and first.player.clip is None and not first.player.playing
    first.hide()
    again = new_page()
    ready(again, qtbot)
    qtbot.waitUntil(lambda: abs(again.player.position - where) < 0.2, timeout=10000)
    stay(qtbot)
    session = again.session
    assert [entry.name for entry in session.queue.entries] == ['a.mp4', 'b.mp4', 'c.mp4'] and session.current.name == 'c.mp4'
    assert (session.volume, session.muted, session.queue.repeat) == (40, True, logic.ALL)
    assert session.equalizing and logic.preset_of(session.gains) == 'bass' and not again.player.playing


def test_the_queue_is_kept_when_a_drive_is_away_at_the_start(new_page, qtbot, videos):
    first = new_page()
    add(first, qtbot, videos)
    first.session.go(1)
    ready(first, qtbot)
    first.session.seek(1.0)
    first.shutdown()
    first.hide()
    let_go(qtbot, videos[1].unlink)
    again = new_page()
    qtbot.waitUntil(lambda: bool(again.session.notice), timeout=10000)
    again.shutdown()
    kept = {**again.ctx.settings.section('player'), **kept_list(again)}
    assert len(kept['files']) == 3 and kept['current'] == 1 and kept['position'] == pytest.approx(1.0, abs=0.1)


def test_the_files_stay_as_they_were_and_nothing_is_written_beside_them(page, qtbot, videos):
    before = snapshot(videos[0].parent)
    add(page, qtbot, videos)
    page.session.set_equalizer(True, logic.PRESETS['voices'])
    page.session.toggle()
    playing(page, qtbot, 'b.mp4')
    page.session.remove(page.session.queue.entries[:1])
    page.session.clear()
    page.shutdown()
    assert snapshot(videos[0].parent) == before


# ----- keys -----

def test_the_keys(page, qtbot, videos):
    add(page, qtbot, videos)
    page.session.open(page.session.queue.entries[2])
    ready(page, qtbot)

    def press(key, modifier=Qt.KeyboardModifier.NoModifier):
        qtbot.keyClick(page, key, modifier)

    def at(seconds):
        qtbot.waitUntil(lambda: abs(page.player.position - seconds) < 0.15 and not page.player.busy, timeout=10000)
    page.activateWindow()
    session, shift, ctrl = page.session, Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.ControlModifier
    press(Qt.Key.Key_Right)
    at(5)
    press(Qt.Key.Key_Left)
    at(0)
    press(Qt.Key.Key_Right, shift)
    at(6)
    press(Qt.Key.Key_Left, shift)
    at(0)
    press(Qt.Key.Key_Period)
    at(0.1)                                             # one frame of ten a second
    press(Qt.Key.Key_Comma)
    at(0)
    press(Qt.Key.Key_Down)
    assert session.volume == 95
    press(Qt.Key.Key_Up)
    assert session.volume == 100
    press(Qt.Key.Key_M)
    assert session.muted
    press(Qt.Key.Key_M)
    assert not session.muted
    press(Qt.Key.Key_BracketRight)
    assert session.speed == 1.25 and page.speed.text() == '1.25×'
    press(Qt.Key.Key_BracketLeft)
    assert session.speed == 1
    press(Qt.Key.Key_E)
    assert page.side.currentWidget() is page.equalizer and page.equalizer_key.isChecked()
    press(Qt.Key.Key_E)
    assert page.side.currentWidget() is page.queue
    press(Qt.Key.Key_Space)
    playing(page, qtbot)
    press(Qt.Key.Key_Space)
    assert not page.player.playing
    press(Qt.Key.Key_Left, ctrl)
    ready(page, qtbot)
    assert session.current.name == 'b.mp4'
    press(Qt.Key.Key_Right, ctrl)
    ready(page, qtbot)
    assert session.current.name == 'c.mp4'
    page.queue.list.choose(session.queue.entries[:2])
    press(Qt.Key.Key_Delete)
    assert [entry.name for entry in session.queue.entries] == ['c.mp4'] and session.clip is not None


@pytest.mark.alone
def test_speed(page, qtbot, videos):
    add(page, qtbot, videos[2:])
    page.session.set_speed(2.0)
    page.session.toggle()
    playing(page, qtbot, beyond=0.5)
    import time
    begun, where = time.monotonic(), page.player.position
    stay(qtbot, 1500)
    assert (page.player.position - where) / (time.monotonic() - begun) == pytest.approx(2, abs=0.35)


# ----- tracks -----

def test_sound_tracks_and_subtitles_are_offered_by_name_and_chosen(page, qtbot, film, videos, tmp_path):
    add(page, qtbot, [film])
    assert [action.text() for action in page.sound.menu.actions()] == ['English', 'Español']
    assert [action.text() for action in page.subtitles.menu.actions()] == [texts.SUBTITLES_OFF, 'English', 'Español', '', texts.CHOOSE_WORDS]
    page.sound.menu.actions()[1].trigger()
    page.subtitles.menu.actions()[2].trigger()
    assert (page.player.sound_track, page.player.subtitle_track) == (1, 1)
    page.session.toggle()
    qtbot.waitUntil(lambda: page.player.subtitle == 'Hola señor', timeout=20000)
    page.session.pause()
    import shutil
    second = tmp_path / 'part two.mkv'
    shutil.copy(film, second)
    page.accept_files([second])                         # the next part starts in the language chosen last
    qtbot.waitUntil(lambda: page.session.current.name == second.name, timeout=10000)
    ready(page, qtbot)
    assert (page.player.sound_track, page.player.subtitle_track) == (1, 1)
    page.session.next_track('subtitles')
    assert page.player.subtitle_track is None
    page.session.next_track('audio')
    assert page.player.sound_track == 0
    page.accept_files([videos[0]])
    qtbot.waitUntil(lambda: page.session.current.name == 'a.mp4', timeout=10000)
    ready(page, qtbot)
    assert not page.sound.isEnabled() and page.sound.toolTip() == texts.ONE_SOUND
    assert page.subtitles.isEnabled() and page.subtitles.toolTip() == texts.NO_SUBTITLES     # a file can be chosen


def test_names_of_tracks(film):
    from core.media import AudioTrack
    made = [AudioTrack(1, 'aac', 2, 48000, language='eng'), AudioTrack(2, 'aac', 2, 48000, language='eng', title='Commentary'),
            AudioTrack(3, 'aac', 2, 48000), AudioTrack(4, 'aac', 2, 48000, language='eng'), AudioTrack(5, 'aac', 2, 48000, language='und')]
    assert track_names(made) == ['English (1)', 'English · Commentary', 'Track 3', 'English (4)', 'Track 5']


# ----- the equalizer -----

def test_moving_a_band_changes_the_sound(page, qtbot, film):
    speakers = []
    page.player.make_speaker = lambda: speakers.append(Speaker()) or speakers[-1]
    add(page, qtbot, [film])
    heard = {}
    for number, gain in ((4, 6), (4, -12)):             # the band at 500 Hz, for the tone of 440 Hz
        page.equalizer.bands[number].setValue(gain)
        assert page.session.equalizing and page.equalizer.switch.isChecked()
        assert page.equalizer.preset.text() == texts.PRESETS[logic.OWN]
        qtbot.waitUntil(lambda gain=gain: page.player._gains is not None and page.player._gains[4] == gain, timeout=5000)
        page.session.seek(0)
        page.session.toggle()
        playing(page, qtbot, beyond=1.6)
        page.session.pause()
        heard[gain] = loudness(speakers[0].heard)
    assert heard[6] - heard[-12] == pytest.approx(15.6 - equalizer.lowered(6, 1), abs=1)       # not 18: at full volume a raised band lowers the whole
    page.equalizer.switch.click()
    qtbot.waitUntil(lambda: page.player._gains is None, timeout=5000)


def test_presets_and_the_double_click(page, qtbot):
    page.equalizer.preset.menu.actions()[2].trigger()
    assert page.session.gains == [float(gain) for gain in logic.PRESETS['bass']] and page.session.equalizing
    assert page.equalizer.bands[0].value() == 6 and page.equalizer.values[0].text() == '+6'
    page.show_equalizer(True)
    qtbot.mouseDClick(page.equalizer.bands[0], Qt.MouseButton.LeftButton)
    assert page.session.gains[0] == 0 and page.equalizer.preset.text() == texts.PRESETS[logic.OWN]


# ----- the queue on the page -----

def test_the_right_click_menu(page, qtbot, videos):
    add(page, qtbot, videos)
    offer_convert(page)
    page.queue.list.choose(page.session.queue.entries[1:2])
    menu = page.queue.list.open_menu(page.queue.list.rect().center())
    actions = {action.text(): action for action in menu.actions() if action.text()}
    assert list(actions) == [texts.PLAY_NOW, texts.PLAY_NEXT, texts.MOVE_UP, texts.MOVE_DOWN, texts.SHOW_FILE, texts.FILE_INFO, 'Send to', texts.REMOVE]
    actions[texts.MOVE_UP].trigger()
    assert [entry.name for entry in page.session.queue.entries] == ['b.mp4', 'a.mp4', 'c.mp4']
    assert [entry.name for entry in page.queue.list.chosen()] == ['b.mp4']      # it stays chosen
    actions[texts.REMOVE].trigger()
    assert [entry.name for entry in page.session.queue.entries] == ['a.mp4', 'c.mp4']
    menu.close()


def test_a_dragged_row_goes_where_the_line_shows(page, qtbot, videos, monkeypatch):
    """The platform without a screen refuses every drag, so its beginning and its end are tested apart."""
    from PySide6.QtCore import QMimeData, QPointF
    from PySide6.QtGui import QDropEvent
    add(page, qtbot, videos)
    rows, allowed = page.queue.list, []
    monkeypatch.setattr(rows, 'startDrag', allowed.append)
    begin = rows.visualRect(rows.entries.index(0)).center()
    qtbot.mousePress(rows.viewport(), Qt.MouseButton.LeftButton, pos=begin)
    for down in (8, 20):
        qtbot.mouseMove(rows.viewport(), begin + QPoint(0, down))
    qtbot.mouseRelease(rows.viewport(), Qt.MouseButton.LeftButton, pos=begin)
    assert set(allowed) == {Qt.DropAction.MoveAction}                       # a copy would be refused inside one list
    assert rows.entries.flags(rows.rootIndex()) & Qt.ItemFlag.ItemIsDropEnabled
    assert rows.chosen() == page.session.queue.entries[:1]
    assert [rows.place_at(y) for y in (0, 40, 80, 100, 900)] == [0, 1, 1, 2, 3]

    class Drop(QDropEvent):
        def source(self):
            return rows
    spot = QPointF(20, rows.visualRect(rows.entries.index(2)).center().y() + 5)
    rows.dropEvent(Drop(spot, Qt.DropAction.MoveAction, QMimeData(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
    assert [entry.name for entry in page.session.queue.entries] == ['b.mp4', 'c.mp4', 'a.mp4']
    assert page.session.current.name == 'a.mp4' and rows.chosen() == [page.session.current]


def test_removing_the_open_file_stops_it(page, qtbot, videos):
    add(page, qtbot, videos)
    page.session.toggle()
    playing(page, qtbot)
    page.session.remove([page.session.current])
    assert not page.player.playing and page.session.clip is None and page.picture.hint.text() == texts.CHOOSE_ONE
    page.session.toggle()
    playing(page, qtbot, 'b.mp4')
    page.session.clear()
    assert page.stack.currentIndex() == 0 and not page.player.playing


def test_a_long_queue_reads_only_what_is_in_sight(page, qtbot, tmp_path):
    video = make_clip(tmp_path / 'one.mp4')
    page.session.queue.add([tmp_path / f'{number:04d}.mp4' for number in range(3000)])
    add(page, qtbot, [video])
    stay(qtbot)
    entries = page.session.queue.entries
    assert sum(entry.looked for entry in entries) < 60
    assert entries[-1].path == video.resolve()
    page.session.save(wait=True)
    assert len(kept_list(page)['files']) == logic.MOST_REMEMBERED


def test_rows_scrolled_past_are_read_when_they_are_seen_again(page, monkeypatch):
    from PySide6.QtGui import QImage
    from tools.player import loader
    from tools.player import session as session_module
    from tools.player.logic import Entry
    monkeypatch.setattr(loader.Loader, '_work', lambda self: None)         # it never gets to them
    entries = [Entry(Path(f'{number}.mp4')) for number in range(loader.MOST_WAITING + 5)]
    for entry in entries:
        page.session.look_at(entry)
    assert [entry.looked for entry in entries] == [False] * 5 + [True] * loader.MOST_WAITING
    monkeypatch.setattr(session_module, 'MOST_PICTURES', 3)
    page.session.queue.entries = entries
    for entry in entries[-5:]:
        page.session._pictured(entry, QImage())
    assert list(page.session.pictures) == entries[-3:] and not entries[-4].looked


def test_a_late_reading_does_not_take_the_reason_away(page, qtbot, videos):
    add(page, qtbot, videos[:1])
    page.session._failed('')
    page.session.loader.looked.emit(page.session.current, page.session.clip, '', False)
    assert page.session.current.problem == page.session.notice != ''


def test_previous_goes_to_the_start_when_nothing_was_played_before(page, qtbot, videos):
    add(page, qtbot, videos)
    page.session.set_shuffle(True)
    page.session.seek(1)
    page.session.go(-1)
    qtbot.waitUntil(lambda: page.player.position < 0.2, timeout=5000)
    assert page.session.current.name == 'a.mp4'


def test_seeking_on_the_strip(page, qtbot, videos):
    add(page, qtbot, videos[2:])
    assert page.strip.frames is not None and read(videos[2]).seconds == page.session.seconds
    spot = page.strip.rect().center()
    qtbot.mouseClick(page.strip, Qt.MouseButton.LeftButton, pos=spot)
    qtbot.waitUntil(lambda: abs(page.player.position - 3) < 0.2 and not page.player.busy, timeout=10000)
    assert not page.player.playing and page.clock.now.text() in ('0:02', '0:03')


def test_a_click_on_the_picture_plays_and_pauses(page, qtbot, videos):
    add(page, qtbot, videos[2:])
    qtbot.mouseClick(page.picture, Qt.MouseButton.LeftButton)
    playing(page, qtbot)
    qtbot.mouseClick(page.picture, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not page.player.playing, timeout=2000)


def test_a_double_click_does_not_stop_the_film_for_a_moment(page, qtbot, videos):
    add(page, qtbot, videos[2:])
    page.session.toggle()
    playing(page, qtbot)
    told = []
    page.player.state_changed.connect(told.append)
    qtbot.mouseClick(page.picture, Qt.MouseButton.LeftButton)
    qtbot.mouseDClick(page.picture, Qt.MouseButton.LeftButton)
    stay(qtbot, 500)
    assert page.big is not None and told == [] and page.player.playing


def test_the_speaker_shows_that_the_sound_is_off(page):
    """Its picture changes with its name, and comes back."""
    key = page.volume.speaker

    def looks():
        return key.accessibleName(), key.icon().pixmap(theme.ICON, theme.ICON).toImage()
    before = looks()
    page.session.set_muted(True)
    name, picture = looks()
    assert name == page_texts.UNMUTE and picture != before[1] and not picture.isNull()
    page.session.set_muted(False)
    assert looks() == before


def test_the_late_part_of_a_selection_goes_to_its_places(page, qtbot, tmp_path):
    """Explorer hands over a selection in pieces: what arrives a moment later stands where it belongs, not at the end."""
    films = {name: make_clip(tmp_path / f'{name}.mp4', seconds=1) for name in ('Extra', 'Part 1', 'Part 2', 'Part 10', 'Zoo')}

    def names():
        return [entry.path.stem for entry in page.session.queue.entries]

    page.accept_files([films['Extra']])
    qtbot.waitUntil(lambda: len(names()) == 1, timeout=10000)
    page.accept_files([films['Part 1'], films['Part 10']])
    qtbot.waitUntil(lambda: len(names()) == 3, timeout=10000)
    page.session.add([films['Part 2']], rest=True)
    qtbot.waitUntil(lambda: len(names()) == 4, timeout=10000)
    assert names() == ['Extra', 'Part 1', 'Part 2', 'Part 10']
    page.accept_files([films['Zoo']])
    qtbot.waitUntil(lambda: len(names()) == 5, timeout=10000)
    assert names()[-1] == 'Zoo'
