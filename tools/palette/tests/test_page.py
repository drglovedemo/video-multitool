"""The page: opening, the number of colours, copying and saving."""
import pytest
from PySide6.QtGui import QGuiApplication

from core import safety
from tools.palette import texts
from tools.palette.tests.scenes import COLOURS, bands
from tools.palette.ui import DEFAULTS, PalettePage, usable


@pytest.fixture
def page(qtbot, ctx):
    made = PalettePage(ctx)
    qtbot.addWidget(made)
    made.resize(1000, 700)
    made.show()
    yield made
    made.shutdown()


def settle(qtbot, page):
    qtbot.waitUntil(lambda: not page.reading() and not page.saving(), timeout=30_000)


def open_(qtbot, page, path):
    assert page.accept_files([path]) is None
    settle(qtbot, page)


def test_before_a_file_there_is_nothing_to_save(page):
    assert page.stage.words.text() == texts.DROP and not page.main.isEnabled()
    assert page.swatches.isHidden() and page.moment_row.isHidden() and page.copy_all_button.isHidden()
    page.save()
    assert page.job is None


def test_a_picture_gives_swatches(qtbot, tmp_path, page):
    open_(qtbot, page, bands(tmp_path, 'poster.png'))
    shown = page.swatches.shown_ones()
    assert len(shown) == DEFAULTS['count'] and shown[0].colour.rgb == COLOURS[0]
    assert page.state.words.text() == 'poster.png' and page.main.isEnabled() and page.moment_row.isHidden()
    page.count.setValue(3)
    settle(qtbot, page)
    assert len(page.swatches.shown_ones()) == 3 and page.ctx.settings.section('palette', DEFAULTS)['count'] == 3


def test_of_several_files_the_first_is_opened_and_it_is_said(qtbot, tmp_path, page):
    said = []
    page.ctx.bus.message.connect(said.append)
    first, second = bands(tmp_path, 'a.png'), bands(tmp_path, 'b.png')
    open_(qtbot, page, first)
    assert not said
    assert page.accept_files([first, second]) is None
    settle(qtbot, page)
    page.count.setValue(3)                              # (read again, but nothing new to say)
    settle(qtbot, page)
    assert said == [texts.ONE_AT_A_TIME] and page.source.path.name == 'a.png'


def test_a_click_copies_the_code(qtbot, tmp_path, page):
    open_(qtbot, page, bands(tmp_path, 'poster.png'))
    swatch = page.swatches.shown_ones()[0]
    swatch.click()
    assert QGuiApplication.clipboard().text() == '#1c3454'
    assert page.state.words.text() == texts.COPIED.format(code='#1c3454')
    page.copy_all()
    assert QGuiApplication.clipboard().text().split('\n') == [colour.code for colour in page.colours]


def test_saving(qtbot, tmp_path, page):
    open_(qtbot, page, bands(tmp_path, 'poster.png'))
    page.formats.set_value('txt')
    page.save()
    settle(qtbot, page)
    assert page.saved.parent == safety.output_folder() / 'Palettes' and page.saved.suffix == '.txt'
    assert page.state.words.text() == texts.SAVED.format(name=page.saved.name) and not page.state.show_button.isHidden()


def test_a_bad_file_keeps_the_last_picture_and_says_why(qtbot, tmp_path, page):
    open_(qtbot, page, bands(tmp_path, 'poster.png'))
    (tmp_path / 'bad.jpg').write_bytes(b'nope')
    open_(qtbot, page, tmp_path / 'bad.jpg')
    assert page.problem == texts.NOT_READABLE.format(name='bad.jpg')
    assert page.source.path.name == 'poster.png' and page.colours and page.main.isEnabled()


def test_a_see_through_picture(qtbot, tmp_path, page):
    from PIL import Image
    Image.new('RGBA', (10, 10), (0, 0, 0, 0)).save(tmp_path / 'clear.png')
    open_(qtbot, page, tmp_path / 'clear.png')
    assert page.state.words.text() == texts.NOTHING_SEEN.format(name='clear.png') and not page.main.isEnabled()


def test_the_moment_of_a_video(qtbot, tmp_path, page):
    from conftest import make_clip
    open_(qtbot, page, make_clip(tmp_path / 'clip.mp4', seconds=3, sound=False))
    assert not page.moment_row.isHidden() and page.clock.text().endswith('0:03')
    first = page.source.seconds
    page.slider.setValue(800)
    assert not page.main.isEnabled()                        # the colours on show are of another moment
    qtbot.waitUntil(lambda: page.source.seconds != first, timeout=30_000)
    settle(qtbot, page)
    assert page.source.seconds == pytest.approx(2.4, abs=0.01) and page.main.isEnabled()


def test_a_video_that_was_moved_away_is_not_called_unreadable(qtbot, tmp_path, page):
    from conftest import make_clip
    clip = make_clip(tmp_path / 'clip.mp4', seconds=3, sound=False)
    open_(qtbot, page, clip)
    clip.rename(tmp_path / 'elsewhere.mp4')
    page.slider.setValue(800)
    qtbot.waitUntil(lambda: bool(page.problem), timeout=30_000)
    assert page.state.words.text().startswith('clip.mp4 is no longer where it was')


def test_busy_while_saving(qtbot, tmp_path, page):
    open_(qtbot, page, bands(tmp_path, 'poster.png'))
    page.unanswered = True
    assert page.accept_files([tmp_path / 'poster.png'])
    page.unanswered = False


@pytest.mark.parametrize('saved', [{'count': 1}, {'count': 99}, {'count': '6'}, {'format': 'bmp'}])
def test_odd_settings_fall_back_to_the_standard(saved):
    assert usable(saved) == DEFAULTS
