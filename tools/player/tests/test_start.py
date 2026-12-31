"""The app is started with a file: it is the first thing the Player opens, and the engine is made ready early."""
import pytest

from app import single
from app.window import MainWindow
from core import settings
from core.playback import Player
from core.playback import player as engine

from .helpers import add, new_page, page, playing, ready, videos  # noqa: F401


@pytest.fixture
def opened(monkeypatch):
    """Every file the engine opens, in order."""
    names, real = [], Player.open
    monkeypatch.setattr(Player, 'open', lambda self, clip: names.append(clip.path.name) or real(self, clip))
    return names


@pytest.fixture
def last_time(new_page, qtbot, videos):            # noqa: F811
    """The app was closed with a.mp4 in the queue."""
    page = new_page()               # noqa: F811
    add(page, qtbot, videos[:1])
    ready(page, qtbot)
    page.hide()
    page.shutdown()                 # as the app does when it closes: everything is written then


@pytest.fixture
def start(qtbot):
    """As ``app.main`` does it, up to where the window is shown."""
    windows = []

    def begin(*files, queue=False):
        window = MainWindow(lazy=True, files=files, queue=queue)
        qtbot.addWidget(window)
        windows.append(window)
        window.warm_up()
        window.incoming = single.Incoming(held=True)
        window.incoming._queue_timer.setInterval(0)
        window.incoming.ready.connect(window.open_paths)
        window.incoming.queued.connect(window.queue_paths)
        window.incoming.add(files, queue=queue)
        window.incoming.release()
        window.open_before_shown()
        assert not window.isVisible(), 'nothing shows it before its time'
        window.show()
        return window, window.tool_widgets['player'].session
    yield begin
    for window in windows:
        window.close()


def test_the_file_of_the_last_time_does_not_come_first(last_time, opened, start, qtbot, videos):            # noqa: F811
    del opened[:]
    _window, session = start(str(videos[1]))
    qtbot.waitUntil(lambda: session.player.playing and session.player.position > 0, timeout=20000)
    assert opened == ['b.mp4'] and [entry.name for entry in session.queue.entries] == ['a.mp4', 'b.mp4']


def test_a_file_that_should_stand_ready_does_not_play(last_time, opened, start, qtbot, videos):            # noqa: F811
    settings.current().set(settings.PLAY_OPENED, False)
    del opened[:]
    _window, session = start(str(videos[1]))
    qtbot.waitUntil(lambda: session.player.frame is not None, timeout=20000)
    qtbot.wait(200)
    assert opened == ['b.mp4'] and not session.player.playing and session.player.position == 0


def test_when_nothing_can_be_opened_the_last_file_is_there(last_time, opened, start, qtbot, tmp_path):
    (tmp_path / 'text.mp3.txt').write_text('no video')
    del opened[:]
    window, session = start(str(tmp_path / 'text.mp3.txt'))
    window.show_tool('player')
    qtbot.waitUntil(lambda: session.clip is not None, timeout=20000)
    assert opened == ['a.mp4'] and not session.playing


def test_files_that_never_come_are_not_waited_for_for_ever(last_time, new_page, qtbot, monkeypatch):            # noqa: F811
    page = new_page(show=False)               # noqa: F811
    page.session._expecting.setInterval(200)
    page.expect_files()
    page.show()
    assert page.session.clip is None and not page.session.opening and page.opening_first() == 'reading'
    qtbot.waitUntil(lambda: page.session.clip is not None, timeout=20000)


def test_queued_at_the_start_the_last_file_stays_the_open_one(last_time, opened, start, qtbot, videos):            # noqa: F811
    del opened[:]
    window, session = start(str(videos[1]), str(videos[2]), queue=True)
    qtbot.waitUntil(lambda: len(session.queue) == 3 and session.clip is not None, timeout=20000)
    qtbot.wait(200)
    assert opened == ['a.mp4'] and not session.player.playing and window.current_id() == 'player'


def test_queued_into_an_empty_queue_the_first_one_stands_ready(opened, start, qtbot, videos):            # noqa: F811
    _window, session = start(str(videos[1]), str(videos[2]), queue=True)
    qtbot.waitUntil(lambda: len(session.queue) == 2 and session.clip is not None, timeout=20000)
    assert opened == ['b.mp4'] and not session.playing


def test_a_file_that_is_read_slowly_does_not_hold_the_window_back(start, monkeypatch, videos):            # noqa: F811
    import time

    from core import media
    real = media.read
    monkeypatch.setattr(media, 'read', lambda path, **more: time.sleep(2) or real(path, **more))
    began = time.monotonic()
    window, _session = start(str(videos[1]))
    assert window.isVisible() and time.monotonic() - began < 2


def test_the_engine_gets_ready_without_a_file(page, qtbot, videos, monkeypatch):            # noqa: F811
    player, asked = page.player, []
    monkeypatch.setattr(engine.card, 'keep_ready', lambda: asked.append(1))
    page.expect_files()
    page.warm_up()
    assert asked == [], 'a song needs no graphics card'
    page.session._expecting.stop()
    assert player._media is None
    page.warm_up()
    qtbot.waitUntil(lambda: player._media is not None, timeout=10000)
    qtbot.wait(50)
    assert player._audio is None, 'hidden runs open no sound device'
    media = player._media
    page.warm_up()
    page.play_files([str(videos[0])])
    playing(page, qtbot)
    assert player._media is media


def test_a_file_that_comes_while_the_engine_gets_ready_is_opened(page, qtbot, videos, monkeypatch):            # noqa: F811
    made, real = [], engine.Player._build
    monkeypatch.setattr(engine.Player, '_build', lambda self: made.append(1) or real(self))
    page.warm_up()
    page.play_files([str(videos[0])])
    playing(page, qtbot)
    qtbot.wait(100)
    assert made == [1]
