"""The page with real small videos: from the drop to the finished file."""
import threading
import time

import pytest

from conftest import make_clip, snapshot
from core import encode, media, safety
from core.errors import ConversionError, FileProblem
from tools.convert import logic, rows, texts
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


def states(page):
    return [row.state for row in page.rows.values()]


def add(page, qtbot, *paths):
    page.accept_files(list(paths))
    qtbot.waitUntil(lambda: page._reading == 0 and states(page) and rows.READING not in states(page), timeout=30000)
    return list(page.rows.values())


def over(page, qtbot):
    qtbot.waitUntil(lambda: page.job is not None and not page.working() and page.queue is None, timeout=60000)


def test_a_folder_of_videos_is_converted(page, qtbot, folder, ctx):
    make_clip(folder / 'one.mp4', seconds=2)
    make_clip(folder / 'two.mkv', seconds=1, sound=False)
    before = snapshot(folder)
    listed = add(page, qtbot, folder)
    assert [row.path.name for row in listed] == ['one.mp4', 'two.mkv'] and states(page) == ['ready', 'ready']
    assert not page.empty.isVisibleTo(page) and page.command.main.text() == texts.CONVERT
    page.press()
    assert page.command.main.text() == texts.STOP
    over(page, qtbot)
    assert states(page) == ['done', 'done']
    for row in listed:
        made = media.read(row.made.path)
        assert made.path.parent == ctx.guard().folder('Converted') and made.path.suffix == '.mp4'
    assert snapshot(folder) == before
    assert page.command.main.text() == texts.CONVERT


def test_done_videos_are_not_made_again_until_the_choices_change(page, qtbot, folder):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    page.press()
    over(page, qtbot)
    second, = [other for other in add(page, qtbot, make_clip(folder / 'two.mp4', seconds=1)) if other is not row]
    first = row.made
    page.press()
    over(page, qtbot)
    assert row.made is first and second.state == rows.DONE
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
    assert broken.state == rows.FAILED and broken.problem.text() and broken.act.text() == texts.CHOOSE_FILE
    page.press()
    over(page, qtbot)
    assert (broken.state, fine.state) == (rows.FAILED, rows.DONE)


def test_sound_alone_is_no_video(page, qtbot, folder):
    from conftest import ffmpeg
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=1', folder / 'song.mp4')
    row, = add(page, qtbot, folder / 'song.mp4')
    assert row.state == rows.FAILED and row.problem.text() == texts.SOUND_ONLY


def test_stop_and_go_on(page, qtbot, folder, monkeypatch):
    listed = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1), make_clip(folder / 'two.mp4', seconds=1))
    real = encode.make

    def slow(clip, *args, cancel, progress, **more):
        progress(30.0, 12.0)
        while True:
            cancel.check()
            time.sleep(0.01)
    monkeypatch.setattr(encode, 'make', slow)
    page.press()
    qtbot.waitUntil(lambda: listed[0].state == rows.WORKING and listed[0].percent == 30, timeout=10000)
    assert listed[0].how.text() == '30%' and listed[1].state == rows.WAITING
    page.press()
    assert page.command.main.text() == texts.STOPPING
    over(page, qtbot)
    assert states(page) == [rows.STOPPED, rows.STOPPED]
    monkeypatch.setattr(encode, 'make', real)
    page.press()
    over(page, qtbot)
    assert states(page) == [rows.DONE, rows.DONE]


def test_videos_whose_reading_was_stopped_can_be_added_again(page, qtbot, folder, monkeypatch, ctx):
    paths = [make_clip(folder / f'{name}.mp4', seconds=1) for name in ('one', 'two')]
    real = media.read

    def slow(path, *, cancel=None):
        while True:
            cancel.check()
            time.sleep(0.01)
    monkeypatch.setattr(media, 'read', slow)
    page.accept_files(paths)
    qtbot.waitUntil(lambda: states(page) == [rows.READING, rows.READING], timeout=10000)
    ctx.jobs.cancel_all()
    qtbot.waitUntil(lambda: page._reading == 0, timeout=10000)
    assert not page.rows
    monkeypatch.setattr(media, 'read', real)
    assert [row.state for row in add(page, qtbot, *paths)] == [rows.READY, rows.READY]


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
    assert states(page) == [rows.DONE] and page.job.error in ('', None)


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
    qtbot.waitUntil(lambda: first.state == rows.WORKING, timeout=10000)
    page.accept_files([make_clip(folder / 'three.mp4', seconds=1)])
    qtbot.waitUntil(lambda: states(page) == ['working', 'waiting', 'waiting'], timeout=30000)
    page.take_off(second)
    page.take_off(first)                    # the one being converted: it stops, the next one starts
    held['on'] = False
    over(page, qtbot)
    third, = page.rows.values()
    assert third.path.name == 'three.mp4' and third.state == rows.DONE


def test_an_unexpected_end_does_not_start_over(page, qtbot, folder, monkeypatch):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    monkeypatch.setattr(logic.Queue, 'run', lambda *_: 1 / 0)
    page.press()
    over(page, qtbot)
    assert row.state == rows.FAILED and 'ZeroDivisionError' in row.problem.text() and not page.working()


def test_the_problem_and_the_place_where_it_broke(page, qtbot, folder, monkeypatch):
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=2))

    def broken(*_, **__):
        raise ConversionError('Too bad.')
    monkeypatch.setattr(encode, 'make', broken)
    page.press()
    over(page, qtbot)
    assert row.problem.text() == 'Too bad.' and row.act.text() == texts.TRY_AGAIN
    row.fail(encode.Damaged(1.0))
    assert row.strip.done == pytest.approx(1.0 / row.clip.seconds) and row.strip.state == 'failed'
    assert row.act.text() == texts.CHOOSE_FILE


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
    add(page, qtbot, make_clip(folder / ('a very long name ' * 9 + '.mp4'), seconds=1))
    for preset in logic.PRESETS:
        page.command._set('preset', preset)
        qtbot.wait(20)                      # a control shown for the first time gets its look only then
        assert page.minimumSizeHint().width() <= 960, preset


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
    assert row.state == rows.FAILED and str(row.error) == texts.BESIDE_CANNOT and not started
    assert row.act.text() == texts.TRY_AGAIN and snapshot(folder) == before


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
    assert row.state == rows.FAILED and str(row.error) == texts.BESIDE_NO_ROOM


def test_a_folder_lost_at_the_end_does_not_throw_the_work_away(page, qtbot, folder, monkeypatch, ctx):
    def gone(*_args, **_kwargs):
        raise PermissionError(13, 'no', 'one.mp4')
    monkeypatch.setattr(safety.OutputGuard, 'publish_beside', gone)
    row, = add(page, qtbot, make_clip(folder / 'one.mp4', seconds=1))
    before = snapshot(folder)
    next_to(page)
    page.press()
    over(page, qtbot)
    assert row.state == rows.DONE and row.made.path.parent == ctx.guard().folder('Converted') and row.made.path.is_file()
    assert row.made.notes[-1].startswith(texts.BESIDE_NOT) and row.notes.isVisibleTo(page)
    assert snapshot(folder) == before
    assert page.job.message.endswith(texts.SUMMARY_ELSEWHERE.format(count=1))


def test_a_stop_leaves_nothing_next_to_the_original(page, qtbot, folder):
    make_clip(folder / 'long.mp4', seconds=30)
    before = snapshot(folder)
    row, = add(page, qtbot, folder / 'long.mp4')
    next_to(page)
    page.press()
    qtbot.waitUntil(lambda: row.state == rows.WORKING and row.percent > 0, timeout=30000)
    page.press()
    over(page, qtbot)
    assert row.state == rows.STOPPED and snapshot(folder) == before
