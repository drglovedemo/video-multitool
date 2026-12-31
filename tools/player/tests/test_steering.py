"""Keys, wheel, signs, search, chapters, the sleep timer and the media keys."""
import sys

import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent, QGuiApplication, QWheelEvent

from conftest import ffmpeg
from core import page_texts
from tools.player import mediakeys, sleep, texts

from .helpers import add, new_page, page, playing, ready, stay, videos  # noqa: F401

CTRL = Qt.KeyboardModifier.ControlModifier


def turn(widget, delta: int):
    spot = QPointF(widget.rect().center())
    event = QWheelEvent(spot, widget.mapToGlobal(spot), QPoint(), QPoint(0, delta), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                        Qt.ScrollPhase.NoScrollPhase, False)
    widget.wheelEvent(event)


def test_a_touchpad_does_not_jump(page):            # noqa: F811
    page.session.set_volume(50)
    for _ in range(7):
        turn(page.picture, 15)
    assert page.session.volume == 50
    turn(page.picture, 15)
    assert page.session.volume == 55
    turn(page.picture, -120)
    assert page.session.volume == 50
    turn(page.picture, 240)
    assert page.session.volume == 60


def test_home_end_and_figures(page, qtbot, videos):            # noqa: F811
    add(page, qtbot, videos[2:])
    page.activateWindow()
    for key, seconds in ((Qt.Key.Key_5, 3.0), (Qt.Key.Key_End, 1.0), (Qt.Key.Key_9, 5.4), (Qt.Key.Key_Home, 0.0)):
        qtbot.keyClick(page, key)
        assert page.session.position == pytest.approx(seconds, abs=0.11)


def test_home_goes_through_the_queue_when_that_has_the_keyboard(page, qtbot, videos):            # noqa: F811
    add(page, qtbot, videos)
    page.activateWindow()
    page.session.seek(1.0)
    page.queue.list.setFocus()
    qtbot.keyClick(page.queue.list, Qt.Key.Key_End)
    assert page.queue.list.currentIndex().row() == 2 and page.session.position == pytest.approx(1.0, abs=0.1)


def test_ctrl_o_asks_for_files(page, qtbot, videos, monkeypatch):            # noqa: F811
    monkeypatch.setattr('tools.player.ui.QFileDialog.getOpenFileNames', lambda *_: ([str(videos[0])], ''))
    page.activateWindow()
    qtbot.keyClick(page, Qt.Key.Key_O, CTRL)
    qtbot.waitUntil(lambda: len(page.session.queue) == 1, timeout=10000)
    ready(page, qtbot)


# ----- signs in the other windows -----

def test_a_key_says_what_it_did(page, qtbot, videos):            # noqa: F811
    add(page, qtbot, videos)
    page.toggle_big()
    big, sign = page.big, page.big.sign
    for key, words in ((Qt.Key.Key_Down, 'Volume 95%'), (Qt.Key.Key_M, page_texts.MUTED), (Qt.Key.Key_BracketRight, '1.25×'), (Qt.Key.Key_5, '0:01')):
        qtbot.keyClick(big, key)
        assert sign.isVisible() and sign.text == words
    qtbot.keyClick(big, Qt.Key.Key_Right, CTRL)
    assert sign.text == 'b.mp4'
    ready(page, qtbot)
    qtbot.waitUntil(lambda: not sign.isVisible(), timeout=5000)


@pytest.mark.parametrize('window', ['big', 'small'])
def test_files_can_be_dropped_on_the_other_windows(page, qtbot, videos, window):            # noqa: F811
    add(page, qtbot, videos[:1])
    page.toggle_big() if window == 'big' else page.toggle_small()
    view = getattr(page, window)
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(videos[1])), QUrl('https://example.com/x.mp4')])
    assert view.acceptDrops()
    view.dropEvent(QDropEvent(QPointF(5, 5), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
    qtbot.waitUntil(lambda: len(page.session.queue) == 2, timeout=10000)
    assert view.sign.isVisible()
    ready(page, qtbot)


# ----- search -----

def test_searching_the_queue(page, qtbot, videos):            # noqa: F811
    add(page, qtbot, videos)
    page.activateWindow()
    qtbot.keyClick(page, Qt.Key.Key_F, CTRL)
    panel = page.queue
    assert panel.find.isVisible() and panel.find.hasFocus()
    qtbot.keyClicks(panel.find, 'C')
    assert [entry.name for entry in panel.list.entries.shown] == ['c.mp4'] and not panel.list.dragEnabled() and page.sound.isVisible()
    qtbot.keyClick(panel.find, Qt.Key.Key_Return)
    playing(page, qtbot, 'c.mp4')
    page.session.pause()
    panel.list.choose(panel.list.entries.shown)
    page.remove_chosen()
    assert [entry.name for entry in page.session.queue.entries] == ['a.mp4', 'b.mp4'] and panel.order.text() == texts.NOT_FOUND
    qtbot.keyClick(panel.find, Qt.Key.Key_Escape)
    assert panel.find.isHidden() and len(panel.list.entries.shown) == 2 and panel.list.dragEnabled()
    panel.open_find()
    page.setFocus()
    assert panel.find.isHidden()                            # left empty
    panel.open_find()
    panel.find.setText('a')
    page.session.clear()
    page.session.undo()
    assert panel.find.isHidden() and len(panel.list.entries.shown) == 2


# ----- chapters -----

@pytest.fixture
def chapters(tmp_path):
    lines = ';FFMETADATA1\n' + ''.join(f'[CHAPTER]\nTIMEBASE=1/1\nSTART={start}\nEND={start + 4}\n{name}' for start, name in
                                       ((0, 'title=Arrival\n'), (4, 'title=R&B\n'), (8, '')))
    (tmp_path / 'chapters.txt').write_text(lines)
    ffmpeg('-f', 'lavfi', '-i', 'color=gray:s=160x90:r=10:d=12', '-i', tmp_path / 'chapters.txt', '-map_metadata', 1, '-map', 0, '-c:v', 'libx264',
           '-preset', 'ultrafast', tmp_path / 'film.mkv')
    return tmp_path / 'film.mkv'


def test_chapters_are_known_and_gone_to(page, qtbot, chapters):            # noqa: F811
    add(page, qtbot, [chapters])
    session = page.session
    assert [start for start, _name in session.chapters] == [0, 4, 8]
    assert [session.chapter_name(seconds) for seconds in (0, 3.9, 4, 11)] == ['Arrival', 'Arrival', 'R&B', 'Chapter 3']
    for way, seconds in ((1, 4), (1, 8), (1, 8), (-1, 4), (-1, 0), (-1, 0)):
        session.go_chapter(way)
        assert session.position == pytest.approx(seconds, abs=0.11)
    menu = page.picture.open_menu(QPoint(0, 0))
    lines = next(action.menu() for action in menu.actions() if action.text() == texts.CHAPTERS).actions()
    assert [line.text() for line in lines] == ['0:00  Arrival', '0:04  R&&B', '0:08  Chapter 3'] and lines[0].isChecked()
    lines[2].trigger()
    assert session.position == pytest.approx(8, abs=0.11)
    menu.close()


# ----- copying the picture -----

def test_the_picture_is_copied_whole(page, qtbot, videos):            # noqa: F811
    add(page, qtbot, videos[:1])
    page.activateWindow()
    qtbot.keyClick(page, Qt.Key.Key_C, CTRL)
    qtbot.waitUntil(lambda: not QGuiApplication.clipboard().image().isNull(), timeout=10000)
    video, picture = page.session.clip.video, QGuiApplication.clipboard().image()
    assert (picture.width(), picture.height()) == (video.width, video.height)
    QGuiApplication.clipboard().clear()


# ----- the sleep timer -----

def test_the_sleep_timer_gets_softer_and_stops(qtbot):
    now, heard, over = [0.0], [], []
    timer = sleep.Sleep(clock=lambda: now[0])
    timer.softer.connect(lambda: heard.append(round(timer.factor, 2)))
    timer.over.connect(lambda: over.append(timer.factor))
    timer.choose(15)
    now[0] = 14 * 60
    timer.tick()
    assert heard == [] and timer.minutes == 1
    now[0] = 15 * 60 - 10
    timer.tick()
    assert heard == [0.5] and not over
    now[0] = 15 * 60
    timer.tick()
    assert over == [0.5] and timer.choice is None and timer.factor == 1         # it paused while it was still soft


def test_stopping_after_this_file(page, qtbot, videos):            # noqa: F811
    add(page, qtbot, videos[:2])
    page.queue.sleeps[sleep.FILE].trigger()
    assert page.queue.order.text() == texts.STOPS_AFTER
    page.session.seek(1.5)
    page.session.toggle()
    qtbot.waitUntil(lambda: page.player.position > 1.8 and not page.player.playing, timeout=10000)
    stay(qtbot)
    assert page.session.current.name == 'a.mp4' and page.session.sleep.choice is None


def test_the_sleep_timer_leaves_the_slider_alone(page, monkeypatch):            # noqa: F811
    sent = []
    monkeypatch.setattr(page.player, 'set_volume', lambda volume, fade: sent.append((volume, fade)))
    page.session.set_volume(100)
    page.session.sleep._fade(0.25)
    assert sent[-1] == (1, 0.25) and page.session.volume == 100         # apart: it leaves the equalizer no room
    page.session.sleep.choose(None)
    assert sent[-1] == (1, 1)


# ----- media keys -----

class Keyboard:
    """Stands in for Windows: no test touches the real keys."""

    def __init__(self, others=()):
        self.others, self.held = others, set()

    def take(self, number, _key):
        if number in self.others:
            return 1409
        self.held.add(number)
        return 0

    def give_back(self, number):
        self.held.discard(number)


def test_hidden_runs_never_take_the_real_keys(page):            # noqa: F811
    assert not mediakeys.available() and not page.session.has_media_keys and not page.queue.media_keys.isVisible()


def test_media_keys_are_held_only_while_needed(page, qtbot, videos):            # noqa: F811
    session, keyboard, log = page.session, Keyboard({mediakeys.NEXT}), []
    session._held.keys, session._held._log = keyboard, log.append
    assert keyboard.held == set()                           # nothing is open
    add(page, qtbot, videos)
    assert keyboard.held == {mediakeys.PLAY, mediakeys.PREVIOUS} and '1409' in log[0]      # another program has Next: left to it
    session._held.pressed(mediakeys.PLAY)
    playing(page, qtbot)
    page.hide()                                             # another page: it pauses there
    assert keyboard.held == set()
    page.show()
    assert mediakeys.PLAY in keyboard.held
    session.set_media_keys(False)
    assert keyboard.held == set()
    session.set_media_keys(True)
    page.ctx.settings.update_section('player', media_keys=False)            # as the app's Settings do it
    assert keyboard.held == set() and not page.queue.media_keys.isChecked()
    session.save()
    assert page.ctx.settings.section('player')['media_keys'] is False
    page.ctx.settings.update_section('player', media_keys=True)
    assert mediakeys.PLAY in keyboard.held
    page.shutdown()
    assert keyboard.held == set()




@pytest.mark.skipif(sys.platform != 'win32', reason='Windows only')
def test_windows_message_reaches_the_player(qtbot):
    """The message Windows sends for a key that is held, sent by the test to itself: no key is taken and none is pressed."""
    import ctypes
    done = []
    held = mediakeys.MediaKeys({mediakeys.PLAY: lambda: done.append('play'), mediakeys.NEXT: lambda: done.append('next'),
                                mediakeys.PREVIOUS: lambda: done.append('previous')}, print, keys=Keyboard({mediakeys.NEXT}))

    def send(number):
        assert ctypes.windll.user32.PostThreadMessageW(ctypes.windll.kernel32.GetCurrentThreadId(), 0x0312, number, 0)
    held.hold(True)
    send(mediakeys.PLAY)
    qtbot.waitUntil(lambda: done == ['play'], timeout=3000)
    send(mediakeys.NEXT)                                    # not ours
    send(mediakeys.PREVIOUS)
    qtbot.waitUntil(lambda: done == ['play', 'previous'], timeout=3000)
    held.hold(False)
    send(mediakeys.PLAY)
    stay(qtbot, 200)
    assert done == ['play', 'previous']
