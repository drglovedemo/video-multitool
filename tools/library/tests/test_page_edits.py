"""The page with edits that are not saved: marks in the list, undo, a crash, sending and removing, saving again, names, covers, many files."""
import os
import shutil
import sys
import time

import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent, QGuiApplication, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMenu

from conftest import make_clip, snapshot
from core import media, proc, running, safety, settings, tags, unfinished
from core.tags import save
from tests.tag_help import picture
from tools.library import edits as edits_module
from tools.library import logic, texts
from tools.library import ui as page_module
from tools.library.tests.test_page import choose, choose_these, clips, edit, filled, settled, videos  # noqa: F401 (fixtures too)


@pytest.fixture
def page(qtbot, ctx, monkeypatch):
    """As the app is shipped: originals cannot be changed at all."""
    monkeypatch.setattr(page_module, 'confirm', lambda *args, **options: True)
    made = page_module.LibraryPage(ctx)
    qtbot.addWidget(made)
    made.resize(1200, 700)
    made.show()
    yield made
    made.shutdown()


def shown(page):
    """What the list calls its videos, edits included."""
    return [page.list.model().seen(video).name for video in page.list.model().shown]


def saved(qtbot, page):
    page.panel.form.copy.emit()
    settled(qtbot, page)


def state(page, name):
    model = page.list.model()
    return model.state(next(video for video in model.videos.values() if video.path.name == name))


def in_library(guard):
    return sorted(path.relative_to(guard.root / 'Library').as_posix() for path in (guard.root / 'Library').rglob('*') if path.is_file())


def until(qtbot, what):
    """With patience: other work may keep the computer busy."""
    qtbot.waitUntil(what, timeout=20000)


def moved(qtbot, path, to):
    """Windows allows it only when nobody reads the file, and a picture may still be loading."""
    def tried():
        try:
            os.replace(path, to)
        except PermissionError:
            return False
        return True
    until(qtbot, tried)


def answers(monkeypatch, answer):
    """What is asked, and always this answer."""
    asked = []
    monkeypatch.setattr(page_module, 'ask', lambda _parent, _title, question, given: asked.append((question, [key for key, _words in given])) or answer)
    return asked


def notes(kind='library-*.json'):
    return list((settings.config_path().parent / unfinished.FOLDER).glob(kind))


# ----- marks -----

def test_edits_a_failure_and_a_saved_copy_are_told_apart_in_the_list(qtbot, page, videos, monkeypatch):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'Tides.mkv', title='Storm')
    model = page.list.model()
    row = next(row for row, video in enumerate(model.shown) if video.path.name == 'Tides.mkv')
    index = model.index(row, 1)
    assert state(page, 'Tides.mkv') == 'unsaved' and index.data() == 'Storm' and texts.STATE['unsaved'] in index.data(Qt.ItemDataRole.ToolTipRole)
    pictures = [index.data(Qt.ItemDataRole.DecorationRole).toImage()]
    assert texts.STATE['unsaved'] in index.data(Qt.ItemDataRole.AccessibleTextRole)
    real = save.to_copy
    monkeypatch.setattr(save, 'to_copy', lambda *args, **options: (_ for _ in ()).throw(safety.FileProblem('The drive is full.')))
    saved(qtbot, page)
    assert state(page, 'Tides.mkv') == 'failed' and index.data() == 'Storm' and page.has_unsaved()
    pictures.append(index.data(Qt.ItemDataRole.DecorationRole).toImage())
    page.which.choose('failed')
    assert shown(page) == ['Storm'] and page.which.text() == texts.ONLY['failed']
    page.which.choose('unsaved')
    assert shown(page) == ['Storm']
    monkeypatch.setattr(save, 'to_copy', real)
    saved(qtbot, page)
    assert shown(page) == ['Storm'] and state(page, 'Tides.mkv') == 'saved'          # it stays in sight until somebody searches again
    pictures.append(model.index(0, 1).data(Qt.ItemDataRole.DecorationRole).toImage())
    assert all(one != other for number, one in enumerate(pictures) for other in pictures[:number])
    page.which.choose('failed')
    assert not shown(page) and page.hint.text() == texts.NONE_OF_THESE['failed']


def test_the_same_title_is_found(qtbot, page, videos):
    shutil.copy(videos / 'Tides.mkv', videos / 'again.mkv')
    filled(qtbot, page, videos)
    page.which.choices['same_title'].trigger()
    assert shown(page) == ['Tides', 'Tides']


# ----- undo -----

def test_undo_takes_back_letters_first_and_then_edits_of_other_videos(qtbot, page, videos):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'Tides.mkv')
    box = page.panel.form.boxes['title']
    box.setFocus()
    box.end(False)
    QTest.keyClicks(box, 'A')
    assert box.text() == 'TidesA' and page.edits.of(page.chosen().key) == {'title': 'TidesA'}
    choose(qtbot, page, 'beach.mp4')
    page.edit()
    year = page.panel.form.boxes['year']
    year.setFocus()
    QTest.keyClicks(year, '2024')
    QTest.keyClick(year, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert year.text() == '' and len(page.edits.all) == 1 and page.chosen().path.name == 'beach.mp4'      # the letters
    QTest.keyClick(year, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)                             # then the edit before
    settled(qtbot, page)
    assert not page.edits and page.chosen().path.name == 'Tides.mkv' and state(page, 'Tides.mkv') == ''
    page.redo()
    settled(qtbot, page)
    assert page.panel.form.isVisible() and page.panel.form.boxes['title'].text() == 'TidesA'


def test_a_change_to_many_is_one_step_and_cancel_can_be_undone(qtbot, page, videos):
    filled(qtbot, page, videos)
    choose_these(page, 'Tides.mkv', 'beach.mp4', 'tape.avi')
    page.edit()
    form = page.panel.form
    for text in ('2', '20', '2001'):
        form.boxes['year'].setText(text)
    assert len(page.edits.all) == 3
    page.undo()
    assert not page.edits and form.boxes['year'].text() == '' and not form.save_copy.isEnabled()
    page.redo()
    assert {draft['year'] for draft in page.edits.all.values()} == {'2001'} and form.boxes['year'].text() == '2001'
    page.stop_editing()
    assert not page.edits and page.panel.look.isVisible()
    page.undo()
    assert len(page.edits.all) == 3 and page.panel.form.isVisible()


def test_what_differs_between_several_stays_when_the_words_are_taken_back(qtbot, page, videos):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', show='Summer')
    choose_these(page, 'Tides.mkv', 'beach.mp4')
    show = page.panel.form.boxes['show']
    assert show.placeholderText() == texts.DIFFERENT and page.panel.form.save_copy.text() == texts.SAVE_COPIES.format(count=1)
    show.setText('Both')
    assert [draft['show'] for draft in page.edits.all.values()] == ['Both', 'Both']
    show.setText('')
    assert [draft for draft in page.edits.all.values()] == [{'show': 'Summer'}]


# ----- a crash -----

@pytest.fixture
def crash(monkeypatch):
    def end(page):
        """The app ends without closing: nothing is tidied up."""
        page.notes.write()
        page.notes._closed = True
        deadline = time.monotonic() + 10
        while not notes() and time.monotonic() < deadline:
            time.sleep(0.01)
        monkeypatch.setattr(page.notes, 'end', lambda: None)
        monkeypatch.setattr(unfinished, '_at_work', set())
        monkeypatch.setattr(running, 'this', lambda: None)
    return end


def another(qtbot, ctx):
    page = page_module.LibraryPage(ctx)
    qtbot.addWidget(page)
    page.resize(1200, 700)
    page.show()
    return page


def test_edits_are_offered_after_a_crash_and_come_back_as_edits(qtbot, page, ctx, videos, guard, tmp_path, crash):
    before, cover = snapshot(videos), picture(tmp_path)
    filled(qtbot, page, videos)
    edit(qtbot, page, 'Tides.mkv', title='Storm')
    page.panel.form.picked.emit(tmp_path / 'cover.jpg')
    settled(qtbot, page)
    edit(qtbot, page, 'beach.mp4', year='2020')
    crash(page)
    page.shutdown()
    tags.write(videos / 'beach.mp4', tmp_path / 'x.mp4', {'year': '1999'})
    os.replace(tmp_path / 'x.mp4', videos / 'beach.mp4')                # meanwhile somebody gave it another year
    said = []
    ctx.bus.message.connect(said.append)
    second = another(qtbot, ctx)
    second.look()
    settled(qtbot, second)
    assert second.notes.isVisible() and not second.edits and second.notes.words.text() == texts.LEFT.format(count=2)
    second.notes.back.click()
    settled(qtbot, second)
    assert list(second.edits.all.values()) == [{'title': 'Storm', 'cover': cover}, {'year': '2020'}] and not said
    assert not second.notes.isVisible() and (state(second, 'Tides.mkv'), state(second, 'beach.mp4')) == ('unsaved', 'failed')
    second.save_all()                                                   # the one that says something else now asks for a look first
    settled(qtbot, second)
    assert in_library(guard) == ['Tides.mkv'] and list(second.edits.all.values()) == [{'year': '2020'}]
    second.save_all()
    settled(qtbot, second)
    assert in_library(guard) == ['Tides.mkv', 'beach.mp4'] and not second.edits
    second.notes.write()
    until(qtbot, lambda: not notes('*'))
    second.shutdown()
    assert {name: sha for name, sha in snapshot(videos).items() if name != 'beach.mp4'} == {name: sha for name, sha in before.items() if name != 'beach.mp4'}


def test_edits_can_be_given_up_and_an_offer_without_an_answer_stays(qtbot, page, ctx, videos, crash):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'Tides.mkv', title='Storm')
    crash(page)
    page.shutdown()
    second = another(qtbot, ctx)
    second.look()
    settled(qtbot, second)
    edit(qtbot, second, 'beach.mp4', title='Sea')
    second.notes.write()
    until(qtbot, lambda: len(notes()) == 2)
    second.shutdown()                                       # closed by hand, without an answer
    third = another(qtbot, ctx)
    third.look()
    settled(qtbot, third)
    assert third.notes.isVisible() and [entry.draft for entry in third.notes.before.entries] == [{'title': 'Storm'}]
    third.notes.forget.click()
    until(qtbot, lambda: not notes())
    assert not third.notes.isVisible()
    third.shutdown()


def test_nothing_is_noted_of_what_was_saved_and_no_log_names_a_file(qtbot, page, ctx, videos, monkeypatch):
    from core import applog
    logged = []
    monkeypatch.setattr(applog, 'write', logged.append)
    filled(qtbot, page, videos)
    edit(qtbot, page, 'Tides.mkv', title='Storm')
    until(qtbot, lambda: len(notes()) == 1)
    saved(qtbot, page)
    until(qtbot, lambda: not notes())
    assert not any('Tides' in line or 'Storm' in line for line in logged)


# ----- sending and removing -----

@pytest.fixture
def sent(page, monkeypatch):
    found = []
    page.ctx.bus.tools = [type('Spec', (), {'id': 'trim', 'title': 'Trim', 'accepts': ('video',)})()]
    monkeypatch.setattr(page.ctx.bus, 'send', lambda target, paths, **_more: found.append((target, [str(path) for path in paths])))
    return found


def test_sending_with_edits_asks_and_saves_first(qtbot, page, videos, guard, monkeypatch, sent):
    before = snapshot(videos)
    filled(qtbot, page, videos)
    edit(qtbot, page, 'Tides.mkv', title='Storm')
    choose_these(page, 'Tides.mkv', 'beach.mp4')
    asked = answers(monkeypatch, '')
    page._send('trim')
    assert not sent and page.edits and asked == [(texts.SEND_QUESTION.format(count=1), ['save', 'as_is'])]
    answers(monkeypatch, 'as_is')
    page._send('trim')
    assert sent.pop() == ('trim', [str(page.list.videos()[number].path) for number in (0, 1)]) and page.edits
    answers(monkeypatch, 'save')
    page._send('trim')
    settled(qtbot, page)
    copy = guard.root / 'Library' / 'Tides.mkv'
    assert sorted(sent.pop()[1]) == sorted([str(copy), str(videos / 'beach.mp4')]) and tags.read(copy).title == 'Storm' and not page.edits
    asked = answers(monkeypatch, 'save')
    page._send('trim')
    assert not asked and str(copy) in sent.pop()[1] and snapshot(videos) == before


def test_nothing_is_sent_when_not_all_edits_could_be_saved(qtbot, page, videos, monkeypatch, sent):
    said = []
    page.ctx.bus.message.connect(said.append)
    filled(qtbot, page, videos)
    edit(qtbot, page, 'Tides.mkv', title='Storm')
    answers(monkeypatch, 'save')
    monkeypatch.setattr(save, 'to_copy', lambda *args, **options: (_ for _ in ()).throw(safety.FileProblem('The drive is full.')))
    page._send('trim')
    settled(qtbot, page)
    assert not sent and said == [texts.SEND_NOT] and page.has_unsaved() and 'The drive is full.' in page.panel.form.problem.words.text()
    page.panel.form.boxes['year'].setText('20')
    page._send('trim')
    assert not sent and page.saving is None and said[-1].startswith(texts.SEND_WRONG.format(name='Tides.mkv', reason='')[:-1])


def test_taking_a_folder_out_asks_when_edits_would_go_with_it(qtbot, page, videos, monkeypatch):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'Tides.mkv', title='Storm')
    asked = []
    monkeypatch.setattr(page_module, 'confirm', lambda _parent, _title, question, **_more: asked.append(question))
    page.forget_folder(page.places[0])
    assert asked == [texts.REMOVE_QUESTION.format(count=1, name=videos.name)] and page.edits and len(page.places) == 1
    monkeypatch.setattr(page_module, 'confirm', lambda *args, **options: True)
    page.forget_folder(page.places[0])
    assert not page.edits and not page.places and not page.edits.can_undo


def test_edits_of_a_file_that_is_gone_are_not_lost_without_a_word(qtbot, page, videos):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'tape.avi', title='Cassette')
    aside = videos.parent / 'tape.avi'
    choose(qtbot, page, 'Tides.mkv')
    until(qtbot, lambda: not page.background.busy())
    moved(qtbot, videos / 'tape.avi', aside)
    page.look()
    settled(qtbot, page)
    video = next(video for video in page.list.model().videos.values() if video.path.name == 'tape.avi')
    assert video.gone and video.kept and state(page, 'tape.avi') == 'unsaved' and len(page.edits.all) == 1
    page._look_quietly()
    settled(qtbot, page)
    os.replace(aside, videos / 'tape.avi')
    page.look()
    settled(qtbot, page)
    choose(qtbot, page, 'tape.avi')
    assert page.panel.form.boxes['title'].text() == 'Cassette' and not page.chosen().kept
    choose(qtbot, page, 'Tides.mkv')
    moved(qtbot, videos / 'tape.avi', aside)
    page.look()
    settled(qtbot, page)
    page.drop_edits(list(page.edits.all))                               # given up: then there is nothing left to list
    assert 'tape.avi' not in [video.path.name for video in page.list.model().videos.values()]


# ----- saving again -----

def test_saving_again_updates_the_copy_and_the_list_says_which_file_is_meant(qtbot, page, videos, guard):
    before = snapshot(videos)
    filled(qtbot, page, videos)
    edit(qtbot, page, 'Tides.mkv', title='Storm')
    assert page.panel.form.save_copy.text() == texts.SAVE_COPY
    saved(qtbot, page)
    assert page.chosen().now.path == guard.root / 'Library' / 'Tides.mkv' and state(page, 'Tides.mkv') == 'saved'
    assert page.panel.look.meant_words.text() == texts.IS_COPY.format(folder='Library') and page.panel.look.outcome_head.words.text() == texts.DONE['copy']
    page.edit()
    form = page.panel.form
    assert form.boxes['title'].text() == 'Storm' and form.save_copy.text() == texts.UPDATE_COPY and not form.keep_folders.isVisible()
    form.boxes['year'].setText('2025')
    saved(qtbot, page)
    found = tags.read(guard.root / 'Library' / 'Tides.mkv')
    assert in_library(guard) == ['Tides.mkv'] and (found.title, found.year, found.show) == ('Storm', '2025', 'Coast')
    assert page.panel.look.outcome_head.words.text() == texts.DONE['updated'] and snapshot(videos) == before
    # the original can still be used, and then there is a new copy, as always
    page.panel.look.other_key.click()
    settled(qtbot, page)
    assert page.chosen().now.path == videos / 'Tides.mkv' and page.panel.look.meant_words.text() == texts.IS_ORIGINAL and state(page, 'Tides.mkv') == ''
    page.edit()
    form.boxes['title'].setText('Calm')
    saved(qtbot, page)
    assert in_library(guard) == ['Tides (1).mkv', 'Tides.mkv'] and page.chosen().now.path.name == 'Tides (1).mkv'
    assert tags.read(guard.root / 'Library' / 'Tides.mkv') == found and snapshot(videos) == before


def test_the_next_start_knows_the_copy(qtbot, page, ctx, videos, guard):
    old = time.time() - 60
    for path in videos.iterdir():
        os.utime(path, (old, old))
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    saved(qtbot, page)
    page.look()
    settled(qtbot, page)
    assert page.chosen().now.title == 'Sea'
    page._look_quietly()
    settled(qtbot, page)
    page.shutdown()
    second = another(qtbot, ctx)
    second.look()
    settled(qtbot, second)
    assert 'Sea' in shown(second) and state(second, 'beach.mp4') == 'saved'
    edit(qtbot, second, 'beach.mp4', year='2020')
    saved(qtbot, second)
    assert in_library(guard) == ['beach.mp4'] and tags.read(guard.root / 'Library' / 'beach.mp4').title == 'Sea'
    second.shutdown()


def test_a_copy_that_another_program_changed_stays_and_a_new_one_is_made(qtbot, page, videos, guard, tmp_path):
    before = snapshot(videos)
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    saved(qtbot, page)
    copy = guard.root / 'Library' / 'beach.mp4'
    edit(qtbot, page, 'beach.mp4', year='2020')
    tags.write(copy, tmp_path / 'x.mp4', {'show': 'Theirs'})
    shutil.copyfile(tmp_path / 'x.mp4', copy)                           # between reading and saving
    theirs = copy.read_bytes()
    saved(qtbot, page)
    assert copy.read_bytes() == theirs and in_library(guard) == ['beach (1).mp4', 'beach.mp4']
    found = tags.read(page.chosen().now.path)
    assert (found.title, found.year, found.show) == ('Sea', '2020', 'Theirs') and snapshot(videos) == before


@pytest.mark.skipif(sys.platform != 'win32', reason='only Windows keeps a file that is open from being replaced')
def test_a_copy_that_is_open_elsewhere_keeps_the_edits(qtbot, page, videos, guard, monkeypatch):
    monkeypatch.setattr(save, '_PATIENCE_S', 0.1)
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    saved(qtbot, page)
    edit(qtbot, page, 'beach.mp4', year='2020')
    with open(guard.root / 'Library' / 'beach.mp4', 'rb'):
        saved(qtbot, page)
        assert state(page, 'beach.mp4') == 'failed' and 'beach.mp4' in page.panel.form.problem.words.text()
    assert page.edits and in_library(guard) == ['beach.mp4']
    saved(qtbot, page)
    assert not page.edits and tags.read(guard.root / 'Library' / 'beach.mp4').year == '2020'


def test_the_copy_in_a_listed_folder_is_updated_from_both_lines(qtbot, page, videos, guard):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    saved(qtbot, page)
    filled(qtbot, page, guard.root / 'Library')
    model, copy = page.list.model(), guard.root / 'Library' / 'beach.mp4'
    page.list.choose(logic.key_of(copy))
    settled(qtbot, page)
    page.edit()
    page.panel.form.boxes['year'].setText('2020')
    saved(qtbot, page)
    assert in_library(guard) == ['beach.mp4'] and model.videos[logic.key_of(videos / 'beach.mp4')].now.year == '2020'


def test_copies_keep_their_folders_when_that_is_wanted_and_it_is_remembered(qtbot, page, ctx, videos, guard):
    (videos / 'Coast' / 'Season 2').mkdir(parents=True)
    for name in ('Tides.mkv', 'beach.mp4'):
        shutil.copy(videos / name, videos / 'Coast' / 'Season 2' / name)
    filled(qtbot, page, videos)
    assert not page.panel.form.keep_folders.isChecked()
    page.panel.form.keep_folders.setChecked(True)
    assert ctx.settings.section('library')['keep_folders'] is True
    page.search.setText('season beach')
    page._search()
    page.list.selectAll()
    settled(qtbot, page)
    page.edit()
    page.panel.form.boxes['year'].setText('2001')
    saved(qtbot, page)
    page.search.setText('season tides')
    page._search()
    page.list.selectAll()
    page.edit()
    settled(qtbot, page)
    page.edit()
    page.panel.form.boxes['year'].setText('2001')
    saved(qtbot, page)
    assert in_library(guard) == [f'{videos.name}/Coast/Season 2/{name}' for name in ('Tides.mkv', 'beach.mp4')]
    assert page_module.LibraryPage(ctx).panel.form.keep_folders.isChecked()


def test_all_edits_are_saved_at_once_also_hidden_ones(qtbot, page, videos, guard):
    before = snapshot(videos)
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    edit(qtbot, page, 'tape.avi', title='Cassette')
    page.search.setText('tides')
    page._search()
    page._fill_more()
    assert texts.SAVE_ALL.format(count=2) in [action.text() for action in page.more.menu.actions()]
    page.save_all()
    settled(qtbot, page)
    assert in_library(guard) == ['beach.mp4', 'tape.avi'] and not page.edits and snapshot(videos) == before


def test_what_is_typed_while_it_is_saved_stays_an_edit(qtbot, page, videos, monkeypatch):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    key, real = page.chosen().key, save.to_copy
    monkeypatch.setattr(save, 'to_copy', lambda *args, **options: time.sleep(0.2) or real(*args, **options))
    page.panel.form.copy.emit()
    page.edits.change({key: {'title': 'Sea', 'year': '2020'}})
    settled(qtbot, page)
    assert page.edits.of(key) == {'year': '2020'}


def test_words_a_file_has_no_place_for_do_not_stay_as_an_edit_for_ever(qtbot, page, videos, guard):
    filled(qtbot, page, videos)
    choose_these(page, 'beach.mp4', 'tape.avi')
    page.edit()
    page.panel.form.boxes['show'].setText('Coast')
    saved(qtbot, page)
    assert state(page, 'tape.avi') == 'failed' and state(page, 'beach.mp4') == 'saved' and len(page.edits.all) == 1
    form = edit(qtbot, page, 'tape.avi', title='Cassette')
    assert not form.boxes['show'].isEnabled()
    saved(qtbot, page)
    assert not page.edits and state(page, 'tape.avi') == 'saved' and tags.read(guard.root / 'Library' / 'tape.avi').title == 'Cassette'


# ----- what an attack on it found -----

def line(page, path):
    return page.list.model().videos[logic.key_of(path)]


def take_over(qtbot, videos, old, new):
    """The user deletes one file, and another one gets its name."""
    moved(qtbot, videos / old, videos.parent / f'away {old}')
    moved(qtbot, videos / new, videos / old)


@pytest.mark.parametrize('same_size_and_date', [False, True])
def test_a_line_never_means_the_copy_of_another_video(qtbot, page, videos, guard, same_size_and_date):
    for number, words in enumerate(('one', 'two' if same_size_and_date else 'another'), 1):
        make_clip(videos / f'ep{number}.mp4', seconds=1, extra=['-metadata', f'comment={words}'])
        os.utime(videos / f'ep{number}.mp4', (1_700_000_000 + (0 if same_size_and_date else number),) * 2)
    filled(qtbot, page, videos)
    edit(qtbot, page, 'ep1.mp4', title='First')
    saved(qtbot, page)
    first = guard.root / 'Library' / 'ep1.mp4'
    before = first.read_bytes()
    choose(qtbot, page, 'Tides.mkv')
    until(qtbot, lambda: not page.background.busy())
    take_over(qtbot, videos, 'ep1.mp4', 'ep2.mp4')
    page.look()
    settled(qtbot, page)
    edit(qtbot, page, 'ep1.mp4', title='Second')
    saved(qtbot, page)
    if same_size_and_date:                                      # only its contents tell: it is said, and then it is another file
        assert page.edits and state(page, 'ep1.mp4') == 'failed' and first.read_bytes() == before
        settled(qtbot, page)
        assert line(page, videos / 'ep1.mp4').now.path == videos / 'ep1.mp4'
        saved(qtbot, page)
    assert first.read_bytes() == before and in_library(guard) == ['ep1 (1).mp4', 'ep1.mp4'] and not page.edits
    assert tags.read(guard.root / 'Library' / 'ep1 (1).mp4').title == 'Second'


def test_an_edit_does_not_go_into_another_file_that_took_over_the_name(qtbot, page, videos, guard):
    for number in (1, 2):
        make_clip(videos / f'ep{number}.mp4', seconds=1, extra=['-metadata', f'comment={"x" * number}'])
    filled(qtbot, page, videos)
    edit(qtbot, page, 'ep1.mp4', title='First')
    choose(qtbot, page, 'Tides.mkv')
    until(qtbot, lambda: not page.background.busy())
    take_over(qtbot, videos, 'ep1.mp4', 'ep2.mp4')
    page.look()
    settled(qtbot, page)
    page.save_all()
    settled(qtbot, page)
    assert not (guard.root / 'Library' / 'ep1.mp4').exists() and state(page, 'ep1.mp4') == 'failed'
    choose(qtbot, page, 'ep1.mp4')
    assert page.panel.form.problem.words.text().endswith(texts.OTHER_FILE.format(name='ep1.mp4')) and page.panel.form.boxes['title'].text() == 'First'
    saved(qtbot, page)
    assert in_library(guard) == ['ep1.mp4'] and not page.edits


def test_an_undone_edit_does_not_come_back_for_another_file(qtbot, page, videos, guard):
    for number in (1, 2):
        make_clip(videos / f'ep{number}.mp4', seconds=1, extra=['-metadata', f'comment={"x" * number}'])
    filled(qtbot, page, videos)
    edit(qtbot, page, 'ep1.mp4', title='First')
    page.stop_editing()
    choose(qtbot, page, 'Tides.mkv')
    until(qtbot, lambda: not page.background.busy())
    take_over(qtbot, videos, 'ep1.mp4', 'ep2.mp4')
    page.look()
    settled(qtbot, page)
    page.undo()
    settled(qtbot, page)
    page.save_all()
    settled(qtbot, page)
    assert not (guard.root / 'Library' / 'ep1.mp4').exists() and state(page, 'ep1.mp4') == 'failed' and page.edits


@pytest.mark.parametrize('damage', ['another video', 'nothing to read'])
def test_a_copy_that_is_of_no_use_any_more_makes_room_for_a_new_one(qtbot, page, videos, guard, damage):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    saved(qtbot, page)
    copy = guard.root / 'Library' / 'beach.mp4'
    choose(qtbot, page, 'Tides.mkv')
    moved(qtbot, copy, videos.parent / 'away.mp4')
    make_clip(copy, seconds=4) if damage == 'another video' else copy.write_bytes(b'x' * 5000)
    theirs = copy.read_bytes()
    page.look()
    settled(qtbot, page)
    edit(qtbot, page, 'beach.mp4', year='2020')
    saved(qtbot, page)
    assert not page.edits and copy.read_bytes() == theirs and in_library(guard) == ['beach (1).mp4', 'beach.mp4']


def test_a_copy_on_a_drive_that_is_off_is_said_before_there_is_a_second_one(qtbot, page, videos, guard, monkeypatch):
    from tools.library import copies
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    saved(qtbot, page)
    copy = guard.root / 'Library' / 'beach.mp4'
    choose(qtbot, page, 'Tides.mkv')
    moved(qtbot, copy, videos.parent / 'away.mp4')
    monkeypatch.setattr(copies, '_drive_is_there', lambda _path: False)
    page.look()
    settled(qtbot, page)
    edit(qtbot, page, 'beach.mp4', year='2020')
    saved(qtbot, page)
    assert page.edits and in_library(guard) == [] and texts.COPY_AWAY.format(name='beach.mp4') in page.panel.form.problem.words.text()
    saved(qtbot, page)
    assert not page.edits and in_library(guard) == ['beach.mp4']


def test_a_rename_before_the_answer_takes_the_offer_along(qtbot, page, ctx, videos, guard, crash):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    saved(qtbot, page)
    copy = guard.root / 'Library' / 'beach.mp4'
    page.forget_folder(page.places[0])
    filled(qtbot, page, copy.parent)
    edit(qtbot, page, 'beach.mp4', year='2020')
    crash(page)
    page.shutdown()
    second = another(qtbot, ctx)
    second.look()
    settled(qtbot, second)
    second.rename_files([(line(second, copy), 'Sea.mp4')])
    settled(qtbot, second)
    second.notes.back.click()
    settled(qtbot, second)
    assert second.edits.all == {logic.key_of(copy.with_name('Sea.mp4')): {'year': '2020'}}
    second.shutdown()


@pytest.fixture
def twice(qtbot, page, videos, guard):
    """beach.mp4 has a copy, and the copy's folder is in the list too: two lines, one file."""
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    saved(qtbot, page)
    filled(qtbot, page, guard.root / 'Library')
    return videos / 'beach.mp4', guard.root / 'Library' / 'beach.mp4'


def type_title(qtbot, page, path, title):
    page.list.choose(logic.key_of(path))
    settled(qtbot, page)
    page.edit()
    page.panel.form.boxes['title'].setText(title)


def test_of_two_lines_with_different_words_for_one_file_none_is_lost(qtbot, page, twice, guard):
    source, copy = twice
    type_title(qtbot, page, copy, 'One')
    type_title(qtbot, page, source, 'Two')
    page.save_all()
    settled(qtbot, page)
    assert tags.read(copy).title == 'Two' and list(page.edits.all.values()) == [{'title': 'One'}] and page.failed == {logic.key_of(copy)}


def test_renaming_never_drops_the_edits_of_the_other_line(qtbot, page, twice, guard):
    source, copy = twice
    type_title(qtbot, page, copy, 'One')
    page.list.choose(logic.key_of(source))
    settled(qtbot, page)
    page.names.rename()
    window = page.names.window
    window.pattern._pick('title')
    until(qtbot, lambda: bool(window.shown))
    assert [found.new for found in window.shown] == [texts.STAYS_UNSAVED]
    window.reject()
    page.rename_files([(line(page, source), 'Sea.mp4')])                # and if it is renamed all the same, they go along
    settled(qtbot, page)
    assert in_library(guard) == ['Sea.mp4'] and page.edits.of(logic.key_of(copy.with_name('Sea.mp4'))) == {'title': 'One'}


def test_what_the_page_did_while_the_folders_were_looked_through_stays(qtbot, page, videos, guard, monkeypatch):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    saved(qtbot, page)
    goes_on, real = [], logic.look

    def held(*args, **options):
        found = real(*args, **options)
        while not goes_on:
            time.sleep(0.01)
        return found
    monkeypatch.setattr(logic, 'look', held)
    page.look()
    qtbot.wait(50)
    page.use_original(True)
    goes_on.append(True)
    settled(qtbot, page)
    assert line(page, videos / 'beach.mp4').now.path == videos / 'beach.mp4'
    edit(qtbot, page, 'beach.mp4', title='Other')
    saved(qtbot, page)
    assert in_library(guard) == ['beach (1).mp4', 'beach.mp4'] and tags.read(guard.root / 'Library' / 'beach.mp4').title == 'Sea'


def test_long_numbers_are_not_cut_by_another_edit(qtbot, page, videos, guard, tmp_path):
    tags.write(videos / 'beach.mp4', tmp_path / 'x.mp4', {'season': 20240, 'episode': 20240115, 'title': 'T' * 1200})
    os.replace(tmp_path / 'x.mp4', videos / 'beach.mp4')
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', show='News')
    assert page.edits.of(page.chosen().key) == {'show': 'News'}
    saved(qtbot, page)
    found = tags.read(guard.root / 'Library' / 'beach.mp4')
    assert (found.season, found.episode, len(found.title), found.show) == (20240, 20240115, 1200, 'News')


def test_a_cover_is_not_dropped_for_the_next_videos_one(qtbot, page, videos, tmp_path, monkeypatch):
    from tools.library import pasted
    filled(qtbot, page, videos)
    picture(tmp_path)
    real = pasted.cover
    monkeypatch.setattr(pasted, 'cover', lambda source: time.sleep(0.3) or real(source))
    for name in ('beach.mp4', 'Tides.mkv'):
        page.list.choose(logic.key_of(videos / name))
        until(qtbot, lambda name=name: page.opened is not None and page.opened.path.name == name)
        page.edit()
        page.panel.form.picked.emit(tmp_path / 'cover.jpg')
    settled(qtbot, page)
    assert [list(draft) for draft in page.edits.all.values()] == [['cover'], ['cover']]


def test_edits_taken_back_before_their_turn_are_not_saved(qtbot, page, videos, guard, monkeypatch):
    filled(qtbot, page, videos)
    for name in ('beach.mp4', 'tape.avi'):
        edit(qtbot, page, name, year='2001')
    real = save.to_copy
    monkeypatch.setattr(save, 'to_copy', lambda *args, **options: time.sleep(0.3) or real(*args, **options))
    page.save_all()
    page.drop_edits([logic.key_of(videos / 'tape.avi')])
    settled(qtbot, page)
    assert in_library(guard) == ['beach.mp4'] and not page.edits


def test_an_edit_for_a_copy_can_be_saved_when_the_original_is_gone(qtbot, page, videos, guard):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'tape.avi', title='Cassette')
    saved(qtbot, page)
    edit(qtbot, page, 'tape.avi', year='1999')
    choose(qtbot, page, 'Tides.mkv')
    until(qtbot, lambda: not page.background.busy())
    moved(qtbot, videos / 'tape.avi', videos.parent / 'tape.avi')
    page.look()
    settled(qtbot, page)
    page.save_all()
    settled(qtbot, page)
    found = tags.read(guard.root / 'Library' / 'tape.avi')
    assert (found.title, found.year) == ('Cassette', '1999') and in_library(guard) == ['tape.avi'] and not page.edits


def test_another_output_folder_does_not_lose_the_earlier_details(qtbot, page, ctx, videos, guard, tmp_path):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    saved(qtbot, page)
    ctx.settings.set('output_root', str(tmp_path / 'Other'))
    page.look()
    settled(qtbot, page)
    edit(qtbot, page, 'beach.mp4', year='2020')
    saved(qtbot, page)
    found = tags.read(tmp_path / 'Other' / 'Library' / 'beach.mp4')
    assert (found.title, found.year) == ('Sea', '2020') and tags.read(guard.root / 'Library' / 'beach.mp4').year != '2020'


# ----- names, numbers, the list -----

def test_names_are_tidied_after_a_look_at_them(qtbot, page, videos, guard):
    before = snapshot(videos)
    os.replace(videos / 'beach.mp4', videos / 'Coast.S01E05.The.Beach.1080p.WEB.mp4')
    os.replace(videos / 'tape.avi', videos / 'Holiday 2019.avi')
    filled(qtbot, page, videos)
    page.names.tidy(many=True)
    window = page.names.window
    lines = {line.file: line for line in window.shown}
    assert set(lines) == {'Coast.S01E05.The.Beach.1080p.WEB.mp4', 'Holiday 2019.avi'} and not page.edits
    assert lines['Holiday 2019.avi'].sure is False and texts.GUESS in window.list.topLevelItem(window.shown.index(lines['Holiday 2019.avi'])).toolTip(2)
    assert window.main.text() == texts.APPLY.format(count=1)                    # the guess has no tick
    window.none_key.click()
    assert not window.main.isEnabled()
    window.all_key.click()
    window.main.click()
    assert {draft['title'] for draft in page.edits.all.values()} == {'The Beach', 'Holiday'} and len(page.list.videos()) == 2
    assert sorted(snapshot(videos).values()) == sorted(before.values()) and not (guard.root / 'Library').exists()
    page.undo()
    assert not page.edits


def test_what_changes_is_said_shortly():
    from tools.library.windows import said
    assert said({'title': 'Tides', 'season': '1', 'episode': '2'}, {'title': 'x', 'season': '', 'episode': ''}) == ('Title: x', 'Title: Tides  ·  S01E02')
    assert said({'title': '', 'episode': '112'}, {'title': 'x', 'episode': '3'}) == ('Title: x  ·  Episode: 3', 'Title: empty  ·  Episode: 112')
    assert said({'year': '2020'}, {})[0] == 'Empty'


def test_no_words_are_cut_off_in_the_windows(qtbot, in_language, app_look, tmp_path):
    from app.window import MINIMUM_SIZE, MainWindow
    from tests.test_layout import cut_off
    from tools.library.tests.scenes import SCENES
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(*MINIMUM_SIZE)
    window.show()
    for scene in ('library-tidy', 'library-number', 'library-rename', 'library-rename-reading'):
        made = SCENES[scene](window, tmp_path)
        qtbot.wait(30)
        assert made.width() <= MINIMUM_SIZE[0] and made.height() <= MINIMUM_SIZE[1] and cut_off(made) == [], scene
        made.close()


def test_find_and_replace_waits_for_a_look(qtbot, page, videos):
    filled(qtbot, page, videos)
    page.names.tidy(many=True)
    window = page.names.window
    window.clean.setChecked(False)
    window.fill.setChecked(False)
    assert not window.shown and window.hint.isVisible()
    window.find.setText('tid')
    window._go()                                            # Enter at once: first it is shown
    assert window.isVisible() and [line.new for line in window.shown] == [texts.FIELD_IS.format(field='Title', value='es')]
    window.replace.setText('Rid')
    window.look()
    window._go()
    assert list(page.edits.all.values()) == [{'title': 'Rides'}]


def test_episodes_are_numbered_in_the_order_of_the_list(qtbot, page, videos):
    for number in (10, 2, 1):
        shutil.copy(videos / 'beach.mp4', videos / f'part {number}.mp4')
    filled(qtbot, page, videos)
    page.list.sortByColumn(page_module.table.COLUMNS.index('title'), Qt.SortOrder.AscendingOrder)
    choose_these(page, 'part 1.mp4', 'part 2.mp4', 'part 10.mp4', 'tape.avi')
    page.names.number()
    window = page.names.window
    assert texts.NUMBER_LEFT_OUT.format(count=1) in window.note.text()
    window.first.setValue(5)
    window.main.click()
    videos_ = page.list.model().videos
    assert [(videos_[key].path.name, draft) for key, draft in page.edits.all.items()] == [
        ('part 1.mp4', {'episode': '5'}), ('part 2.mp4', {'episode': '6'}), ('part 10.mp4', {'episode': '7'})]
    page.undo()
    assert not page.edits


def test_only_the_apps_own_files_are_renamed(qtbot, page, videos, guard):
    before = snapshot(videos)
    filled(qtbot, page, videos)
    edit(qtbot, page, 'Tides.mkv', title='Storm: part 1')
    saved(qtbot, page)
    page.list.selectAll()
    page.names.rename()
    window = page.names.window
    until(qtbot, lambda: len(window.shown) == 3)
    assert [(line.file, line.new) for line in window.shown if line.value] == [('Tides.mkv', 'Coast - S01E02 - Storm - part 1.mkv')]
    assert [line.new for line in window.shown if not line.value] == [texts.STAYS_ORIGINAL] * 2
    window.main.click()
    settled(qtbot, page)
    assert in_library(guard) == ['Coast - S01E02 - Storm - part 1.mkv'] and snapshot(videos) == before
    video = next(video for video in page.list.model().videos.values() if video.path.name == 'Tides.mkv')
    assert video.now.path.name == 'Coast - S01E02 - Storm - part 1.mkv' and state(page, 'Tides.mkv') == 'saved'
    page.look()
    settled(qtbot, page)
    edit(qtbot, page, 'Tides.mkv', year='2030')
    saved(qtbot, page)
    assert in_library(guard) == ['Coast - S01E02 - Storm - part 1.mkv']             # still the same copy


def test_a_renamed_file_that_is_in_the_list_itself_stays_there(qtbot, page, videos, guard):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'beach.mp4', title='Sea')
    saved(qtbot, page)
    copy = guard.root / 'Library' / 'beach.mp4'
    page.forget_folder(page.places[0])
    filled(qtbot, page, copy)
    page.list.selectAll()
    page.names.rename()
    window = page.names.window
    window.pattern._pick('title')
    until(qtbot, lambda: bool(window.shown))
    window.main.click()
    settled(qtbot, page)
    assert page.places == [str(copy.with_name('Sea.mp4'))] and [video.path.name for video in page.list.videos()] == ['Sea.mp4'] and not page.missing
    assert page.setting('file_names') == 'title'


def test_the_list_is_saved_as_a_file(qtbot, page, videos, guard):
    said = []
    page.ctx.bus.message.connect(said.append)
    filled(qtbot, page, videos)
    page.names.save_list()
    until(qtbot, lambda: bool(said))
    text = (guard.root / 'Library' / 'Library list.csv').read_text('utf-8-sig')
    assert said == [texts.CSV_SAVED.format(name='Library list.csv')] and len(text.splitlines()) == 5 and 'Tides' in text


def test_the_menus_offer_all_of_it(qtbot, page, videos):
    filled(qtbot, page, videos)
    page._fill_more()
    words = [action.text() for action in page.more.menu.actions()]
    assert {texts.TIDY, texts.NUMBER, texts.RENAME, texts.SAVE_LIST, texts.SAVE_ALL_NONE} <= set(words)
    choose(qtbot, page, 'Tides.mkv')
    menu = page._menu(page.list.visualRect(page.list.currentIndex()).center())
    assert isinstance(menu, QMenu) and {texts.TIDY, texts.NUMBER, texts.RENAME} <= {action.text() for action in menu.actions()}
    menu.close()


# ----- from video to video, covers -----

def test_ctrl_down_goes_to_the_same_box_of_the_next_video_that_has_one(qtbot, page, videos):
    filled(qtbot, page, videos)
    page.list.sortByColumn(page_module.table.COLUMNS.index('file'), Qt.SortOrder.AscendingOrder)
    assert [video.path.name for video in page.list.model().shown] == ['beach.mp4', 'broken.mp4', 'tape.avi', 'Tides.mkv']
    form = edit(qtbot, page, 'beach.mp4', show='Summer')
    form.boxes['show'].setFocus()
    QTest.keyClick(form.boxes['show'], Qt.Key.Key_Down, Qt.KeyboardModifier.ControlModifier)       # past the broken one, and past the AVI, which has no place for a show
    settled(qtbot, page)
    until(qtbot, lambda: page.chosen().path.name == 'Tides.mkv' and form.isVisible() and page._go_on is None)
    assert form.boxes['show'].hasFocus() and form.boxes['show'].selectedText() == 'Coast' and len(page.edits.all) == 1
    form.step.emit(1, 'show')
    assert page.chosen().path.name == 'Tides.mkv'                   # the last one
    form.step.emit(-1, 'title')
    settled(qtbot, page)
    until(qtbot, lambda: page.chosen().path.name == 'tape.avi' and form.isVisible() and page._go_on is None)
    assert form.boxes['title'].hasFocus()


def test_a_cover_is_pasted_and_dropped(qtbot, page, videos, tmp_path):
    filled(qtbot, page, videos)
    form = edit(qtbot, page, 'beach.mp4')
    key, image = page.chosen().key, QImage(30, 40, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.red)
    QGuiApplication.clipboard().setImage(image)
    form.boxes['title'].setFocus()
    QTest.keyClick(form.boxes['title'], Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    settled(qtbot, page)
    assert page.edits.of(key)['cover'].size == (30, 40) and form.take_out.isVisible() and page.list.model().seen(page.chosen()).cover
    from PIL import Image
    Image.new('RGB', (50, 60), 'blue').save(tmp_path / 'web.webp')
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(tmp_path / 'web.webp'))])
    event = QDropEvent(QPointF(5, 5), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    form.dropEvent(event)
    settled(qtbot, page)
    assert page.edits.of(key)['cover'].size == (50, 60)
    page.undo()
    assert page.edits.of(key)['cover'].size == (30, 40)
    QGuiApplication.clipboard().setText('no picture')
    form.paste_key.click()
    assert form.wrong['cover'].words.text() == texts.NOTHING_COPIED
    QGuiApplication.clipboard().clear()


@pytest.mark.filterwarnings('ignore::DeprecationWarning')
def test_a_drop_that_is_no_picture_is_the_windows(qtbot, page, videos):
    from PySide6.QtGui import QDragEnterEvent
    filled(qtbot, page, videos)
    form = edit(qtbot, page, 'beach.mp4')
    for name, taken in (('a.mp4', False), ('a.heic', True)):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(videos / name))])
        event = QDragEnterEvent(QPoint(5, 5), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        form.dragEnterEvent(event)
        assert event.isAccepted() is taken


# ----- many files, and nothing read twice -----

def test_the_lists_pictures_ask_ffprobe_nothing(qtbot, page, videos, monkeypatch):
    filled(qtbot, page, videos)
    until(qtbot, lambda: not page.background.busy())
    page.pictures._made.clear()
    asked = []
    monkeypatch.setattr(media, 'read', lambda path, **_more: asked.append(path))
    page.list.viewport().repaint()
    until(qtbot, lambda: page.background.busy() or len(page.pictures._made) >= 3)
    until(qtbot, lambda: not page.background.busy())
    made = [picture_ for picture_, _cover in page.pictures._made.values()]
    assert not asked and len(made) == 3 and all(picture_ is not None for picture_ in made)


@pytest.mark.alone
def test_three_thousand_videos_are_edited_tidied_and_noted_quickly(qtbot, page, tmp_path, monkeypatch):
    names = [f'Coast.S{1 + number // 100:02}E{1 + number % 100:02}.Part {number}.1080p.WEB.mp4' for number in range(3000)]
    lines = [logic.Video(tmp_path / 'v' / name, size=5, changed=1, ready=True, codec='h264', width=640, height=360, seconds=5) for name in names]
    page.places, page._looked_at = [str(tmp_path / 'v')], time.monotonic()
    model = page.list.model()
    monkeypatch.setattr(page.pictures, 'of', lambda _video: (None, False))
    model.videos = {line.key: line for line in lines}
    page.list.arrange()
    page._refresh()
    slowest = [0.0, '']

    def quick(what, do, most):
        began = time.perf_counter()
        do()
        page.list.viewport().repaint()
        slowest[:] = max(slowest, [time.perf_counter() - began, what])
        assert time.perf_counter() - began < most, what
    quick('all chosen', page.list.selectAll, 1)
    quick('the form', page.edit, 1)
    quick('typing', lambda: page.panel.form.boxes['year'].setText('2001'), 1)
    assert len(page.edits.all) == 3000
    quick('undo', page.undo, 1.5)
    quick('names', lambda: page.names.tidy(many=True), 3)
    assert len(page.names.window.shown) == 3000
    quick('their edits', page.names.window.main.click, 2)
    assert page.edits.of(lines[250].key) == {'title': 'Part 250', 'show': 'Coast', 'season': '3', 'episode': '51'}
    quick('sorted', lambda: page.list.sortByColumn(page_module.table.COLUMNS.index('show'), Qt.SortOrder.DescendingOrder), 2)
    quick('only those', lambda: page.which.choose('unsaved'), 2)
    quick('the same titles', lambda: page.which.choose('same_title'), 2)
    quick('noted', page.notes.write, 1)
    until(qtbot, lambda: len(notes()) == 1 and notes()[0].stat().st_size > 100_000)


def test_every_original_keeps_its_bytes_whatever_is_done_on_the_page(qtbot, page, videos, guard, monkeypatch, tmp_path):
    """The whole round on the page as it is shipped, and at the end the folder is what it was: names, bytes and dates."""
    before, dates = snapshot(videos), {path.name: os.stat(path).st_mtime_ns for path in videos.iterdir()}
    filled(qtbot, page, videos)
    page.list.selectAll()
    page.edit()
    page.panel.form.boxes['show'].setText('Coast')
    page.panel.form.boxes['year'].setText('2001')
    saved(qtbot, page)
    page.names.number(many=True)
    page.names.window.main.click()
    page.save_all()
    settled(qtbot, page)
    page.list.selectAll()
    page.names.rename()
    until(qtbot, lambda: bool(page.names.window.shown))
    page.names.window._go()
    settled(qtbot, page)
    page.names.save_list()
    picture(tmp_path)
    form = edit(qtbot, page, 'beach.mp4')
    form.picked.emit(tmp_path / 'cover.jpg')
    settled(qtbot, page)
    saved(qtbot, page)
    until(qtbot, lambda: not page.ctx.jobs.active())
    assert snapshot(videos) == before and {path.name: os.stat(path).st_mtime_ns for path in videos.iterdir()} == dates
    line = next(video for video in page.list.model().videos.values() if video.path.name == 'beach.mp4')
    assert any(name.endswith('.csv') for name in in_library(guard)) and tags.read(line.now.path).cover and line.now.path.is_relative_to(guard.root)
