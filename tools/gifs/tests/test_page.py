"""The page with a real small video: open, mark, make. The sound stays off: nothing is played aloud."""
import pytest

from conftest import ffmpeg, make_clip, snapshot
from core import media, page_texts
from core.jobs import Job
from tools.gifs import logic, texts
from tools.gifs import ui as page_module

from .helpers import files_in


@pytest.fixture
def page(qtbot, ctx):
    made = page_module.GifsPage(ctx)
    qtbot.addWidget(made)
    made.resize(1000, 620)
    made.show()
    yield made
    made.shutdown()


@pytest.fixture
def video(tmp_path):
    (tmp_path / 'videos').mkdir()
    return make_clip(tmp_path / 'videos' / 'beach.mp4', seconds=6)


@pytest.fixture
def opened(page, qtbot, video):
    page.accept_files([video])
    qtbot.waitUntil(lambda: page.clip is not None, timeout=30000)
    return page


def go(page, qtbot, seconds):
    page._go(seconds)
    qtbot.waitUntil(lambda: abs(page.player.position - seconds) < 0.05, timeout=10000)


def over(page, qtbot):
    qtbot.waitUntil(lambda: page.job is not None and not page.working() and page.outcome is not None, timeout=90000)


def test_a_video_opens_with_its_facts(opened):
    assert opened.stack.currentIndex() == 1
    assert (opened.name.text(), opened.facts.text(), opened.rate.text()) == ('beach.mp4', '160×90  0:06', '10 fps')
    assert opened.make.text() == texts.MAKE_GIF and opened.make.isEnabled()
    assert opened.note.text() == texts.NOTE_ANIMATION.format(count=50, width=160, height=90)
    assert not opened.clear_mark.isVisibleTo(opened) and not opened.result.show_button.isVisibleTo(opened)
    assert list(opened.options.size.names) == ['0']             # nothing bigger than the video is offered


def test_marking_a_part_and_making_it(opened, qtbot, video, ctx):
    before = snapshot(video.parent)
    go(opened, qtbot, 2.0)
    opened.start_here()
    go(opened, qtbot, 4.0)
    opened.end_here()
    assert opened.marked == logic.Part(2.0, 4.0) and opened.clear_mark.isVisibleTo(opened)
    assert opened.strip.part == opened.marked
    opened.press()
    assert opened.working() and opened.make.text() == texts.STOP and not opened.options.isEnabled()
    over(opened, qtbot)
    saved = opened.outcome.paths[0]
    assert saved.name == 'beach.gif' and saved.is_file() and snapshot(video.parent) == before
    assert '160×90' in opened.result.text() and opened.result.show_button.text() == page_texts.SHOW_FILE
    assert opened.make.text() == texts.MAKE_GIF and opened.options.isEnabled() and opened.strip.working is None
    opened.clear()
    assert opened.marked is None and opened.outcome is None and not opened.result.isVisibleTo(opened)


def test_webp_is_offered_and_made(opened, qtbot):
    qtbot.waitUntil(lambda: opened.options.format.buttons[logic.WEBP].isEnabled(), timeout=30000)
    opened.options.format.buttons[logic.WEBP].click()
    assert opened.make.text() == texts.MAKE_WEBP and opened.ctx.settings.section('gifs', logic.DEFAULTS)['format'] == 'webp'
    opened.press()
    over(opened, qtbot)
    assert opened.outcome.paths[0].suffix == '.webp'


def test_the_number_of_stills_is_said_first(opened, qtbot):
    opened.options.mode.buttons[logic.STILLS].click()
    assert opened.make.text() == texts.SAVE_FRAME and opened.note.text() == texts.NOTE_FRAME.format(width=160, height=90)
    opened.options.which.buttons[logic.EVERY].click()
    opened.options.every.setValue(1)
    assert opened.make.text() == texts.SAVE_STILLS.format(count=6) and len(opened.strip.marks) == 6
    assert opened.note.text() == texts.NOTE_STILLS.format(count=6, what=texts.THE_VIDEO)
    opened.press()
    over(opened, qtbot)
    assert len(opened.outcome.paths) == 6 and all(path.is_file() for path in opened.outcome.paths)
    assert opened.result.show_button.text() == page_texts.OPEN_FOLDER and '6' in opened.result.text()


def test_the_frame_shown_now(opened, qtbot):
    opened.options.mode.buttons[logic.STILLS].click()
    go(opened, qtbot, 3.2)
    opened.press()
    over(opened, qtbot)
    assert [path.name for path in opened.outcome.paths] == ['beach, 0m03.20s.png']


def test_a_contact_sheet(opened, qtbot):
    opened.options.mode.buttons[logic.SHEET].click()
    opened.options.across.setValue(3)
    opened.options.down.setValue(2)
    assert opened.make.text() == texts.MAKE_SHEET and len(opened.strip.marks) == 6
    opened.press()
    over(opened, qtbot)
    assert opened.outcome.paths[0].name == 'beach, contact sheet.png'


def test_stop_leaves_nothing(opened, qtbot, ctx):
    opened.options.mode.buttons[logic.STILLS].click()
    opened.options.which.buttons[logic.EVERY].click()
    opened.options.every.setValue(1)
    opened.press()
    opened.press()                  # Stop
    over(opened, qtbot)
    assert opened.outcome.said == texts.STOPPED and not opened.outcome.paths
    assert files_in(ctx.guard().root) == []


def test_another_video_is_not_opened_while_one_is_made(opened, video):
    opened.press()
    said = opened.accept_files([video])
    assert said and texts.TITLE in said
    opened.press()


def test_what_cannot_be_made_is_said_before(opened):
    opened.options.limit.setText('a little')
    assert not opened.make.isEnabled() and opened.note.text() == texts.LIMIT_WRONG
    assert opened.options.limit.property('error')
    opened.options.limit.setText('2')
    assert opened.make.isEnabled() and not opened.options.limit.property('error')
    opened.marked = logic.Part(0.0, 0.02)
    opened._changed()
    assert not opened.make.isEnabled() and opened.note.text() == texts.TOO_SHORT


def test_a_part_too_long_for_an_animation(page, qtbot, tmp_path):
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=64x36:r=1:d=700', '-c:v', 'libx264', '-preset', 'ultrafast', tmp_path / 'long.mp4')
    page.accept_files([tmp_path / 'long.mp4'])
    qtbot.waitUntil(lambda: page.clip is not None, timeout=30000)
    page.marked = logic.Part(0.0, 700.0)
    page._changed()
    assert not page.make.isEnabled() and '2:00' in page.note.text()
    page.options.mode.buttons[logic.STILLS].click()
    page.options.which.buttons[logic.EVERY].click()
    page.options.every.setValue(1)
    assert not page.make.isEnabled() and '700' in page.note.text() and '500' in page.note.text()


def test_a_fit_that_cannot_look_right_is_said_on_the_page(page, qtbot, tmp_path, ctx):
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=25:d=3,noise=alls=80:allf=t', '-c:v', 'libx264', '-preset', 'ultrafast',
           tmp_path / 'grain.mp4')
    page.accept_files([tmp_path / 'grain.mp4'])
    qtbot.waitUntil(lambda: page.clip is not None, timeout=30000)
    page.options.limit.setText('0.05')
    page.press()
    over(page, qtbot)
    assert page.outcome.wrong and '50 KB' in page.outcome.said and page.result.words.property('role') == 'warning'
    assert files_in(ctx.guard().root) == []


@pytest.mark.parametrize('kind', ['broken', 'sound', 'nothing'])
def test_what_cannot_be_opened_is_said_in_everyday_words(page, qtbot, tmp_path, kind):
    path = tmp_path / ('song.m4a' if kind == 'sound' else 'broken.mp4')
    if kind == 'sound':
        ffmpeg('-f', 'lavfi', '-i', 'sine=d=1', '-c:a', 'aac', path)
    elif kind == 'broken':
        path.write_bytes(b'this is not a video' * 100)
    else:
        path = tmp_path / 'empty folder'
        path.mkdir()
    page.accept_files([path])
    qtbot.waitUntil(lambda: page.empty_problem.text() != '', timeout=30000)
    said = page.empty_problem.text()
    assert page.clip is None and page.stack.currentIndex() == 0 and said.endswith('.') and 'Error(' not in said
    if kind == 'sound':
        assert said == texts.SOUND_ONLY.format(name='song.m4a')


def test_the_one_open_stays_when_the_next_is_broken(opened, qtbot, tmp_path):
    (tmp_path / 'broken.mp4').write_bytes(b'nothing to see' * 100)
    said = []
    opened.ctx.bus.message.connect(said.append)
    opened.accept_files([tmp_path / 'broken.mp4'])
    qtbot.waitUntil(lambda: bool(said), timeout=30000)
    assert opened.clip.path.name == 'beach.mp4' and opened.stack.currentIndex() == 1


def test_a_very_long_name(page, qtbot, tmp_path):
    path = make_clip(tmp_path / ('A very long name for a video ' * 5 + 'end.mp4'), seconds=1)
    page.accept_files([path])
    qtbot.waitUntil(lambda: page.clip is not None, timeout=30000)
    assert '…' in page.name.text() and page.name.toolTip() == path.name
    assert page.name.fontMetrics().horizontalAdvance(page.name.text()) <= page_module.LEFT


def test_choices_are_remembered(qtbot, ctx, opened):
    opened.options.mode.buttons[logic.SHEET].click()
    opened.options.down.setValue(7)
    again = page_module.GifsPage(ctx)
    qtbot.addWidget(again)
    assert again.choice['mode'] == logic.SHEET and again.choice['down'] == 7
    again.shutdown()


def test_the_strip_is_dragged(opened, qtbot):
    strip = opened.strip
    opened._edge_moved('end', 3.0, False)
    assert opened.marked == logic.Part(0.0, 3.0)
    opened._edge_moved('start', 1.0, False)
    assert opened.marked == logic.Part(1.0, 3.0) and strip.part == opened.marked
    assert strip.seconds_at(strip.x_of(2.0)) == pytest.approx(2.0)


def test_a_job_that_is_over_at_once_is_heard(page, qtbot, tmp_path, monkeypatch):
    """An empty folder is read before the page has gone on: its answer must not be missed."""
    start = Job.start
    monkeypatch.setattr(Job, 'start', lambda job: (start(job), job.thread.join(10)))
    (tmp_path / 'empty folder').mkdir()
    page.accept_files([tmp_path / 'empty folder'])
    qtbot.waitUntil(lambda: page.empty_problem.text() != '', timeout=5000)
    assert page.empty_words.text() == texts.DROP_HERE and page.empty_problem.isVisible()
    page.accept_files([tmp_path / 'empty folder'])
    assert not page.empty_problem.isVisible()               # about the file before: gone while the next one opens


def test_every_note_is_shown(opened):
    opened.outcome = page_module.Outcome('Saved.', ('one', 'two', 'three'))
    opened._refresh()
    assert opened.result.text().split('\n') == ['Saved.', 'one', 'two', 'three']
