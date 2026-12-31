"""The page with real small videos: from the drop to the finished file."""
import threading
import time
from dataclasses import replace

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QMenu, QToolButton

from conftest import make_clip, snapshot
from core import encode, intake, media, page_texts, safety
from core import texts as core_texts
from core.errors import ConversionError, FileProblem
from tools.convert import logic, rows, texts, videos
from tools.convert.ui import ConvertPage


@pytest.fixture
def page(qtbot, ctx):
    made = ConvertPage(ctx)
    qtbot.addWidget(made)
    made.resize(1000, 700)
    made.show()
    yield made
    made.shutdown()


@pytest.fixture
def folder(tmp_path):
    where = tmp_path / 'videos'
    where.mkdir()
    return where


def seen(page, video) -> rows.Row:
    """The row that shows this video: only those in sight have one."""
    return page.list.rows[video]


def states(page):
    return [row.state for row in page.rows.values()]


def add(page, qtbot, *paths):
    page.accept_files(list(paths))
    qtbot.waitUntil(lambda: page._reading == 0 and states(page) and videos.READING not in states(page), timeout=30000)
    return list(page.rows.values())


def over(page, qtbot):
    qtbot.waitUntil(lambda: page.job is not None and not page.working() and page.queue is None, timeout=60000)


def test_a_folder_of_videos_is_converted(page, qtbot, folder, ctx):
    make_clip(folder / 'one.mp4', seconds=2)
    make_clip(folder / 'two.mkv', seconds=1, sound=False)
    before = snapshot(folder)
    listed = add(page, qtbot, folder)
    assert [row.path.name for row in listed] == ['one.mp4', 'two.mkv'] and states(page) == ['ready', 'ready']
    assert not page.empty.isVisibleTo(page) and page.command.main.accessibleName() == texts.JOB_CONVERT.format(count=2)
    page.press()
    assert page.command.main.text() == texts.STOP
    over(page, qtbot)
    assert states(page) == ['done', 'done']
    for row in listed:
        made = media.read(row.made.path)
        assert made.path.parent == ctx.guard().folder('Converted') and made.path.suffix == '.mp4'
    assert snapshot(folder) == before
    assert page.command.main.accessibleName() == texts.JOB_CONVERT.format(count=2)


def test_done_videos_are_not_made_again_until_the_choices_change(page, qtbot, folder):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.press()
    over(page, qtbot)
    second, = [other for other in add(page, qtbot, make_clip(folder / 'two.mp4', seconds=1)) if other is not row]
    first = row.made
    page.press()
    over(page, qtbot)
    assert row.made is first and second.state == videos.DONE
    page.command.preset.set_value(logic.PHONE)
    page.command._set('preset', logic.PHONE)
    page.press()
    over(page, qtbot)
    assert row.made is not first and row.made.path != first.path


def test_a_broken_file_says_so_and_the_others_go_on(page, qtbot, folder):
    bad = folder / 'bad.mp4'
    bad.write_bytes(b'no video at all' * 500)
    good = make_clip(folder / 'good.mp4', seconds=1)
    broken, fine = add(page, qtbot, bad, good)
    assert broken.state == videos.FAILED and seen(page, broken).problem.text() and seen(page, broken).act.text() == texts.CHOOSE_FILE
    page.press()
    over(page, qtbot)
    assert (broken.state, fine.state) == (videos.FAILED, videos.DONE)


def test_sound_alone_is_no_video(page, qtbot, folder):
    from conftest import ffmpeg
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=1', folder / 'song.mp4')
    row, = add(page, qtbot, folder / 'song.mp4')
    assert row.state == videos.FAILED and seen(page, row).problem.text() == texts.SOUND_ONLY


def test_stop_and_go_on(page, qtbot, folder, monkeypatch):
    listed = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1), make_clip(folder / 'two.mp4', seconds=1))
    real, looked = encode.make, threading.Event()

    def slow(clip, *args, cancel, progress, **more):
        progress(30.0, 12.0)
        while not cancel.cancelled:
            time.sleep(0.01)
        looked.wait(10)                         # else it can be over before the button is looked at
        cancel.check()
    monkeypatch.setattr(encode, 'make', slow)
    page.press()
    qtbot.waitUntil(lambda: listed[0].state == videos.WORKING and listed[0].percent == 30, timeout=10000)
    assert seen(page, listed[0]).how.text() == '30%' and listed[1].state == videos.WAITING
    page.press()
    assert page.command.main.text() == texts.STOPPING
    looked.set()
    over(page, qtbot)
    assert states(page) == [videos.STOPPED, videos.STOPPED]
    monkeypatch.setattr(encode, 'make', real)
    page.press()
    over(page, qtbot)
    assert states(page) == [videos.DONE, videos.DONE]


def test_videos_whose_reading_was_stopped_can_be_added_again(page, qtbot, folder, monkeypatch, ctx):
    paths = [make_clip(folder / f'{name}.mp4', seconds=1) for name in ('one', 'two')]
    real = media.read

    def slow(path, *, cancel=None):
        while True:
            cancel.check()
            time.sleep(0.01)
    monkeypatch.setattr(media, 'read', slow)
    page.accept_files(paths)
    qtbot.waitUntil(lambda: states(page) == [videos.READING, videos.READING], timeout=10000)
    ctx.jobs.cancel_all()
    qtbot.waitUntil(lambda: page._reading == 0, timeout=10000)
    assert not page.rows
    monkeypatch.setattr(media, 'read', real)
    assert [row.state for row in add(page, qtbot, *paths)] == [videos.READY, videos.READY]


def test_convert_pressed_in_the_moment_the_last_one_ends(page, qtbot, folder):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.press()
    first = page.job
    limit = time.monotonic() + 30
    while first.active and time.monotonic() < limit:        # without the window hearing of it
        time.sleep(0.002)
    assert page.queue is not None and not page.working()
    page.start([row])
    qtbot.waitUntil(lambda: page.job is not first, timeout=10000)
    over(page, qtbot)
    assert states(page) == [videos.DONE] and page.job.error in ('', None)


def test_a_video_added_or_taken_off_while_it_works(page, qtbot, folder, monkeypatch):
    first, second = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1), make_clip(folder / 'two.mp4', seconds=1))
    real, held = encode.make, {'on': True}

    def slow(clip, *args, cancel, progress, **more):
        progress(10.0, None)
        while held['on']:
            cancel.check()
            time.sleep(0.01)
        return real(clip, *args, cancel=cancel, progress=progress, **more)
    monkeypatch.setattr(encode, 'make', slow)
    page.press()
    qtbot.waitUntil(lambda: first.state == videos.WORKING, timeout=10000)
    page.accept_files([make_clip(folder / 'three.mp4', seconds=1)])
    qtbot.waitUntil(lambda: states(page) == ['working', 'waiting', 'waiting'], timeout=30000)
    page.take_off(second)
    page.take_off(first)                    # the one being converted: it stops, the next one starts
    held['on'] = False
    over(page, qtbot)
    third, = page.rows.values()
    assert third.path.name == 'three.mp4' and third.state == videos.DONE


def test_an_unexpected_end_does_not_start_over(page, qtbot, folder, monkeypatch):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    monkeypatch.setattr(logic.Queue, 'run', lambda *_: 1 / 0)
    page.press()
    over(page, qtbot)
    assert row.state == videos.FAILED and seen(page, row).problem.text() == core_texts.UNEXPECTED and not page.working()


def test_the_problem_and_the_place_where_it_broke(page, qtbot, folder, monkeypatch):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=2))

    def broken(*_, **__):
        raise ConversionError('Too bad.')
    monkeypatch.setattr(encode, 'make', broken)
    page.press()
    over(page, qtbot)
    assert seen(page, row).problem.text() == 'Too bad.' and seen(page, row).act.text() == texts.TRY_AGAIN
    row.fail(encode.Damaged(1.0))
    assert seen(page, row).strip.done == pytest.approx(1.0 / row.clip.seconds) and seen(page, row).strip.state == 'failed'
    assert seen(page, row).act.text() == texts.SAVE_UP_TO.format(time='0:01')
    row.fail(encode.Damaged(0.4))
    assert seen(page, row).act.text() == texts.CHOOSE_FILE


def test_a_size_that_is_no_size_is_not_used(page, qtbot, folder):
    add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.command.fit.setText('a lot')
    page.press()
    assert not page.working() and page.command.fit.property('error')
    page.command.fit.setText('25')
    page.command._fit_typed()
    assert page.command.fit.text() == '25 MB' and not page.command.fit.property('error')


def test_choices_are_remembered(page, qtbot, ctx):
    page.command._set('preset', logic.DISCORD_)
    page.command._set('discord', 'nitro')
    other = ConvertPage(ctx)
    qtbot.addWidget(other)
    assert other.command.choice['preset'] == logic.DISCORD_ and other.command.choice['discord'] == 'nitro'


def test_only_the_choices_of_the_preset_show(page):
    command = page.command
    shown = {'smaller': {'fit', 'format'}, 'phone': {'fixed'}, 'discord': {'discord'}, 'tv': {'fixed'}, 'custom': {'quality', 'format'}}
    for preset, wanted in shown.items():
        command._set('preset', preset)
        assert {name for name in ('fit', 'discord', 'quality', 'format', 'fixed')
                if getattr(command, name).isVisibleTo(command)} == wanted


def test_the_page_fits_the_smallest_window(in_language, app_look, page, qtbot, folder):
    row, = add(page, qtbot, make_clip(folder / ('a very long name ' * 9 + '.mp4'), seconds=1))
    page.command.toggle_more()
    for changes in (*({'preset': preset} for preset in logic.PRESETS), {'quality': logic.SAME}, {'sound_format': 'm4a'}):
        page.command.choice.update(changes)
        page.command._show()
        qtbot.wait(20)                      # a control shown for the first time gets its look only then
        assert page.minimumSizeHint().width() <= 960, changes
    for state in (dict(state=videos.DONE, made=encode.Made(row.path, 999_000_000, 1.0, (encode.texts.CAME_OUT_BIGGER, 'more'))),
                  dict(state=videos.FAILED, error=encode.Damaged(3000.0))):
        row.set_state(**state)
        qtbot.wait(20)
        assert page.minimumSizeHint().width() <= 960, state


def test_a_long_name_is_shortened_only_where_it_is_painted(qtbot):
    label = rows.ShortLabel()
    qtbot.addWidget(label)
    label.set_words('A very long name of a video that was filmed on a Sunday.mp4')
    label.resize(120, 20)
    assert label.is_cut() and label.shown_text().startswith('A') and label.shown_text().endswith('4')
    assert label.text() == label.accessibleName() == 'A very long name of a video that was filmed on a Sunday.mp4'
    label.resize(label.sizeHint())
    assert not label.is_cut()


def test_the_sound_choices_follow_the_preset(page):
    """What another preset does not have shows as its normal sound there, and is still chosen on the way back."""
    line = page.command
    for preset, names in texts.SOUND_NAMES.items():
        line._set('preset', preset)
        assert list(line.sound.actions_) == list(names) == list(logic.SOUNDS_OF[preset])
    line._set('preset', 'custom')
    line._set('sound', 'copy')
    line._set('preset', 'smaller')
    assert line.sound.value() == 'small'
    line._set('preset', 'custom')
    assert line.sound.value() == 'copy'


# ---------- next to the originals ----------

def next_to(page, on=True):
    page.command.beside.setChecked(on)


def test_the_result_goes_next_to_its_original_and_replaces_nothing(page, qtbot, tmp_path, folder, ctx):
    other = tmp_path / 'año nuevo & más 🎬'
    other.mkdir()
    first, second = make_clip(folder / 'one.mp4', seconds=1), make_clip(other / 'two.mkv', seconds=1)
    (other / 'two.mp4').write_bytes(b'someone else made this')
    before = snapshot(folder), snapshot(other)
    one, two = add(page, qtbot, first, second)
    assert not page.beside.isVisibleTo(page)
    next_to(page)
    assert page.beside.isVisibleTo(page)
    page.press()
    over(page, qtbot)
    assert states(page) == ['done', 'done']
    assert one.made.path == folder / 'one (1).mp4' and two.made.path == other / 'two (1).mp4'
    assert media.read(one.made.path).video and texts.BESIDE_NOT not in ' '.join(one.made.notes + two.made.notes)
    after = snapshot(folder), snapshot(other)
    assert {k: v for k, v in after[0].items() if k != 'one (1).mp4'} == before[0]
    assert {k: v for k, v in after[1].items() if k != 'two (1).mp4'} == before[1]
    assert not list(ctx.guard().folder('Converted').glob('*.mp4'))
    assert len(ctx.guard().changes()) == 2


def test_where_it_goes_counts_as_another_choice_and_is_remembered(page, qtbot, folder, ctx):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.press()
    over(page, qtbot)
    first = row.made.path
    assert first.parent != folder
    next_to(page)
    page.press()                            # done already, but not there
    over(page, qtbot)
    assert row.made.path.parent == folder and first.is_file()
    other = ConvertPage(ctx)
    qtbot.addWidget(other)
    assert other.command.beside.isChecked()


def test_switched_while_it_works_it_counts_for_the_next_ones(page, qtbot, folder, monkeypatch):
    go, bar = threading.Event(), []
    page.ctx.bus.saves.connect(lambda _page, words: bar.append(words))
    real = encode.make

    def make(*args, **kwargs):
        go.wait(20)
        return real(*args, **kwargs)
    monkeypatch.setattr(logic.encode, 'make', make)
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.press()
    next_to(page)
    assert not page.beside.isVisibleTo(page)            # these still go to the output folder
    assert bar[-1] == ''
    go.set()
    over(page, qtbot)
    assert row.made.path.parent != folder and page.beside.isVisibleTo(page)
    assert bar[-1] == texts.BESIDE                      # what the bottom bar says, in place of the output folder


def test_a_folder_that_takes_nothing_is_said_before_the_work(page, qtbot, folder, monkeypatch):
    started = []
    monkeypatch.setattr(safety.OutputGuard, 'workspace', lambda *a: started.append(1))

    def closed(_guard, original):
        raise FileProblem('no')
    monkeypatch.setattr(safety.OutputGuard, 'check_beside', closed)
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    before = snapshot(folder)
    next_to(page)
    page.press()
    over(page, qtbot)
    assert row.state == videos.FAILED and str(row.error) == texts.BESIDE_CANNOT and not started
    assert seen(page, row).act.text() == texts.TRY_AGAIN and snapshot(folder) == before


def test_no_room_on_the_drive_of_the_original(page, qtbot, folder, monkeypatch):
    real = safety.OutputGuard.check_room

    def room(guard, size, place=None):
        if place is not None:
            raise FileProblem('full')
        return real(guard, size)
    monkeypatch.setattr(safety.OutputGuard, 'check_room', room)
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    next_to(page)
    page.press()
    over(page, qtbot)
    assert row.state == videos.FAILED and str(row.error) == texts.BESIDE_NO_ROOM


def test_a_folder_lost_at_the_end_does_not_throw_the_work_away(page, qtbot, folder, monkeypatch, ctx):
    def gone(*_args, **_kwargs):
        raise PermissionError(13, 'no', 'one.mp4')
    monkeypatch.setattr(safety.OutputGuard, 'publish_beside', gone)
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    before = snapshot(folder)
    next_to(page)
    page.press()
    over(page, qtbot)
    assert row.state == videos.DONE and row.made.path.parent == ctx.guard().folder('Converted') and row.made.path.is_file()
    assert row.made.notes[-1].startswith(texts.BESIDE_NOT) and seen(page, row).notes.isVisibleTo(page)
    assert snapshot(folder) == before
    assert page.job.message.endswith(texts.SUMMARY_ELSEWHERE.format(count=1))


def test_a_stop_leaves_nothing_next_to_the_original(page, qtbot, folder):
    make_clip(folder / 'long.mp4', seconds=30)
    before = snapshot(folder)
    row, = add(page, qtbot, folder / 'long.mp4')
    next_to(page)
    page.press()
    qtbot.waitUntil(lambda: row.state == videos.WORKING and row.percent > 0, timeout=30000)
    page.press()
    over(page, qtbot)
    assert row.state == videos.STOPPED and snapshot(folder) == before


# ---------- before and after ----------

@pytest.fixture
def known(page, qtbot):
    """The page once it knows what ffmpeg can do."""
    page.shown()
    qtbot.waitUntil(lambda: page.command.engine is not None, timeout=30000)
    return page


def settled(page, qtbot):
    qtbot.waitUntil(lambda: page.command.engine is not None and not page.count_timer.isActive(), timeout=10000)


def test_a_row_says_before_the_work_what_will_come_of_it(known, qtbot, folder):
    page = known
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=2))
    settled(page, qtbot)
    assert seen(page, row).figures.isVisibleTo(page) and seen(page, row).figures.text() == texts.COPIED
    page.command._set('preset', logic.CUSTOM)
    settled(page, qtbot)
    assert seen(page, row).figures.text() == texts.AFTER.format(size=logic.about(row.foreseen.bytes))
    page.command._pick_format('webm')
    page.command._set('quality', logic.SAME)
    settled(page, qtbot)
    assert seen(page, row).problem.isVisibleTo(page) and 'WebM cannot hold' in seen(page, row).problem.text() and not seen(page, row).figures.isVisibleTo(page)
    assert 'WebM cannot hold' in row.details() and str(row.path) in row.details()


def test_a_finished_row_says_the_first_note_in_words(page, qtbot, folder):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.press()
    over(page, qtbot)
    assert seen(page, row).note.isVisibleTo(page) and seen(page, row).note.text() == row.made.notes[0] == encode.texts.ALREADY_FITS.format(limit='100 MB')
    window = page.show_details(row)
    qtbot.addWidget(window)
    text = window.body.toPlainText()
    assert row.made.notes[0] in text and str(row.made.path) in text and str(row.path) in text
    window.close()


def two_sounds(folder):
    """A film with an English and a Spanish sound track."""
    from conftest import ffmpeg
    ffmpeg('-i', make_clip(folder / 'clip.mp4', seconds=1), '-map', '0:v', '-map', '0:a', '-map', '0:a', '-c', 'copy',
           '-metadata:s:a:0', 'language=eng', '-metadata:s:a:1', 'language=spa', folder / 'film.mkv')
    return folder / 'film.mkv'


@pytest.mark.parametrize('sound', ['', 'm4a'])
def test_a_row_says_first_that_a_sound_track_was_left_out(known, qtbot, folder, sound):
    """Copied with no loss is only half of it, before the work and after."""
    page = known
    row, = add(page, qtbot, two_sounds(folder))
    if sound:
        page.command._set('preset', logic.CUSTOM)
        page.command._set('sound_format', sound)
    settled(page, qtbot)
    assert seen(page, row).figures.isVisibleTo(page) and seen(page, row).figures.text() != texts.COPIED
    page.press()
    over(page, qtbot)
    assert len(media.read(row.made.path).audio) == 1
    assert seen(page, row).note.isVisibleTo(page) and seen(page, row).note.text() == encode.texts.SOUND_TRACKS_LEFT.format(count=1)
    assert any('copied' in note for note in row.made.notes[1:])


@pytest.mark.parametrize('others, said', [
    (('photo.jpg', 'notes.txt'), lambda: page_texts.LEFT_OUT.format(count=2, wanted='videos')),
    (('photo.jpg',), lambda: page_texts.LEFT_OUT_ONE['image'].format(name='photo.jpg', wanted='videos')), ((), lambda: None)])
def test_what_is_left_out_is_said(page, qtbot, folder, ctx, others, said):
    heard = []
    ctx.bus.message.connect(heard.append)
    for name in others:
        (folder / name).write_bytes(b'something')
    listed = add(page, qtbot, make_clip(folder / 'clip.mp4', seconds=1), *(folder / name for name in others))
    assert [row.path.name for row in listed] == ['clip.mp4'] and heard == list(filter(None, [said()]))


def test_a_long_note_leaves_the_name_readable(page, qtbot, folder):
    row, = add(page, qtbot, make_clip(folder / 'Holidays by the sea with everyone.mp4', seconds=1))
    page.resize(960, 600)
    row.set_state(videos.DONE, made=encode.Made(row.path, 999_000_000, 1.0, ('A long note about what became of it. ' * 5,)))
    qtbot.wait(20)
    assert seen(page, row).name.width() >= rows.NAME and seen(page, row).note.is_cut() and seen(page, row).act.isVisibleTo(page)


def test_a_failed_row_shows_its_whole_message(page, qtbot, folder):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    row.fail(ConversionError('A long story. ' * 30))
    menu = page._menu([row], page.rect().center())
    action = next(action for action in menu.actions() if action.text() == 'Details…')
    action.trigger()
    window = next(other for other in page.window().findChildren(QDialog) if other.isVisible())
    assert ('A long story. ' * 30).strip() in window.body.toPlainText()
    window.close()
    menu.close()


def test_the_good_part_of_a_damaged_video_is_saved(page, qtbot, folder):
    from tests.test_encode_make import noisy
    whole = noisy(folder / 'whole.mp4', seconds=4, extra=['-movflags', '+faststart'])
    data = whole.read_bytes()
    whole.unlink()
    (folder / 'cut.mp4').write_bytes(data[:int(len(data) * 0.7)])
    before = snapshot(folder)
    row, = add(page, qtbot, folder / 'cut.mp4')
    page.command._set('preset', logic.CUSTOM)
    page.press()
    over(page, qtbot)
    assert row.state == videos.FAILED and seen(page, row).act.text() == texts.SAVE_UP_TO.format(time='0:02')
    seen(page, row).act.click()
    over(page, qtbot)
    assert row.state == videos.DONE and media.read(row.made.path).seconds == pytest.approx(2, abs=0.2)
    assert seen(page, row).note.text() == texts.SAVED_UP_TO.format(time='0:02') and snapshot(folder) == before


def test_only_the_sound_from_the_page(page, qtbot, folder, ctx):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.command._set('preset', logic.CUSTOM)
    page.command._pick_format('mp3')
    assert not page.command.quality.isVisibleTo(page) and page.command.choice['format'] == 'mp4'
    page.press()
    over(page, qtbot)
    assert row.state == videos.DONE and row.made.path.name == 'one.mp3' and media.read(row.made.path).video is None
    page.command._pick_format('mkv')
    assert page.command.quality.isVisibleTo(page) and logic.settings_of(page.command.choice).format == 'mkv'
    page.command._set('preset', logic.SMALLER)
    assert 'mp3' not in page.command.format.names


def test_folders_are_kept(page, qtbot, folder, ctx):
    (folder / 'Day 1').mkdir()
    make_clip(folder / 'one.mp4', seconds=1)
    make_clip(folder / 'Day 1' / 'one.mp4', seconds=1)
    page.command.folders.setChecked(True)
    add(page, qtbot, folder)
    page.press()
    over(page, qtbot)
    root = ctx.guard().folder('Converted')
    assert sorted(path.relative_to(root).as_posix() for path in root.rglob('*.mp4')) == ['videos/Day 1/one.mp4', 'videos/one.mp4']
    page.command.beside.setChecked(True)
    assert page.command.options['folders'].isHidden()


def test_a_size_for_e_mail(page, qtbot):
    arrow = page.command.fit.findChild(QToolButton)
    QTest.mousePress(arrow, Qt.MouseButton.LeftButton)              # as the button goes down, like every menu
    menu = QApplication.activePopupWidget()
    assert isinstance(menu, QMenu)
    menu.actions()[0].trigger()
    assert page.command.choice['megabytes'] == 14 and page.command.fit.text() == '14 MB'
    menu.close()


# ---------- keys ----------

def test_the_keys_of_the_page(page, qtbot, folder, monkeypatch):
    page.shown()
    assert page.focusWidget() is page.first
    one, two, three = add(page, qtbot, *(make_clip(folder / f'{name}.mp4', seconds=1) for name in ('one', 'two', 'three')))
    page.list.setCurrentIndex(page.list.videos.index(1, 0))
    seen(page, two).cross.setFocus()
    page._take_out_chosen()
    assert list(page.rows.values()) == [one, three] and page.list.focused() is three and page.list.shows_focus()
    page._take_out_chosen()
    page._take_out_chosen()
    assert not page.rows and page.focusWidget() is page.first and (folder / 'one.mp4').is_file()
    started = []
    monkeypatch.setattr(page, 'press', lambda: started.append(1))
    page._start_key()
    assert not started                      # nothing to convert
    add(page, qtbot, folder / 'one.mp4')
    page._start_key()
    with monkeypatch.context() as now:      # (no longer than this: the page's own timers ask it too)
        now.setattr(page, 'working', lambda: True)
        page._start_key()                   # it would stop the work
    assert started == [1]
    keys = {shortcut.key().toString() for shortcut in page.findChildren(QShortcut)}
    assert {'Ctrl+O', 'Ctrl+S', 'Del', 'Ctrl+I', 'Ctrl+A', 'Ctrl+Z', 'Ctrl+Y'} <= keys


def test_the_keys_of_the_list_arrive_from_the_keyboard(page, qtbot, folder, monkeypatch):
    one, two = add(page, qtbot, *(make_clip(folder / f'{name}.mp4', seconds=1) for name in ('one', 'two')))
    page.window().activateWindow()
    shown = []
    monkeypatch.setattr(page, 'show_details', shown.append)
    page.list.setCurrentIndex(page.list.videos.index(1, 0))
    cross = seen(page, two).cross
    cross.setFocus()
    qtbot.keyClick(cross, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    assert shown == [two]
    qtbot.keyClick(cross, Qt.Key.Key_Delete)
    assert list(page.rows.values()) == [one]
    qtbot.keyClick(page.list, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert list(page.rows.values()) == [one, two]


# ---------- long lists ----------

@pytest.mark.alone
def test_three_hundred_videos_never_stop_the_window(known, qtbot, folder, monkeypatch):
    """No turn of the window's own thread may be long: the mouse and the keys wait for it. Measured with a timer that wants to come
    every 5 ms; computers that are busy with other things get some room (alone it stays below 50 ms)."""
    page = known
    source = make_clip(folder / 'one.mp4', seconds=1)
    clip = media.read(source)
    paths = [folder / f'{number:03}.mp4' for number in range(300)]
    monkeypatch.setattr(intake, 'take', lambda _paths: intake.Taken(('video',), paths))
    monkeypatch.setattr(media, 'read', lambda path, cancel=None: replace(clip, path=path))
    gaps, last = [], [time.perf_counter()]

    def tick():
        now = time.perf_counter()
        gaps.append(now - last[0])
        last[0] = now
    timer = QTimer(page)
    timer.timeout.connect(tick)
    timer.start(5)
    add(page, qtbot, folder)
    settled(page, qtbot)
    assert len(page.rows) == 300 and all(row.state == videos.READY for row in page.rows.values()) and all(row.foreseen for row in page.list.rows)
    print('longest stops', [round(gap, 3) for gap in sorted(gaps)[-5:]])
    assert max(gaps) < 0.15


def test_the_same_videos_added_twice_at_once_are_listed_once(page, qtbot, folder):
    paths = [folder / f'{number}.mp4' for number in range(60)]
    found = [(path, ()) for path in paths]
    page._found(found)
    page._found(found + [(folder / 'other.mp4', ())])
    assert [row.path for row in page.rows.values()] == [*paths, folder / 'other.mp4']
    page._found(found)
    page._found([(folder / 'last.mp4', ())])
    assert len(page.rows) == len(page.list.videos.shown) == 62
    page.clear_list()
    assert not page.rows and not page.list.videos.shown and not page.list.rows


# ---------- one video is made at a time ----------

@pytest.fixture
def other_work(ctx, qtbot):
    """Another page makes a video until this is set."""
    go = threading.Event()
    job = ctx.jobs.submit('Cut a film', 'Trim', lambda job: go.wait(20), heavy=True)
    qtbot.waitUntil(lambda: job.state == 'Running', timeout=5000)
    yield go
    go.set()
    job.thread.join(5)          # (no events here: they would delete the page before it is shut down)


def waits(page, qtbot):
    qtbot.waitUntil(lambda: page.job is not None and page.job.waiting and page.turn.isVisibleTo(page), timeout=5000)


def test_converting_waits_for_its_turn_and_says_so(page, qtbot, folder, ctx, other_work):
    lines = []
    ctx.bus.status.connect(lambda _tool, line: lines.append(line))
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.press()
    waits(page, qtbot)
    assert '“Cut a film”' in page.turn.text() and page.turn.text() in lines and row.state == videos.WAITING
    assert page.command.main.text() == texts.STOP
    other_work.set()
    over(page, qtbot)
    assert row.state == videos.DONE and not page.turn.isVisibleTo(page)


def test_stop_works_while_it_waits(page, qtbot, folder, other_work):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.press()
    waits(page, qtbot)
    page.press()
    over(page, qtbot)
    assert row.state == videos.STOPPED and not page.turn.isVisibleTo(page) and not other_work.is_set()


def test_with_nothing_left_it_no_longer_waits(page, qtbot, folder, other_work):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.press()
    waits(page, qtbot)
    page.take_off(row)
    over(page, qtbot)
    assert not page.rows and not other_work.is_set()


# ---------- the shared parts ----------

def test_the_technical_words_are_only_in_details(page, qtbot, folder, monkeypatch):
    one, two = add(page, qtbot, *(make_clip(folder / f'{name}.mp4', seconds=1) for name in ('one', 'two')))

    def broken(*_, **__):
        raise ConversionError('Too bad.', details='moov atom not found')
    monkeypatch.setattr(encode, 'make', broken)
    page.press()
    over(page, qtbot)
    assert seen(page, one).problem.text() == 'Too bad.' and 'moov atom' in one.details()

    def whole(self, job, guard):
        raise ConversionError('No room.', details='errno 28')
    monkeypatch.setattr(logic.Queue, 'run', whole)
    page.press()
    over(page, qtbot)
    for row in (one, two):
        assert row.state == videos.FAILED and seen(page, row).problem.text() == 'No room.' and 'errno 28' in row.details()


def test_what_can_be_done_with_a_finished_video(page, qtbot, folder):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.press()
    over(page, qtbot)
    menu = page._menu([row], page.rect().center())
    words = [action.text() for action in menu.actions() if action.text()]
    assert words[:2] == ['Show file', 'Copy'] and 'Details…' in words and texts.SHOW_ORIGINAL in words
    menu.close()
