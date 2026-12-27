"""The page with small made-up videos: list, search, look inside, edit, save into a copy or the original, and take it back."""
import os
import shutil
import threading
import time

import pytest
from PySide6.QtCore import QCoreApplication, QPoint, Qt
from PySide6.QtGui import QColor, QImage, QRegion
from PySide6.QtWidgets import QWidget
from shiboken6 import delete, isValid

from conftest import make_clip, snapshot
from core import media, safety, tags, theme
from core.errors import Cancelled, MultitoolError
from core.tags import save
from tests.test_originals import Bin
from tools.library import logic, texts, work
from tools.library import ui as page_module
from tools.library.parts import CoverView


@pytest.fixture(scope='module')
def clips(tmp_path_factory):
    folder = tmp_path_factory.mktemp('clips')
    plain = make_clip(folder / 'plain.mkv', seconds=2)
    tags.write(plain, folder / 'Tides.mkv', {'title': 'Tides', 'show': 'Coast', 'season': 1, 'episode': 2, 'year': '2023'})
    make_clip(folder / 'beach.mp4', seconds=2)
    make_clip(folder / 'tape.avi', seconds=1)
    plain.unlink()
    (folder / 'broken.mp4').write_bytes(b'nothing' * 500)
    return folder


@pytest.fixture
def videos(clips, tmp_path):
    return shutil.copytree(clips, tmp_path / 'Videos & more')


@pytest.fixture
def page(qtbot, ctx, monkeypatch, tmp_path):
    monkeypatch.setattr(save, 'TO_ORIGINALS', True)
    monkeypatch.setattr(safety, 'move_to_trash', Bin(tmp_path / 'Bin'))
    monkeypatch.setattr(page_module, 'confirm', lambda *args, **options: True)
    made = page_module.LibraryPage(ctx)
    qtbot.addWidget(made)
    made.resize(1200, 700)
    made.show()
    yield made
    made.shutdown()


def settled(qtbot, page):
    qtbot.waitUntil(lambda: page.looking is None and page.saving is None and not page._gather.isActive()
                    and not any(key[0] == 'open' for key in page.background._wanted), timeout=20000)


def filled(qtbot, page, *paths):
    page.accept_files([str(path) for path in paths])
    settled(qtbot, page)
    return page


def renamed(qtbot, folder, name):
    """Windows allows it only when nobody reads a file in there, and a picture may still be loading."""
    def tried():
        try:
            folder.rename(name)
        except PermissionError:
            return False
        return True
    qtbot.waitUntil(tried, timeout=20000)


def choose(qtbot, page, name):
    page.list.choose(next(video.key for video in page.list.model().shown if video.path.name == name))
    settled(qtbot, page)
    return page.panel


def shown(page):
    return [video.name for video in page.list.model().shown]


def edit(qtbot, page, name, **words):
    choose(qtbot, page, name)
    page.edit()
    for field, text in words.items():
        page.panel.form.boxes[field].setText(text)
    return page.panel.form


# ----- the list -----

def test_a_folder_becomes_a_list(qtbot, page, videos):
    assert page.empty.isVisible() and not page.middle.isVisible() and not page.tools.isVisible()
    before = snapshot(videos)
    filled(qtbot, page, videos)
    assert not page.empty.isVisible() and sorted(shown(page)) == ['Tides', 'beach', 'broken', 'tape']
    assert page.count.text().startswith('4 videos') and page.chosen() is not None and snapshot(videos) == before
    assert page.ctx.settings.section('library', logic.DEFAULTS)['places'] == [str(videos)]
    known = logic.Known().load()
    assert {video.path.name for video in known.values()} == {'Tides.mkv', 'beach.mp4', 'tape.avi'}      # a broken one is tried again


def test_the_next_start_reads_only_what_changed(qtbot, page, ctx, videos, monkeypatch):
    filled(qtbot, page, videos)
    read = []
    real = logic.read_video
    monkeypatch.setattr(logic, 'read_video', lambda path, cancel=None: read.append(path.name) or real(path, cancel))
    os.utime(videos / 'beach.mp4', (1, 1))
    second = page_module.LibraryPage(ctx)
    qtbot.addWidget(second)
    second.show()
    second.shown()
    settled(qtbot, second)
    second.shutdown()
    assert sorted(shown(second)) == ['Tides', 'beach', 'broken', 'tape'] and {'beach.mp4', 'broken.mp4'} <= set(read) and 'tape.avi' not in read


def test_searching_and_nothing_found(qtbot, page, videos):
    filled(qtbot, page, videos)
    page.search.setText('coast 2023')
    qtbot.waitUntil(lambda: shown(page) == ['Tides'])
    assert page.count.text() == '1 of 4 videos'
    page.search.setText('penguins')
    qtbot.waitUntil(lambda: shown(page) == [])
    assert 'penguins' in page.hint.text() and page.hint.isVisible()
    page.search.setFocus()
    qtbot.keyClick(page.search, Qt.Key.Key_Escape)
    qtbot.waitUntil(lambda: len(shown(page)) == 4)


def test_an_empty_folder_says_so(qtbot, page, tmp_path):
    (tmp_path / 'Empty').mkdir()
    filled(qtbot, page, tmp_path / 'Empty')
    assert page.hint.text() == texts.NO_VIDEOS and page.hint.isVisible()


def test_a_missing_folder_is_said_and_its_videos_stay(qtbot, page, videos, tmp_path):
    filled(qtbot, page, videos)
    renamed(qtbot, videos, tmp_path / 'Unplugged')
    page.look()
    settled(qtbot, page)
    assert page.missing_box.isVisible() and videos.name in page.missing_words.words.text()
    assert len(shown(page)) == 4 and all(video.away for video in page.list.model().shown)
    assert not page.panel.look.isHidden()
    (tmp_path / 'Unplugged').rename(videos)
    page.look()
    settled(qtbot, page)
    assert not page.missing_box.isVisible() and len(shown(page)) == 4


def test_a_folder_can_be_taken_off_the_list(qtbot, page, videos):
    before = snapshot(videos)
    filled(qtbot, page, videos)
    page._fill_folders()
    assert [action.text().replace('&&', '&') for action in page.folders.menu.actions()][0].endswith(videos.name)
    page.forget_folder(str(videos))
    settled(qtbot, page)
    assert page.empty.isVisible() and not shown(page) and snapshot(videos) == before


def test_a_single_video_can_be_handed_over(qtbot, page, videos):
    filled(qtbot, page, videos / 'tape.avi')
    assert shown(page) == ['tape'] and page.chosen().path.name == 'tape.avi'
    filled(qtbot, page, videos)
    page.accept_files([str(videos / 'beach.mp4')])
    assert page.chosen().path.name == 'beach.mp4' and page.places == [str(videos)]
    (videos / 'notes.txt').write_text('x')
    assert page.accept_files([str(videos / 'notes.txt')])


def test_thousands_of_videos_stay_quick(qtbot, page, tmp_path):
    model = page.list.model()
    model.videos = {video.key: video for video in (
        logic.Video(tmp_path / f'{number}.mp4', number, ready=True, away=True, title=f'Title {number}', show='Show', season=number % 9, episode=number)
        for number in range(8000))}
    page.places = [str(tmp_path)]
    page.list.arrange()
    page.list.selectAll()
    began = time.perf_counter()
    page.search.setText('title 79')
    page._search()
    page.search.clear()
    page._search()
    page.list.arrange()
    assert time.perf_counter() - began < 3 and len(shown(page)) == 8000


# ----- one video -----

def test_what_is_inside_and_convert(qtbot, page, videos):
    sent = []
    page.ctx.bus.tools = [type('Spec', (), {'id': 'convert', 'name': 'Convert', 'accepts': ('video',)})()]
    page.ctx.bus.offers = lambda target: True
    page._send = sent.append
    filled(qtbot, page, videos)
    panel = choose(qtbot, page, 'Tides.mkv')

    def said():
        words = ' '.join(label.text() for label in panel.look.findChildren(page_module.label('').__class__) if label.isVisible())
        assert 'Coast, season 1, episode 2' in words and texts.MAY_NOT_PLAY['phone'] in words and texts.PLAYS['tv'] in words
    qtbot.waitUntil(said, timeout=5000)         # Qt shows new parts one turn later
    panel.look.convert.emit()
    assert sent == ['convert']


def test_a_broken_file_says_why_and_offers_no_editing(qtbot, page, videos):
    filled(qtbot, page, videos)
    choose(qtbot, page, 'broken.mp4')
    page.edit()
    assert page.opened is None and page.panel.parts.currentWidget() is page.panel.look


def test_several_chosen_videos(qtbot, page, videos):
    filled(qtbot, page, videos)
    page.list.selectAll()
    assert page.chosen() is None and page.opened is None
    page.edit()
    assert page.panel.parts.currentWidget() is page.panel.look


# ----- editing -----

def test_a_copy_gets_the_details(qtbot, page, videos, guard):
    before = snapshot(videos)
    filled(qtbot, page, videos)
    form = edit(qtbot, page, 'beach.mp4', title='Beach', year='2021', show='Summer', season='1', episode='3')
    assert form.save_copy.isEnabled() and page.has_unsaved()
    form.copy.emit()
    settled(qtbot, page)
    copy = guard.root / 'Library' / 'beach.mp4'
    found = tags.read(copy)
    assert (found.title, found.year, found.show, found.season, found.episode) == ('Beach', '2021', 'Summer', 1, 3)
    assert snapshot(videos) == before and not page.has_unsaved() and page.panel.parts.currentWidget() is page.panel.look
    assert page.outcomes[page.chosen().key].saved.path == copy


def test_the_original_is_changed_only_after_a_yes_and_can_be_put_back(qtbot, page, videos, monkeypatch):
    before = snapshot(videos)
    filled(qtbot, page, videos)
    form = edit(qtbot, page, 'Tides.mkv', title='Tides and storms')
    monkeypatch.setattr(page_module, 'confirm', lambda *args, **options: False)
    form.original.emit()
    assert page.saving is None and snapshot(videos) == before and page.has_unsaved()
    monkeypatch.setattr(page_module, 'confirm', lambda *args, **options: True)
    form.original.emit()
    settled(qtbot, page)
    assert tags.read(videos / 'Tides.mkv').title == 'Tides and storms' and 'Tides and storms' in shown(page)
    assert page.opened.change is not None and {**snapshot(videos), 'Tides.mkv': ''} == {**before, 'Tides.mkv': ''}
    page.put_back()
    settled(qtbot, page)
    assert snapshot(videos) == before and 'Tides' in shown(page) and page.outcomes[page.chosen().key].kind == work.BACK


@pytest.mark.parametrize('kind', ['copy', 'original'])
def test_a_failure_is_said_and_nothing_typed_is_lost(qtbot, page, videos, monkeypatch, kind):
    before = snapshot(videos)
    filled(qtbot, page, videos)
    form = edit(qtbot, page, 'Tides.mkv', title='Other')

    def fail(*args, **options):
        raise MultitoolError('The drive is full.')
    monkeypatch.setattr(save, f'to_{kind}', fail)
    getattr(form, kind).emit()
    settled(qtbot, page)
    assert form.isVisible() and form.boxes['title'].text() == 'Other' and form.problem.isVisible()
    assert texts.FAILED[kind] in form.problem.words.text() and 'The drive is full.' in form.problem.words.text()
    assert snapshot(videos) == before and form.save_copy.isEnabled()


def test_stop_leaves_the_original(qtbot, page, videos, monkeypatch):
    before = snapshot(videos)
    filled(qtbot, page, videos)
    form = edit(qtbot, page, 'Tides.mkv', title='Other')

    def slow(path, changes, guard, output, *, cancel, moved):
        while True:
            moved(0.4)
            cancel.check()
            time.sleep(0.01)
    monkeypatch.setattr(save, 'to_original', slow)
    form.original.emit()
    qtbot.waitUntil(lambda: page.panel.working.percent.text() == '40%')
    page.list.choose(next(video.key for video in page.list.model().shown if video.path.name == 'beach.mp4'))
    assert page.panel.parts.currentWidget() is not page.panel.working           # another video can be looked at meanwhile
    page.list.choose(page.saving.key)
    page.panel.working.stop.emit()
    settled(qtbot, page)
    assert snapshot(videos) == before and form.isVisible() and form.boxes['title'].text() == 'Other'
    assert form.problem.words.text() == texts.STOPPED['original']


def test_what_was_typed_waits_while_another_video_is_looked_at(qtbot, page, videos, monkeypatch):
    filled(qtbot, page, videos)
    edit(qtbot, page, 'Tides.mkv', title='Half ty')
    choose(qtbot, page, 'beach.mp4')
    assert page.panel.parts.currentWidget() is page.panel.look
    choose(qtbot, page, 'Tides.mkv')
    assert page.panel.form.boxes['title'].text() == 'Half ty'
    monkeypatch.setattr(page_module, 'confirm', lambda *args, **options: False)
    assert not page.can_close()
    page.panel.cancel.click()
    assert not page.has_unsaved() and page.can_close() and page.panel.parts.currentWidget() is page.panel.look


def test_only_what_the_file_can_hold_can_be_typed(qtbot, page, videos):
    filled(qtbot, page, videos)
    form = edit(qtbot, page, 'tape.avi', title='Tape')
    assert {name for name, box in form.boxes.items() if box.isEnabled()} == {'title', 'year'} and not form.choose.isEnabled()
    assert 'AVI' in form.note.text()
    form.boxes['year'].setText('20')
    form.copy.emit()
    assert page.saving is None and form.problem.isVisible() and form.boxes['year'].property('error')


def test_a_cover_is_chosen_and_taken_out(qtbot, page, videos, tmp_path):
    from tests.tag_help import picture
    cover = picture(tmp_path)
    filled(qtbot, page, videos)
    form = edit(qtbot, page, 'beach.mp4')
    form.take_cover(tmp_path / 'cover.jpg')
    assert form.changes() == {'cover': cover}
    form.original.emit()
    settled(qtbot, page)
    assert not (page.outcomes.get(page.chosen().key) and page.outcomes[page.chosen().key].problem), page.outcomes
    assert tags.read(videos / 'beach.mp4').cover == cover and page.chosen().cover and media.read(videos / 'beach.mp4').covers
    page.edit()
    form.take_out.click()
    assert form.changes() == {'cover': None}
    (tmp_path / 'bad.jpg').write_bytes(b'no picture')
    form.take_cover(tmp_path / 'bad.jpg')
    assert form.problem.isVisible()


def test_what_went_wrong_has_room_for_all_its_lines_at_once(qtbot, app_look):
    from tools.library.form import Form
    form = Form()
    qtbot.addWidget(form)
    form.resize(350, 150)                   # far too low: what scrolls gives way, not these words
    form.show()
    qtbot.waitExposed(form)
    form.say('The app could not prove that picture and sound stay the same, so the original was left alone. ' * 2)
    QCoreApplication.processEvents()
    words = form.problem.words
    assert words.height() >= words.heightForWidth(words.width()) > 40


def test_nothing_offers_to_change_an_original_while_that_is_switched_off(qtbot, app_look):
    from tools.library.form import Form
    form = Form()
    qtbot.addWidget(form)
    form.show()
    assert save.TO_ORIGINALS is False
    assert not form.save_original.isVisibleTo(form) and form.save_copy.isVisibleTo(form)


@pytest.mark.parametrize('kind', ['copy', 'original'])
def test_the_log_says_why_the_proof_refused_and_names_no_file(qtbot, page, videos, monkeypatch, kind):
    from core import applog
    from core.proof import Unproven
    logged = []
    monkeypatch.setattr(applog, 'write', logged.append)

    def refuse(*args, **options):
        raise Unproven('reading', 'ffprobe complains differently')
    monkeypatch.setattr(save, f'to_{kind}', refuse)
    filled(qtbot, page, videos)
    form = edit(qtbot, page, 'Tides.mkv', title='Other')
    getattr(form, kind).emit()
    settled(qtbot, page)
    assert any('Refused: ffprobe complains differently' in line for line in logged)
    assert not any('Tides' in line for line in logged)


def test_the_form_says_that_all_cover_pictures_go_before_saving(qtbot, page, videos, tmp_path):
    from tests.tag_help import picture, with_pictures
    for name in ('cover.jpg', 'cover_land.jpg', 'small_cover.jpg'):
        picture(tmp_path, name)
    picture(tmp_path, 'new.jpg', 'blue')
    with_pictures(videos / 'Tides.mkv', videos / 'three.mkv', *(tmp_path / name for name in ('cover.jpg', 'cover_land.jpg', 'small_cover.jpg')))
    filled(qtbot, page, videos)
    form = edit(qtbot, page, 'three.mkv', title='Other')
    assert not form.heed.isVisible()                                    # the cover stays as it is
    form.take_cover(tmp_path / 'new.jpg')
    assert form.heed.isVisible() and form.heed.words.text() == texts.COVERS_REPLACED.format(count=3)
    form.take_out.click()
    assert form.heed.words.text() == texts.COVERS_OUT.format(count=3)
    choose(qtbot, page, 'beach.mp4')
    page.edit()
    form.take_cover(tmp_path / 'new.jpg')
    assert not form.heed.isVisible()


def test_a_file_with_two_names_is_said_before_the_original_is_changed(qtbot, page, videos, tmp_path, monkeypatch):
    """The new version takes one name; under the other one the old version stays."""
    asked = []
    monkeypatch.setattr(page_module, 'confirm', lambda _parent, _title, question, **_options: asked.append(question))
    try:
        os.link(videos / 'beach.mp4', tmp_path / 'second name.mp4')
    except OSError:
        pytest.skip('this drive has no hard links')
    filled(qtbot, page, videos)
    for name in ('beach.mp4', 'Tides.mkv'):
        edit(qtbot, page, name, title='Other').original.emit()
    assert [texts.OTHER_NAME in question for question in asked] == [True, False] and page.saving is None


def test_a_page_that_is_gone_while_a_file_is_read_does_no_harm(qtbot, ctx, videos, monkeypatch):
    """The app is closed while a slow drive still answers: the news then goes nowhere, but not into memory that is free."""
    reading, go_on, unexpected = threading.Event(), threading.Event(), []
    real = logic.read_video

    def slow(path, cancel=None):
        reading.set()
        assert go_on.wait(20)
        return real(path)
    monkeypatch.setattr(logic, 'read_video', slow)
    monkeypatch.setattr(threading, 'excepthook', unexpected.append)
    page = page_module.LibraryPage(ctx)
    page.accept_files([str(videos)])
    qtbot.waitUntil(reading.is_set)
    job, news = page.looking, [page.told, page.background._post]
    page.shutdown()
    delete(page)
    assert all(isValid(each) for each in news)
    go_on.set()
    job.thread.join(20)
    QCoreApplication.processEvents()
    assert not job.thread.is_alive() and isinstance(job.problem, (Cancelled, type(None))) and not unexpected


@pytest.mark.parametrize('scale', [1, 1.25, 1.5, 1.75, 2])
def test_the_empty_place_of_a_cover_has_all_four_edges(qtbot, app_look, scale):
    view = CoverView(96)
    qtbot.addWidget(view)
    side = round(96 * scale)
    image = QImage(side, side, QImage.Format.Format_RGB32)
    image.setDevicePixelRatio(scale)
    image.fill(QColor(theme.PALETTE['ground']))
    view.render(image, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
    middle, last = side // 2, side - 1
    assert {image.pixelColor(*at).name() for at in ((0, middle), (last, middle), (middle, 0), (middle, last))} == {theme.PALETTE['line']}
