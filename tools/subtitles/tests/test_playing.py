"""The video plays on the page with its words: one line, or all of it, and the list goes along. No sound device is opened."""
import pytest
from PySide6.QtCore import QPoint, Qt

from conftest import make_clip
from core.subtitles import cues
from core.subtitles.cues import Cue, Words
from tools.subtitles.linebar import LineBar
from tools.subtitles.tests.test_page import add, page, settle      # noqa: F401 (fixtures)

pytestmark = pytest.mark.gui
WORDS = Words('srt', (Cue(0.4, 1.2, 'One'), Cue(1.6, 2.4, 'Two'), Cue(2.4, 3.4, 'Three'), Cue(5, 5.5, 'Four')))


@pytest.fixture
def film(page, qtbot, tmp_path):        # noqa: F811
    make_clip(tmp_path / 'film.mp4', seconds=6, size=(320, 180), fps=25)
    (tmp_path / 'film.srt').write_bytes(cues.write(WORDS, 'srt'))
    add(page, qtbot, tmp_path / 'film.mp4')
    assert page.lines.cues == WORDS.cues
    yield page
    page.still.pause()


def test_nothing_is_opened_for_correcting(film, qtbot):
    film.table.choose([2])
    settle(film, qtbot)
    assert film.still.player.clip is None and film.still.film.isHidden() and film.transport.at == pytest.approx(2.6)


def test_one_line_is_played_to_its_end_and_no_further(film, qtbot):
    film.table.choose([1])
    settle(film, qtbot)
    seen, words = [], []
    film.still.moved.connect(seen.append)
    film.still.player.subtitle_changed.connect(words.append)
    film.transport.line.click()
    qtbot.waitUntil(lambda: film.still.playing and film.still.film.isVisible(), timeout=10000)
    assert film.transport.key.accessibleName() != film.transport.line.text()
    qtbot.waitUntil(lambda: not film.still.playing, timeout=10000)
    assert min(seen) == pytest.approx(1.6, abs=0.1) and max(seen) <= 2.4 and 'Two' in words and 'Three' not in words
    settle(film, qtbot)
    assert film.chosen() == [1] and film.transport.at == pytest.approx(1.8) and film.still.film.isHidden()      # back at the line


def test_playing_on_takes_the_list_along(film, qtbot):
    film.transport.key.click()
    qtbot.waitUntil(lambda: film.chosen() == [2], timeout=15000)
    assert film.still.playing
    film.transport.toggle()
    settle(film, qtbot)
    assert not film.still.playing and 2.4 <= film.transport.at < 3.4 and film.chosen() == [2] and film.still.film.isHidden()
    film.table.choose([0, 1])                                   # who has chosen several keeps them
    film.transport.toggle()
    qtbot.waitUntil(lambda: film.still.playing and film.transport.at > 0.9, timeout=10000)
    assert film.chosen() == [0, 1]


def test_a_line_chosen_while_it_plays_is_gone_to(film, qtbot):
    film.transport.toggle()
    qtbot.waitUntil(lambda: film.still.playing and film.still.film.isVisible(), timeout=10000)
    film.table.choose([3])
    qtbot.waitUntil(lambda: film.transport.at >= 5, timeout=5000)
    assert film.still.playing


def test_corrected_words_are_heard_and_seen_at_once(film, qtbot):
    from tools.subtitles import edit
    film.transport.play_line()
    qtbot.waitUntil(lambda: film.still.player.subtitle == 'One', timeout=10000)
    film._correct(lambda words, _rows: (edit.say(words, 0, 'Other'), [0]))
    assert film.still.player.subtitle == 'Other'


def test_the_bar_goes_there_and_shows_where_words_are(film, qtbot):
    bar = film.transport.bar
    assert len(bar.blocks()) == 3                               # two of the four touch
    middle = QPoint(bar.width() // 2, bar.height() // 2)
    qtbot.mousePress(bar, Qt.MouseButton.LeftButton, pos=middle)
    assert film.transport.at == pytest.approx(3.0, abs=0.05) and film.chosen() == [2] and film.transport.touched
    qtbot.mouseRelease(bar, Qt.MouseButton.LeftButton, pos=middle)
    settle(film, qtbot)
    assert film.still.film.isHidden() and film.transport.at == pytest.approx(3.0, abs=0.05)
    qtbot.keyClick(bar, Qt.Key.Key_Right)
    assert film.transport.at == pytest.approx(4.0, abs=0.05)


def test_thousands_of_lines_are_drawn_as_few_blocks(qtbot):
    bar = LineBar()
    qtbot.addWidget(bar)
    bar.resize(600, 28)
    bar.show_video(10000)
    bar.show_cues(tuple(Cue(n * 2.0, n * 2.0 + 1.5, 'x') for n in range(5000)))
    assert 1 <= len(bar.blocks()) <= 600


def test_another_page_or_another_video_ends_it(film, qtbot, tmp_path):
    film.transport.toggle()
    qtbot.waitUntil(lambda: film.still.playing, timeout=5000)
    film.hidden()
    assert not film.still.playing
    film.transport.toggle()
    make_clip(tmp_path / 'next.mp4', seconds=2)
    add(film, qtbot, tmp_path / 'next.mp4')
    assert not film.still.playing and film.still.player.clip is None and film.clip.path.name == 'next.mp4'
