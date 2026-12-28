"""Half a download, files that come while the page works, and nothing that opens a window of its own."""
import time

import pytest
from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QApplication, QWidget

from conftest import ffmpeg, make_clip
from core import media
from core.bus import busy_note
from core.errors import Cancelled
from core.subtitles import cues
from core.subtitles.cues import Cue, Words
from tools.subtitles import maker, texts
from tools.subtitles import ui as page_module
from tools.subtitles.tests.test_by_hand import bare, write          # noqa: F401 (a fixture)
from tools.subtitles.tests.test_page import add, folder, page, press, settle      # noqa: F401 (fixtures)

LINES = Words('srt', (Cue(0.5, 1.5, 'Hello'), Cue(2, 3, 'Again'), Cue(7, 7.8, 'Too late')))


def half_of(folder, seconds, *extra, name='half'):          # noqa: F811
    whole = folder / f'{name} whole.mp4'
    ffmpeg('-f', 'lavfi', '-i', f'testsrc2=s=160x90:r=10:d={seconds}', '-f', 'lavfi', '-i', f'sine=duration={seconds}', '-c:v', 'libx264',
           '-preset', 'ultrafast', '-g', 10, '-c:a', 'aac', *extra, '-movflags', '+faststart', whole)
    half = folder / f'{name}.mp4'
    half.write_bytes(whole.read_bytes()[:whole.stat().st_size // 2])
    return whole, half


# ----- half a download -----
@pytest.mark.parametrize('seconds, extra', [(8, ()), (40, ()), (30, ('-vf', "select='not(eq(mod(n,7),3))'", '-fps_mode', 'vfr'))])
def test_where_a_video_really_ends(tmp_path, seconds, extra):
    """Short ones and changing frame rates too."""
    whole, half = half_of(tmp_path, seconds, *extra)
    clip = media.read(half)
    assert clip.seconds == pytest.approx(seconds, abs=0.3) and clip.video.variable == bool(extra)
    assert maker.ends(media.read(whole)) is None
    assert seconds * 0.3 < maker.ends(clip) < seconds * 0.7


@pytest.mark.parametrize('ending', ['.mp4', '.mkv', '.webm', '.avi'])
def test_a_whole_video_ends_where_it_says(tmp_path, ending):
    assert maker.ends(media.read(make_clip(tmp_path / f'film{ending}', seconds=4))) is None


@pytest.mark.gui
def test_the_page_and_the_result_say_where_half_a_download_ends(page, qtbot, tmp_path):         # noqa: F811
    _, half = half_of(tmp_path, 8)
    (tmp_path / 'other.srt').write_bytes(cues.write(LINES, 'srt'))
    add(page, qtbot, half, tmp_path / 'other.srt')
    settle(page, qtbot)
    assert 2 < page.stops < 6
    ends = f'0:0{int(page.stops)}'
    assert page.facts.text().endswith(texts.STOPS.format(time=ends)) and page.facts.property('role') == 'warning'
    assert page.facts.toolTip() == texts.STOPS_TIP.format(time=ends)
    press(page, qtbot)
    assert texts.PUT_STOPS.format(time=ends) in page.note.text() and texts.SOME_LATE.format(count=1) in page.note.text()
    made = media.read(page.outcome)
    assert made.seconds == pytest.approx(page.stops, abs=0.3)
    add(page, qtbot, make_clip(tmp_path / 'film.mp4', seconds=3))                   # the next one is whole
    assert page.stops is None and page.facts.text().endswith('0:03') and not page.facts.property('role') and not page.facts.toolTip()


# ----- files that come while it works -----
@pytest.mark.gui
def test_files_are_refused_at_once_while_it_works(page, qtbot, folder, ctx):       # noqa: F811
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    said, told = [], []
    ctx.bus.status.connect(lambda _tool, text: said.append(text))
    ctx.bus.message.connect(told.append)

    def work(job):
        while not job.token.cancelled:
            time.sleep(0.02)
        raise Cancelled
    page._calm.setInterval(300)
    page._run('Work', 'Working…', work, lambda _result: None)
    busy = busy_note(texts.TITLE)
    assert page.accept_files([str(folder / 'film.mp4')]) == busy
    assert said[-1] == busy and page.note.text() == busy
    page._moved(10.0, None)                                         # its next word does not wipe it away
    assert said[-1] == busy and page.note.text() == busy
    qtbot.waitUntil(lambda: said[-1] == 'Working…', timeout=5000)
    assert page.note.text() == 'Working… 10 %' and not told
    page.press()
    qtbot.waitUntil(lambda: not page.working() and page.job is None, timeout=5000)
    assert said[-1] == '' and page.note.text() == texts.STOPPED and told == [texts.STOPPED]     # (else the bottom bar says "busy" now)


# ----- windows of their own -----
class Windows(QObject):
    """Every widget that is shown as a window."""

    def __init__(self, but):
        super().__init__()
        self.but, self.seen = but, []

    def eventFilter(self, thing, event):        # noqa: N802
        if event.type() == QEvent.Type.Show and isinstance(thing, QWidget) and thing.isWindow() and thing is not self.but:
            self.seen.append(f'{type(thing).__name__} {thing.width()}x{thing.height()} {thing.toolTip()}')
        return False


@pytest.fixture
def windows(page):          # noqa: F811
    watch = Windows(page)
    QApplication.instance().installEventFilter(watch)
    yield watch
    QApplication.instance().removeEventFilter(watch)


@pytest.mark.gui
def test_writing_by_hand_opens_the_first_line_and_no_window(bare, windows, qtbot):          # noqa: F811
    bare.activateWindow()
    bare.by_hand.click()
    qtbot.wait(100)
    assert windows.seen == [] and bare.table.editing() and bare.table.fresh is not None
    write(bare, qtbot, 'A title')
    assert [cue.text for cue in bare.lines.cues] == ['A title']


@pytest.mark.gui
def test_nothing_on_the_page_becomes_a_window(ctx, qtbot, folder):              # noqa: F811
    """From building it to taking a file off again."""
    watch = Windows(None)
    QApplication.instance().installEventFilter(watch)
    try:
        page = watch.but = page_module.SubtitlesPage(ctx)          # noqa: F811
        qtbot.addWidget(page)
        page.resize(960, 524)
        page.show()
        add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
        add(page, qtbot, folder / 'words.es.srt')
        (folder / 'broken.srt').write_text('Buy milk.', 'utf-8')
        add(page, qtbot, folder / 'broken.srt')
        for how in texts.HOWS:
            page.how.buttons[how].click()
        page.open_entry(page.entries[0])
        page.table.choose([0])
        page._delete()
        page._undo()
        page._add_line()
        page.table.finish()
        page._heard((LINES, 'en'))
        page.entry.unsaved = False
        page.how.buttons['put'].click()
        press(page, qtbot)
        page.take_off(page.entries[-1])
        settle(page, qtbot)
        page.shutdown()
    finally:
        QApplication.instance().removeEventFilter(watch)
    assert watch.seen == []


# ----- a moved video, and the usual keys -----
@pytest.mark.gui
@pytest.mark.parametrize('how', ['put', 'burn'])
def test_a_moved_video_is_not_called_changed(page, qtbot, folder, how):            # noqa: F811
    film = folder / 'film.mp4'
    add(page, qtbot, film, folder / 'words.en.srt')
    page.how.buttons[how].click()
    settle(page, qtbot)
    film.rename(folder / 'moved.mp4')
    press(page, qtbot)
    assert str(page.outcome) == str(media.gone(film)) != texts.VIDEO_CHANGED
    film.write_bytes((folder / 'moved.mp4').read_bytes() + b'more')
    press(page, qtbot)
    assert str(page.outcome) == texts.VIDEO_CHANGED


@pytest.mark.gui
def test_the_usual_keys(page, qtbot, folder, monkeypatch):            # noqa: F811
    asked, keys = [], {one.key().toString(): one for one in page.findChildren(QShortcut)}
    monkeypatch.setattr(page, 'choose_files', lambda: asked.append(1))
    assert keys['Ctrl+O'].whatsThis() == texts.OPEN_ANOTHER and keys['Ctrl+S'].whatsThis() == texts.SAVE       # (their words in the list of keys)
    keys['Ctrl+S'].activated.emit()                             # nothing to save yet
    assert page.job is None
    keys['Ctrl+O'].activated.emit()
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    held = []

    def start(*_args, **_options):
        held.append(1)
    monkeypatch.setattr(page, '_start', start)
    keys['Ctrl+S'].activated.emit()
    assert held == [1] and asked == [1]
    monkeypatch.setattr(page, 'working', lambda: True)
    keys['Ctrl+S'].activated.emit()                             # it starts, and never stops what is at work
    keys['Ctrl+O'].activated.emit()
    assert held == [1] and asked == [1]
    monkeypatch.undo()
