"""The page itself, hidden: opening, choosing, dragging the crop, saving, stopping, and what it says."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QImage

from conftest import ffmpeg
from core import jobs, media, moves
from core.errors import FileProblem
from tools.adjust import logic, texts, ui
from tools.adjust.tool import TOOL

from . import helpers
from .helpers import corners

pytestmark = pytest.mark.gui


@pytest.fixture
def clip(tmp_path):
    return helpers.quarters(tmp_path / 'clip.mp4', size=(320, 180), seconds=2)


@pytest.fixture
def made_page(qtbot, ctx):
    pages = []

    def make(path=None):
        page = ui.AdjustPage(ctx)
        qtbot.addWidget(page)
        page.resize(1100, 700)
        page.show()
        pages.append(page)
        if path is not None:
            assert page.accept_files([path]) is None
            qtbot.waitUntil(lambda: page.clip is not None, timeout=20000)
        return page
    yield make
    for page in pages:
        page.shutdown()


def settled(qtbot, page):
    qtbot.waitUntil(lambda: not page.player.busy and not page.view.busy(), timeout=20000)


def seen(page) -> tuple[bytes, tuple[int, int]]:
    """The picture of the result as the widget draws it (without the room around it)."""
    target = page.view.place().toRect().adjusted(1, 1, -1, -1)
    image = page.view.grab(target).toImage().convertToFormat(QImage.Format.Format_RGB888)
    width, height = image.width(), image.height()
    data = bytes(image.constBits())
    line = image.bytesPerLine()
    return b''.join(data[row * line:row * line + width * 3] for row in range(height)), (width, height)


def test_the_page_is_registered():
    assert (TOOL.id, TOOL.order, TOOL.output, TOOL.accepts) == ('adjust', 70, 'Adjusted', ('video',))


def test_empty_at_first_and_says_what_is_wrong_with_a_file(qtbot, tmp_path, made_page):
    page = made_page()
    assert page.stack.currentIndex() == 0
    (tmp_path / 'broken.mp4').write_bytes(b'not a video')
    page.accept_files([tmp_path / 'broken.mp4'])
    qtbot.waitUntil(lambda: page.empty_problem.isVisible(), timeout=20000)
    assert 'broken.mp4' in page.empty_problem.text() and page.stack.currentIndex() == 0
    ffmpeg('-f', 'lavfi', '-i', 'sine=d=1', tmp_path / 'song.m4a')
    page.accept_files([tmp_path / 'song.m4a'])
    qtbot.waitUntil(lambda: page.empty_problem.text() == texts.SOUND_ONLY.format(name='song.m4a'), timeout=20000)


def test_a_very_long_name_keeps_the_columns(qtbot, tmp_path, made_page):
    helpers.quarters(tmp_path / ('a very long name ' * 8 + '.mp4'), seconds=1)
    page = made_page(tmp_path / ('a very long name ' * 8 + '.mp4'))
    assert page.view.width() > 400 and page.name.toolTip().startswith('a very long name')


def test_nothing_to_save_until_something_changes(qtbot, clip, made_page):
    page = made_page(clip.path)
    assert not page.save.isEnabled() and page.result.text() == texts.NOTHING_YET
    assert page.save.toolTip() == texts.NOTHING_YET and not page.has_unsaved()
    page.options.changed.emit('turn', 90)
    assert page.save.isEnabled() and page.has_unsaved()
    assert page.result.text().startswith('Result: 180×320')
    assert texts.COPIED_TURNED in page.result.text() and page.anew.isVisible()
    page.options.changed.emit('turn', 0)
    page.options.changed.emit('sound', 'mute')
    assert texts.COPIED in page.result.text() and page.result.text().startswith('Result: 320×180')


def test_turning_shows_at_once_and_exactly(qtbot, clip, made_page):
    page = made_page(clip.path)
    settled(qtbot, page)
    assert corners(*seen(page)) == ('red', 'lime', 'blue', 'yellow')
    page.options.changed.emit('turn', 90)
    moves.finish(page.view)                     # with motion the old picture still lies over it: what is under that counts
    assert corners(*seen(page)) == ('blue', 'red', 'yellow', 'lime')     # the player's picture, turned by the page
    settled(qtbot, page)
    assert corners(*seen(page)) == ('blue', 'red', 'yellow', 'lime')     # and the exact one from ffmpeg


def test_a_rotated_clip_is_shown_the_right_way(qtbot, clip, tmp_path, made_page):
    ffmpeg('-display_rotation', -90, '-i', clip.path, '-c', 'copy', tmp_path / 'phone.mp4')
    page = made_page(tmp_path / 'phone.mp4')
    wanted = ('blue', 'red', 'yellow', 'lime')
    qtbot.waitUntil(lambda: page.player.frame is not None, timeout=20000)
    live = page.player.frame.toImage()
    assert (live.width(), live.height()) == (180, 320)
    settled(qtbot, page)
    assert corners(*seen(page)) == wanted


def test_the_crop_is_drawn_and_dragged_on_the_picture(qtbot, clip, made_page):
    page = made_page(clip.path)
    page.options.changed.emit('shape', 'free')
    assert page.choices.crop == logic.shaped_crop((320, 180), None) and page.view.editing()
    settled(qtbot, page)
    view = page.view
    target, frame = view.place(), view.frame_rect()
    assert target.contains(frame) and helpers.colour_at(*seen(page), 0.3, 0.3) == 'red'   # the whole picture, framed
    scale = 320 / target.width()
    before = page.choices.crop
    middle = frame.center().toPoint()
    qtbot.mousePress(view, Qt.MouseButton.LeftButton, pos=middle)
    qtbot.mouseMove(view, middle + QPoint(-2000, -2000))
    view.mouseMoveEvent(_move(view, QPointF(middle.x() - 2000, middle.y() - 2000)))
    qtbot.mouseRelease(view, Qt.MouseButton.LeftButton, pos=middle)
    assert (page.choices.crop.x, page.choices.crop.y, page.choices.crop.width) == (0, 0, before.width)
    corner = view.frame_rect().bottomRight()
    qtbot.mousePress(view, Qt.MouseButton.LeftButton, pos=corner.toPoint())
    view.mouseMoveEvent(_move(view, QPointF(target.x() + 100 / scale, target.y() + 60 / scale)))
    qtbot.mouseRelease(view, Qt.MouseButton.LeftButton, pos=corner.toPoint())
    crop = page.choices.crop
    assert (crop.x, crop.y) == (0, 0) and abs(crop.width - 100) <= 2 and abs(crop.height - 60) <= 2
    assert page.place.text().startswith(f'{crop.width}×{crop.height}')


def _move(view, point):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QMouseEvent
    return QMouseEvent(QEvent.Type.MouseMove, point, view.mapToGlobal(point), Qt.MouseButton.NoButton,
                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)


def test_arrow_keys_move_the_frame_and_not_the_video(qtbot, clip, made_page):
    page = made_page(clip.path)
    page.options.changed.emit('shape', '1:1')
    page.view.setFocus()
    start, place = page.choices.crop, page.player.position
    qtbot.keyClick(page.view, Qt.Key.Key_Left)
    assert page.choices.crop.x == start.x - 2 and page.player.position == place
    qtbot.keyClick(page.view, Qt.Key.Key_Left, Qt.KeyboardModifier.ShiftModifier)
    assert page.choices.crop.x == start.x - 18
    qtbot.keyClick(page.view, Qt.Key.Key_Up, Qt.KeyboardModifier.ControlModifier)
    crop = page.choices.crop
    assert crop.width == crop.height == start.width - 2
    page.options.changed.emit('shape', 'off')
    assert page.choices.crop is None and not page.view.editing()


def test_a_turn_keeps_the_crop_on_the_same_things(qtbot, clip, made_page):
    page = made_page(clip.path)
    page.options.changed.emit('shape', '16:9')
    page._cropped(logic.Crop(0, 0, 160, 90))                # the red quarter
    page.options.changed.emit('turn', 90)
    assert page.choices.crop == logic.Crop(90, 0, 90, 160) and page.shape == '9:16'
    page.player.play()
    assert not page.view.editing()
    page.player.pause()
    page.options.changed.emit('shape', 'off')
    page.options.changed.emit('turn', 0)
    page.options.changed.emit('shape', 'free')
    page._cropped(logic.Crop(0, 0, 160, 90))
    page.options.changed.emit('speed', 2.0)
    page.player.play()
    qtbot.waitUntil(lambda: page.player.position > 0.2, timeout=20000)
    assert corners(*seen(page)) == ('red',) * 4             # while playing only what is saved is shown


def test_the_choices_follow_the_video(qtbot, tmp_path, made_page):
    helpers.quarters(tmp_path / 'silent.mp4', size=(1920, 1080), seconds=1, sound=False)
    page = made_page(tmp_path / 'silent.mp4')
    assert list(page.options.size.choices) == ['0', '720', '480', '360']
    assert list(page.options.sound.choices) == ['keep', 'music', 'replace'] and page.options.note.text() == texts.NO_SOUND_HERE
    page.options.changed.emit('size', 720)
    page.options.changed.emit('shape', 'free')
    page._cropped(logic.Crop(0, 0, 640, 400))
    assert page.options.size.value() == '0' and list(page.options.size.choices) == ['0', '360']


def test_sound_choices(qtbot, clip, tmp_path, made_page):
    page = made_page(clip.path)
    page.options.changed.emit('sound', 'volume')
    assert page.options.volume_row.isVisible() and not page.save.isEnabled()
    page.options.volume.setValue(200)
    assert page.choices.volume == 200 and page.options.note.text() == texts.LOUDER_NOTE and page.save.isEnabled()
    page.options.changed.emit('sound', 'level')
    assert page.options.note.text() == texts.LEVEL_NOTE and not page.options.volume_row.isVisible()
    page.options.changed.emit('sound', 'replace')
    assert page.result.text() == texts.CHOOSE_SOUND_FIRST and not page.save.isEnabled()
    assert page.options.choose_sound.isVisible()
    helpers.numbered(tmp_path / 'mute.mp4', seconds=1)
    page.use_sound(tmp_path / 'mute.mp4')
    qtbot.waitUntil(lambda: bool(page.problem), timeout=20000)
    assert page.result.text() == texts.NO_SOUND_IN.format(name='mute.mp4')
    ffmpeg('-f', 'lavfi', '-i', helpers.tone(1), tmp_path / 'new.wav')
    page.use_sound(tmp_path / 'new.wav')
    qtbot.waitUntil(lambda: page.choices.new_sound is not None, timeout=20000)
    assert page.save.isEnabled() and page.options.choose_sound.text() == 'new.wav'
    qtbot.waitUntil(lambda: page.other.clip is not None, timeout=20000)


def test_saving_done(qtbot, clip, ctx, made_page):
    page = made_page(clip.path)
    said = []
    ctx.bus.status.connect(lambda _tool, text: said.append(text))
    page.options.changed.emit('turn', 270)
    page.press()
    assert page.save.text() == texts.STOP and not page.options.isEnabled()
    assert page.accept_files([clip.path])                   # busy: not now
    qtbot.waitUntil(lambda: page.outcome is not None, timeout=60000)
    made = media.read(page.outcome.path)
    assert (made.video.width, made.video.height) == (180, 320) and page.outcome.path.parent.name == 'Adjusted'
    assert page.result.text() == texts.SAVED.format(name='clip.mp4') and page.result.show_button.isVisible()
    assert said[0] == texts.STATUS and said[-1] == '' and not page.has_unsaved()
    page.options.changed.emit('turn', 180)
    assert not page.result.show_button.isVisible() and page.has_unsaved()


def test_stopping_and_failing(qtbot, tmp_path, made_page, monkeypatch):
    helpers.numbered(tmp_path / 'long.mp4', seconds=8)
    page = made_page(tmp_path / 'long.mp4')
    page.options.changed.emit('turn', 180)
    page.press()
    page.press()
    qtbot.waitUntil(lambda: not page.saving(), timeout=60000)
    qtbot.waitUntil(lambda: page.save.text() == texts.SAVE, timeout=5000)
    assert page.outcome is None and not page.problem and page.save.isEnabled()
    def full_drive(*_args, **_more):
        raise FileProblem('There is no room on the drive.')
    monkeypatch.setattr(ui.save, 'save', full_drive)
    page.press()
    qtbot.waitUntil(lambda: bool(page.problem), timeout=60000)
    assert page.result.words.property('role') == 'warning' and page.result.text() == 'There is no room on the drive.'


def test_another_video_starts_fresh(qtbot, clip, tmp_path, made_page, monkeypatch):
    page = made_page(clip.path)
    page.options.changed.emit('turn', 90)
    page.options.changed.emit('speed', 2.0)
    helpers.numbered(tmp_path / 'other.mp4', seconds=1)
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: False)
    said = []
    page.ctx.bus.message.connect(said.append)
    assert page.accept_files([tmp_path / 'other.mp4']) is None and not page.can_close()
    qtbot.waitUntil(lambda: said == [texts.OTHER_KEPT], timeout=20000)
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: True)
    assert page.accept_files([tmp_path / 'other.mp4']) is None
    qtbot.waitUntil(lambda: page.clip.path.name == 'other.mp4', timeout=20000)
    assert page.choices == logic.Choices() and page.shape == 'off'
    assert page.player._rate == 1.0                     # the preview of the next video is not sped up


def test_a_choice_made_while_the_sound_is_read_stays(qtbot, clip, tmp_path, made_page):
    page = made_page(clip.path)
    ffmpeg('-f', 'lavfi', '-i', helpers.tone(1), tmp_path / 'new.wav')
    page.options.changed.emit('sound', 'replace')
    page.use_sound(tmp_path / 'new.wav')
    page.options.changed.emit('sound', 'mute')
    qtbot.waitUntil(lambda: not page.sound_job.active, timeout=20000)
    qtbot.waitUntil(lambda: page.choices.new_sound is not None, timeout=5000)
    assert page.choices.sound == 'mute' and page.other.clip is None


def test_a_job_that_ends_at_once_is_heard(tmp_path, made_page, monkeypatch):
    page = made_page(None)
    monkeypatch.setattr(jobs.Job, 'start', lambda job: job._run())      # over before start() returns
    page.accept_files([tmp_path / 'nothing here'])
    assert page.empty_words.text() == texts.DROP_HERE and page.empty_problem.text()

