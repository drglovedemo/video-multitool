"""The volume's line, the equalizer's own settings and its room, the sound output, a song's cover, and File info."""
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication, QImage

from conftest import ffmpeg
from core import motion
from core.playback.outputs import Output
from tools.player import fileinfo, logic, texts

from .helpers import add, film, new_page, page, ready, videos  # noqa: F401

pytestmark = pytest.mark.gui
CTRL = Qt.KeyboardModifier.ControlModifier
BASS = [float(gain) for gain in logic.PRESETS['bass']]


# ----- the volume -----

def test_a_click_on_the_volume_goes_straight_there(page, qtbot, videos):            # noqa: F811
    add(page, qtbot, videos[:1])
    line = page.volume.slider
    for part, percent in ((0.5, 50), (0.0, 0), (1.0, 100), (0.25, 21)):
        for height in (3, line.height() - 3):                   # also well above and below the thin line
            qtbot.mouseClick(line, Qt.MouseButton.LeftButton, pos=QPoint(round(part * (line.width() - 1)), height))
            assert page.session.volume == pytest.approx(percent, abs=3)
    qtbot.mousePress(line, Qt.MouseButton.LeftButton, pos=QPoint(20, 10))
    qtbot.mouseMove(line, QPoint(60, 10))
    dragged = page.session.volume
    qtbot.mouseRelease(line, Qt.MouseButton.LeftButton, pos=QPoint(60, 10))
    assert dragged == pytest.approx(81, abs=4) == page.session.volume and line.height() >= 28
    page.activateWindow()
    line.setFocus()
    qtbot.keyClick(line, Qt.Key.Key_Left)
    assert page.session.volume == dragged - 1
    page.session.set_muted(True)
    qtbot.mouseClick(line, Qt.MouseButton.LeftButton, pos=QPoint(40, 10))
    assert not page.session.muted


# ----- the equalizer -----

def test_a_slider_or_a_preset_switches_the_equalizer_on(page):            # noqa: F811
    session, panel = page.session, page.equalizer
    for act in (lambda: panel.bands[3].setValue(4), *(lambda number=number: panel.preset.menu.actions()[number].trigger() for number in (2, 0))):
        session.set_equalizer(False)
        assert not panel.switch.isChecked()
        act()
        assert session.equalizing and panel.switch.isChecked()


def test_the_line_about_the_boost_is_there_only_without_room(page):            # noqa: F811
    session, note = page.session, page.equalizer.note
    session.set_volume(100)
    session.set_equalizer(True, BASS)
    assert note.text() == texts.BOOST_LOWERS.format(count=session.lowered) and 3 <= session.lowered <= 5
    session.set_volume(50)
    assert note.text() == '' and session.lowered == 0
    session.set_volume(100)
    session.set_equalizer(False)
    assert note.text() == ''
    session.set_equalizer(True, [-6.0] * 10)
    assert note.text() == ''


def test_own_settings_get_another_name(page, qtbot):            # noqa: F811
    said, session, panel = [], page.session, page.equalizer
    page.ctx.bus.message.connect(said.append)
    session.set_equalizer(True, [1.0] * 10)
    session.keep_preset('Kitchen')
    session.set_equalizer(True, [2.0] * 10)
    session.keep_preset('Car')
    session.set_equalizer(True, [1.0] * 10)
    assert panel.rename.isVisible() and panel.rename.text() == texts.RENAME_PRESET.format(name='Kitchen')
    panel.rename.trigger()
    assert panel.name.text() == 'Kitchen'
    for taken in ('car', texts.PRESETS['bass']):
        panel.name.setText(taken)
        panel._keep()
        assert list(session.own) == ['Kitchen', 'Car'] and not panel.keep.isHidden() and said[-1] == texts.PRESET_TAKEN.format(name=taken)
    panel.name.setText('KITCHEN 2')
    panel._keep()
    assert list(session.own) == ['KITCHEN 2', 'Car'] and session.own['KITCHEN 2'] == [1.0] * 10 and panel.keep.isHidden()
    assert panel.preset.text() == 'KITCHEN 2'
    panel.rename.trigger()
    panel.name.setText('Kitchen 2')                             # only other capitals
    panel._keep()
    assert list(session.own) == ['Kitchen 2', 'Car']
    session.set_equalizer(True, BASS)
    assert not panel.rename.isVisible()
    panel.ask_name()                                            # a new one again, not the one renamed before
    panel.name.setText('Third')
    panel._keep()
    assert list(session.own) == ['Kitchen 2', 'Car', 'Third']


# ----- the output -----

DESK, HEAD = Output('d', 'Desk & speakers', None), Output('h', 'Headphones', None)


def plugged(page, *there):              # noqa: F811
    page.session.outputs._answered(list(there))


def test_the_output_is_chosen_by_name(new_page, qtbot, videos, monkeypatch):            # noqa: F811
    page, said = new_page(), []
    page.ctx.bus.message.connect(said.append)
    monkeypatch.setattr(page.player, '_use_output', lambda: None)
    assert not page.sound.isEnabled()
    add(page, qtbot, videos[:1])
    assert not page.sound.isEnabled() and page.sound.toolTip() == texts.ONE_SOUND
    plugged(page, DESK, HEAD)
    assert page.sound.isEnabled()
    menu = next(action.menu() for action in page.sound.menu.actions() if action.menu())
    assert menu.title() == texts.OUTPUT and [action.text() for action in menu.actions()] == [texts.OUTPUT_OWN, 'Desk && speakers', 'Headphones']
    menu.actions()[2].trigger()
    assert page.session.outputs.used == HEAD and page.ctx.settings.section('player')['output'] == ['h', 'Headphones']
    assert [action.isChecked() for action in page.sound.places.actions()] == [False, False, True]
    plugged(page, DESK)
    assert said[-1] == texts.OUTPUT_AWAY.format(name='Headphones') and page.session.outputs.used is None
    assert page.sound.places.actions()[-1].text() == texts.OUTPUT_MISSING.format(name='Headphones')
    count = len(said)
    plugged(page, DESK, HEAD)
    assert page.session.outputs.used == HEAD and len(said) == count
    page.shutdown()
    again = new_page()
    assert (again.session.outputs.key, again.session.outputs.name) == ('h', 'Headphones')
    ready(again, qtbot)
    plugged(again, DESK, HEAD)
    again.sound.places.actions()[0].trigger()
    assert again.session.outputs.used is None and again.ctx.settings.section('player')['output'] == []


@pytest.mark.parametrize('saved', [None, 'x', ['a'], [1, 2], ['', '']])
def test_an_output_somebody_wrote_into_the_settings(new_page, ctx, saved):            # noqa: F811
    ctx.settings.update_section('player', output=saved)
    assert new_page().session.outputs.key == ''


# ----- covers -----

@pytest.fixture
def songs(tmp_path):
    made = []
    for name, colour in (('a', 'red'), ('b', 'blue'), ('c', None)):
        cover = ('-f', 'lavfi', '-i', f'color={colour}:s=200x200', '-map', 0, '-map', 1, '-frames:v', 1, '-c:v', 'mjpeg', '-disposition:v', 'attached_pic') if colour else ()
        ffmpeg('-f', 'lavfi', '-i', 'sine=440:d=2', *cover, '-c:a', 'libmp3lame', tmp_path / f'{name}.mp3')
        made.append(tmp_path / f'{name}.mp3')
    return made


def middle(page) -> tuple:              # noqa: F811
    colour = page.picture.grab().toImage().pixelColor(page.picture.rect().center())
    return colour.red(), colour.blue()


def test_a_cover_goes_softly_over_into_the_next(page, qtbot, songs, videos, monkeypatch):            # noqa: F811
    monkeypatch.setenv(motion.ENV, 'on')
    add(page, qtbot, [*songs, videos[1]])
    session, picture = page.session, page.picture
    picture._cover_waits.setInterval(20000)                     # however busy the computer is
    qtbot.waitUntil(lambda: session.cover is not None and motion.at_rest(), timeout=10000)
    assert middle(page)[0] > 200 > 60 > middle(page)[1]
    emptied = []
    picture.session.changed.connect(lambda: emptied.append(picture._cover[0] is None))
    session.go(1)
    qtbot.waitUntil(lambda: picture._cover_before[0] is not None and 0.2 < picture._cover_part < 0.9, timeout=10000)
    red, blue = middle(page)
    assert red > 20 and blue > 20                               # both at once
    qtbot.waitUntil(motion.at_rest, timeout=5000)
    assert middle(page)[1] > 200 and picture._cover_before[0] is None and not any(emptied) and picture.hint.text() == ''
    session.go(1)                                               # a song without one
    qtbot.waitUntil(lambda: picture._cover[0] is None and motion.at_rest() and picture.hint.text() == texts.ONLY_SOUND, timeout=10000)
    session.go(-1)
    qtbot.waitUntil(lambda: picture._cover[0] is not None and motion.at_rest(), timeout=10000)
    session.open(session.queue.entries[3])                      # a video
    qtbot.waitUntil(lambda: picture._cover[0] is None and motion.at_rest(), timeout=10000)


def test_a_song_that_opens_slowly_is_not_written_across_the_cover(page, qtbot, songs, monkeypatch):            # noqa: F811
    add(page, qtbot, songs[:2])
    picture = page.picture
    qtbot.waitUntil(lambda: picture._cover[0] is not None, timeout=10000)
    monkeypatch.setattr(page.session.loader, 'open', lambda _entry: None)       # it never answers
    page.session.go(1)
    assert picture._slow.isActive() and picture._cover_waits.isActive()
    picture._slow.stop()
    picture._say_opening()
    assert picture.hint.text() == '' and picture._cover[0] is not None
    picture._cover_waits.stop()
    picture._cover_leaves()
    assert picture.hint.text() == texts.OPENING and picture._cover[0] is None


def test_a_cover_that_cannot_be_read_leaves_the_words(page, qtbot, songs, monkeypatch):            # noqa: F811
    monkeypatch.setattr('tools.player.loader.cover_of', lambda *_: None)
    add(page, qtbot, songs[:1])
    qtbot.waitUntil(lambda: page.picture.hint.text() == texts.ONLY_SOUND, timeout=10000)
    page.session._covered(page.session.current, QImage(4, 4, QImage.Format.Format_RGB32))
    assert page.picture.hint.text() == '' and page.picture._cover[0] is not None
    page.session.clear()
    assert page.picture._cover[0] is None


# ----- File info -----

def shown_info(page, qtbot):            # noqa: F811
    from core.details import DetailsDialog
    from PySide6.QtWidgets import QApplication
    qtbot.waitUntil(lambda: any(isinstance(window, DetailsDialog) and window.isVisible() for window in QApplication.topLevelWidgets()), timeout=10000)
    return next(window for window in QApplication.topLevelWidgets() if isinstance(window, DetailsDialog) and window.isVisible())


def test_file_info_of_the_open_file_and_copying_it(page, qtbot, film):            # noqa: F811
    add(page, qtbot, [film])
    page.activateWindow()
    qtbot.keyClick(page, 'i', CTRL)
    window = shown_info(page, qtbot)
    said = window.body.toPlainText().splitlines()
    assert window.summary.text() == 'film.mkv'
    assert [line.partition(':')[0] for line in said] == [texts.INFO_TYPE, texts.INFO_VIDEO, texts.INFO_PICTURE, texts.INFO_FPS, 'Sound 1', 'Sound 2',
                                                         texts.LENGTH, texts.INFO_SIZE, texts.INFO_FOLDER]
    assert said[1].startswith('Video: H.264 (AVC)') and said[2:4] == ['Picture size: 160 × 90', 'Frame rate: 30 fps']
    assert said[4].startswith('Sound 1: FLAC') and said[4].endswith('44.1 kHz, mono') and said[6] == 'Length: 0:06' and said[8] == f'Folder: {film.parent}'
    assert 'bit/s' in said[7]
    window.copy_button.click()
    copied = QGuiApplication.clipboard().text()
    assert copied.startswith('film.mkv') and all(line in copied for line in said)
    window.reject()
    QGuiApplication.clipboard().clear()


def test_file_info_of_a_row_that_was_never_read(page, qtbot, videos):            # noqa: F811
    broken = videos[0].with_name('z.mp4')
    broken.write_bytes(b'no video at all')
    add(page, qtbot, [videos[0], videos[2], broken])
    for row, words in ((1, '0:06'), (2, str(broken.parent))):
        page.queue.list.choose(page.session.queue.entries[row:row + 1])
        menu = page.queue.list.open_menu(QPoint(5, 5))
        next(action for action in menu.actions() if action.text() == texts.FILE_INFO).trigger()
        menu.close()
        window = shown_info(page, qtbot)
        assert window.summary.text() == page.session.queue.entries[row].name and words in window.body.toPlainText()
        window.reject()
        qtbot.waitUntil(lambda window=window: not window.isVisible(), timeout=2000)


def test_figures():
    assert [fileinfo._rate({'bit_rate': rate}) for rate in (None, 'N/A', 128_000, 999_900, 5_250_000)] == ['', '', '128 kbit/s', '1 Mbit/s', '5.2 Mbit/s']
    assert fileinfo._rate({'tags': {'BPS': '64000'}}) == '64 kbit/s'
    assert [fileinfo._figure(value) for value in (29.97002997, 30.0, 44.1)] == ['29.97', '30', '44.1']


def test_the_key_leaves_activitys_own_alone(page):            # noqa: F811
    from PySide6.QtWidgets import QListWidget
    other = QListWidget()
    page._focus_moved(None, other)
    assert not page._info_key.isEnabled()
    page._focus_moved(other, page.queue.list)
    assert page._info_key.isEnabled()
    other.deleteLater()
