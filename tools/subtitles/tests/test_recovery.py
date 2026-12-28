"""Lines that are in no file yet come back after a crash: offered, never by themselves, and gone once they are saved or refused."""
import errno
import json
import sys
from pathlib import Path

import pytest

from core import hidden, settings, unfinished
from core.subtitles.cues import Cue
from tools.subtitles import recovery, texts
from tools.subtitles import ui as page_module
from tools.subtitles.tests.test_page import add, folder, page, press, settle      # noqa: F401 (fixtures)

LINES = (Cue(0.5, 1.5, 'Hello'), Cue(2, 3, 'Good <i>bye</i>\nand more'))


def notes():
    return list((settings.config_path().parent / unfinished.FOLDER).glob('*.json'))


@pytest.fixture
def crashed(monkeypatch):
    """This copy of the app is a new one: what it wrote before counts as left by another."""
    def crash():
        unfinished._at_work.clear()
        monkeypatch.setattr(unfinished.running, 'is_running', lambda *_: False)
    return crash


# ----- the notes (no window) -----
def test_kept_and_found_again(tmp_path, crashed):
    kept, video = recovery.Kept(), tmp_path / 'film.mp4'
    drafts = recovery.Draft('English', 'en', LINES), recovery.Draft('Yours', '', LINES[:1])
    late = kept.turn()
    kept.write(kept.turn(), video, drafts[:1])
    kept.write(late, video, ())                                 # an older turn comes too late
    kept.write(kept.turn(), video, drafts)
    assert len(notes()) == 1 and recovery.found() == []             # what this copy works on is not offered
    crashed()
    before, = recovery.found()
    assert (before.video, before.drafts) == (video, drafts)
    before.forget()
    assert notes() == [] and recovery.found() == []


def test_a_full_drive_keeps_the_lines_written_before(tmp_path, crashed, monkeypatch):
    def full(_handle):
        raise OSError(errno.ENOSPC, 'No space left on device')
    kept, first = recovery.Kept(), recovery.Draft('Yours', '', LINES[:1])
    kept.write(kept.turn(), tmp_path / 'film.mp4', (first,))
    with monkeypatch.context() as patch:
        patch.setattr(unfinished.os, 'fsync', full)
        kept.write(kept.turn(), tmp_path / 'film.mp4', (recovery.Draft('Yours', '', LINES),))
    crashed()
    before, = recovery.found()
    assert before.drafts == (first,)


def test_a_program_that_really_dies_leaves_them(tmp_path):
    """Another copy of the app, ended in the middle of its work without a word."""
    code = f"""
import os
from pathlib import Path
from core.subtitles.cues import Cue
from tools.subtitles import recovery
kept = recovery.Kept()
kept.write(kept.turn(), Path({str(tmp_path / 'film.mp4')!r}), (recovery.Draft('English', 'en', (Cue(1, 2, 'Saved after all: ñ'),)),))
os._exit(3)
"""
    ended = hidden.run([sys.executable, '-c', code], cwd=Path(recovery.__file__).parents[2], capture_output=True, timeout=60)
    assert ended.returncode == 3, ended.stderr
    before, = recovery.found()
    assert before.video == tmp_path / 'film.mp4' and before.drafts[0].cues == (Cue(1, 2, 'Saved after all: ñ'),)


def test_two_videos_are_two_offers_and_the_newest_comes_first(tmp_path, crashed):
    import os
    for number, name in enumerate(('old.mp4', 'new.mp4')):
        kept = recovery.Kept()
        kept.write(kept.turn(), tmp_path / name, (recovery.Draft('English', 'en', LINES),))
        os.utime(kept._work.path, (1000 + number, 1000 + number))
    crashed()
    assert [before.video.name for before in recovery.found()] == ['new.mp4', 'old.mp4']


def test_odd_notes_are_dropped_not_shown(tmp_path, crashed):
    for lists in (None, 'x', [], [1], [{'lines': 'x'}], [{'lines': [[1, 2]]}], [{'lines': [[2, 1, 'back']]}], [{'lines': [[1, 2, 3]]}],
                  [{'lines': [[1, 2, ' ']]}], [{'lines': [[True, 2, 'x']]}]):
        unfinished.begin('subtitles_12345678', [tmp_path / 'a.mp4'], {'lists': lists})
        crashed()
        assert recovery.found() == [] and notes() == []
    unfinished.begin('subtitles_12345678', [tmp_path / 'a.mp4'], {'lists': [{'name': 5, 'lines': [[3, 4, 'b'], [1, 2, 'a'], 'x']}]})
    crashed()
    assert recovery.found()[0].drafts == (recovery.Draft('', '', (Cue(1, 2, 'a'), Cue(3, 4, 'b'))),)


# ----- on the page -----
def corrected(page, qtbot, folder):     # noqa: F811
    add(page, qtbot, folder / 'film.mp4', folder / 'words.en.srt')
    assert notes() == []                                        # reading alone leaves nothing
    page.correcting.later.click()
    qtbot.waitUntil(lambda: len(notes()) == 1 and not page.errands.busy(), timeout=5000)


def anew(page, qtbot):          # noqa: F811
    made = page_module.SubtitlesPage(page.ctx)
    made.said = []
    qtbot.addWidget(made)
    made.resize(960, 524)
    made.show()
    return made


@pytest.mark.gui
def test_corrected_lines_come_back_after_a_crash(page, qtbot, folder, crashed):        # noqa: F811
    corrected(page, qtbot, folder)
    lines = page.lines.cues
    said = json.loads(notes()[0].read_bytes().splitlines()[0])
    assert said['files'] == [str(folder / 'film.mp4')]
    crashed()
    after = anew(page, qtbot)
    assert after.offer.isVisible() and 'film.mp4' in after.offer.words.toolTip() + after.offer.words.text()
    assert after.clip is None and after.entries == []               # only offered
    after.offer.back.click()
    qtbot.waitUntil(lambda: after.clip is not None, timeout=30000)
    settle(after, qtbot)
    assert after.lines.cues == lines and after.has_unsaved() and not after.offer.isVisible() and after.entry.name.text() == 'words.en.srt'
    assert after.entry.language == 'en' and after.note.text() == texts.CHANGED
    qtbot.waitUntil(lambda: len(notes()) == 1 and not after.errands.busy(), timeout=5000)
    crashed()
    assert len(recovery.found()) == 1               # another crash loses nothing
    after._choose('how', 'take')
    press(after, qtbot)
    qtbot.waitUntil(lambda: notes() == [], timeout=5000)
    after.shutdown()


@pytest.mark.gui
def test_refused_is_gone(page, qtbot, folder, crashed):         # noqa: F811
    corrected(page, qtbot, folder)
    crashed()
    after = anew(page, qtbot)
    after.offer.forget.click()
    assert not after.offer.isVisible() and notes() == [] and not after.has_unsaved()
    after.shutdown()


@pytest.mark.gui
def test_saved_undone_or_given_up_leaves_nothing(page, qtbot, folder, monkeypatch):        # noqa: F811
    corrected(page, qtbot, folder)
    page._undo()
    qtbot.waitUntil(lambda: notes() == [], timeout=5000)
    page.correcting.later.click()
    qtbot.waitUntil(lambda: len(notes()) == 1 and not page.errands.busy(), timeout=5000)
    monkeypatch.setattr(page_module, 'confirm', lambda *args, **kwargs: True)
    assert page.can_close()
    page.shutdown()
    assert notes() == []


@pytest.mark.gui
def test_an_end_without_a_question_keeps_them(page, qtbot, folder, crashed):       # noqa: F811
    """The computer is switched off, say: nobody was asked."""
    corrected(page, qtbot, folder)
    page.shutdown()
    crashed()
    assert len(recovery.found()) == 1


@pytest.mark.gui
def test_a_video_that_is_gone_keeps_the_offer(page, qtbot, folder, crashed):       # noqa: F811
    corrected(page, qtbot, folder)
    (folder / 'film.mp4').rename(folder / 'other.mp4')
    crashed()
    after = anew(page, qtbot)
    after.offer.back.click()
    qtbot.waitUntil(lambda: not after.ctx.jobs.active() and after.empty_problem.text() != '', timeout=30000)
    assert after.offer.isVisible() and len(notes()) == 1
    after.shutdown()
