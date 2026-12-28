"""The page: reading a file, showing what it tells, saving the clean copy."""
import pytest

from core import safety
from tools.private_info import logic, pictures, plain, texts
from tools.private_info.tests import samples
from tools.private_info.ui import PrivateInfoPage


@pytest.fixture
def page(qtbot, ctx):
    made = PrivateInfoPage(ctx)
    qtbot.addWidget(made)
    made.resize(1000, 700)
    made.show()
    return made


def settle(qtbot, page):
    qtbot.waitUntil(lambda: page.reading is None and not page.saving(), timeout=60_000)


def open_(qtbot, page, path):
    assert page.accept_files([path]) is None
    settle(qtbot, page)


def report(page):
    return page.alone.report


def rows(item):
    return [(item.child(row).text(0), item.child(row).text(1)) for row in range(item.childCount())]


def test_before_a_file(page):
    assert page.empty_words.text() == texts.DROP and not page.main.isEnabled()
    page.save()
    assert page.job is None


def test_a_photo_and_its_clean_copy(qtbot, tmp_path, page):
    open_(qtbot, page, samples.picture(tmp_path, 'photo.jpg'))
    lines = plain.lines(report(page).findings)
    assert page.tree.topLevelItemCount() == len(lines) > 3 and page.main.isEnabled()
    assert page.headline.text() == texts.FOUND_MANY.format(count=len(lines))
    shown = [page.tree.topLevelItem(row).text(0) for row in range(page.tree.topLevelItemCount())]
    assert texts.KINDS['place'] in shown and texts.KINDS['device'] in shown
    shown = [page.tree.topLevelItem(row).text(1) for row in range(page.tree.topLevelItemCount())]
    assert '3 February 2001, 04:05' in shown and '12.3456, −45.6789 (where it was made)' in shown
    page.save()
    settle(qtbot, page)
    assert page.alone.saved.parent == safety.output_folder() / 'Without private info'
    assert page.state.words.text() == texts.SAVED.format(name=page.alone.saved.name, same=texts.SAME_PICTURE)
    assert page.state.show_button.isVisibleTo(page)


def test_nothing_to_tell(qtbot, tmp_path, page):
    samples.plain().save(tmp_path / 'plain.png')
    open_(qtbot, page, tmp_path / 'plain.png')
    assert page.headline.text() == texts.FOUND_NONE and not page.main.isEnabled()
    assert not page.tree.isVisibleTo(page) and page.main.toolTip() == texts.NOTHING_TO_REMOVE


def test_a_kind_that_cannot_be_looked_at_fully(qtbot, tmp_path, page):
    open_(qtbot, page, samples.stream(tmp_path))
    assert not report(page).findings and page.headline.text() == texts.FOUND_NONE_PARTIAL
    assert page.note_line.isVisibleTo(page) and texts.PARTIAL_NOTE in page.note_line.text() and page.main.isEnabled()
    page.save()
    settle(qtbot, page)
    assert page.state.words.text() == texts.SAVED_PARTIAL.format(name=page.alone.saved.name, same=texts.SAME_STREAMS)


def test_data_that_cannot_be_read_is_listed(qtbot, tmp_path, page):
    open_(qtbot, page, samples.camera_box(samples.film(tmp_path)))
    says = [page.tree.topLevelItem(row).text(1) for row in range(page.tree.topLevelItemCount())]
    assert texts.UNREAD_PLAIN in says and not any('CAMx' in one for one in says) and page.headline.text() != texts.FOUND_NONE
    page.save()
    settle(qtbot, page)
    assert not page.problem and b'SN-ZZ-4815162342' not in page.alone.saved.read_bytes()


def test_a_file_that_cannot_be_read(qtbot, tmp_path, page):
    (tmp_path / 'bad.jpg').write_bytes(b'no')
    open_(qtbot, page, tmp_path / 'bad.jpg')
    assert page.state.words.text() == texts.NOT_READABLE.format(name='bad.jpg') and not page.entries


@pytest.mark.parametrize('kind', ['photo', 'film'])
def test_a_file_that_was_moved_away_is_not_called_damaged(qtbot, tmp_path, page, kind):
    path = samples.picture(tmp_path, 'photo.jpg') if kind == 'photo' else samples.film(tmp_path)
    open_(qtbot, page, path)
    path.rename(path.with_name(f'elsewhere{path.suffix}'))
    page.save()
    settle(qtbot, page)
    assert page.state.words.text().startswith(f'{path.name} is no longer where it was')


def test_choosing_another_file_while_one_is_read(qtbot, tmp_path, page):
    page.accept_files([samples.film(tmp_path)])
    open_(qtbot, page, samples.picture(tmp_path, 'photo.png'))
    assert report(page).path.name == 'photo.png'


def test_busy_while_saving(page, tmp_path):
    page.unanswered = True
    assert page.accept_files([tmp_path])
    page.unanswered = False


# ----- several files -----
def several(folder):
    folder.mkdir()
    for number in (1, 2):
        samples.phone_photo(folder / f'IMG_{number}.jpg')
    samples.plain().save(folder / 'plain.png')
    samples.plain().save(folder / 'scan.tiff')
    return folder


def test_every_file_is_taken_and_cleaned(qtbot, tmp_path, page):
    folder = several(tmp_path / 'trip')
    before = {path: path.read_bytes() for path in folder.iterdir()}
    open_(qtbot, page, folder)
    names = [page.tree.topLevelItem(row).text(0) for row in range(page.tree.topLevelItemCount())]
    assert names == ['scan.tiff', 'IMG_1.jpg', 'IMG_2.jpg', 'plain.png']            # what cannot be cleaned stands first
    assert page.headline.text() == texts.TELL_MANY.format(telling=2, count=4) and page.file_name.text() == texts.CANNOT_ONE
    assert page.tree.topLevelItem(0).text(1) == texts.ROW_CANNOT and page.tree.topLevelItem(0).isExpanded()
    assert rows(page.tree.topLevelItem(0)) == [(texts.CANNOT_KIND, ''), (texts.CANNOT_PICTURE, '')]
    assert page.tree.topLevelItem(3).text(1) == texts.ROW_NOTHING
    inside = rows(page.tree.topLevelItem(1))
    assert (texts.KINDS['device'], samples.CAMERA) in inside
    assert (texts.KINDS['picture'], texts.EXTRA_PICTURES) in inside
    assert page.main.text() == texts.SAVE_MANY.format(count=2)
    page.save()
    settle(qtbot, page)
    made = sorted((safety.output_folder() / logic.FOLDER).iterdir())
    assert [path.name for path in made] == ['IMG_1 (clean).jpg', 'IMG_2 (clean).jpg']
    assert not any(logic.read(path).findings or samples.SECOND.encode() in path.read_bytes() for path in made)
    said = page.state.text()
    assert texts.SAVED_MANY.format(count=2) in said and texts.NOT_CLEANED.format(names='scan.tiff') in said
    assert texts.WITH_NOTHING in said and page.state._sign == 'warning' and sorted(page.state.paths) == made
    assert not page.main.isEnabled() and page.main.toolTip() == texts.ALL_SAVED                 # nothing is made twice
    assert before == {path: path.read_bytes() for path in folder.iterdir()}


def test_one_that_fails_does_not_stop_the_others_and_is_named(qtbot, tmp_path, page, monkeypatch):
    real = logic.save

    def save(guard, path, *args, **options):
        if path.name == 'IMG_1.jpg':
            raise ValueError('odd')
        return real(guard, path, *args, **options)
    monkeypatch.setattr(logic, 'save', save)
    open_(qtbot, page, several(tmp_path / 'trip'))
    page.save()
    settle(qtbot, page)
    assert texts.NOT_CLEANED.format(names='scan.tiff, IMG_1.jpg') in page.state.text()
    assert page.tree.topLevelItem(1).text(1) == texts.ROW_CANNOT
    assert rows(page.tree.topLevelItem(1))[0][0] == texts.NOT_WRITTEN.format(name='IMG_1.jpg')
    assert page.main.isEnabled() and page.main.text() == texts.SAVE         # it can be tried again
    monkeypatch.setattr(logic, 'save', real)
    page.save()
    settle(qtbot, page)
    assert len(list((safety.output_folder() / logic.FOLDER).iterdir())) == 2
    assert texts.NOT_CLEANED.format(names='scan.tiff') in page.state.text()


def test_stopping_says_what_is_there(qtbot, tmp_path, page, monkeypatch):
    real = logic.save

    def save(guard, path, *args, **options):
        made = real(guard, path, *args, **options)
        page.job.cancel()
        return made
    monkeypatch.setattr(logic, 'save', save)
    open_(qtbot, page, several(tmp_path / 'trip'))
    page.save()
    assert page.main.text() == texts.STOP and page.main.isEnabled()
    settle(qtbot, page)
    assert page.state.text().startswith(f'{texts.STOPPED} {texts.SAVED_ONE_OF}') and page.main.text() == texts.SAVE


def test_what_the_page_cannot_use_is_said(qtbot, tmp_path, page):
    (tmp_path / 'list.txt').write_text('x', encoding='utf-8')
    assert page.accept_files([samples.picture(tmp_path, 'photo.jpg'), tmp_path / 'list.txt', tmp_path / 'gone.jpg']) is None
    settle(qtbot, page)
    assert page.alone and 'list.txt' in page.state.text() and 'gone.jpg' in page.state.text()


def test_the_name_of_an_unusual_colour_profile_is_said_because_it_stays(qtbot, tmp_path, page):
    own = f'Screen of {samples.PERSON} 2001-02-03'
    for name in ('own.png', 'own.jpg', 'own.heic'):
        pictures._register_heif()
        samples.plain().save(tmp_path / name, **({'format': 'HEIF'} if name.endswith('heic') else {}), icc_profile=samples.profile(own, 'nobody'))
        open_(qtbot, page, tmp_path / name)
        assert page.headline.text() == texts.FOUND_NONE and page.note_line.isVisibleTo(page)
        assert page.note_line.text() == texts.PROFILE_STAYS.format(name=own)
    samples.plain().save(tmp_path / 'usual.png', icc_profile=samples.profile('Display P3', 'Copyright Apple Inc., 2022'))
    open_(qtbot, page, tmp_path / 'usual.png')
    assert not page.note_line.isVisibleTo(page) and not report(page).profile
    assert page.accept_files([tmp_path / 'own.png', tmp_path / 'usual.png']) is None
    settle(qtbot, page)
    assert page.note_line.text() == texts.PROFILES_STAY.format(name=own) and page.note_line.isVisibleTo(page)


def test_what_stays_in_a_phone_photo_is_said(qtbot, tmp_path, page):
    open_(qtbot, page, samples.picture(tmp_path, 'photo.heic'))
    assert texts.HEIC_STAYS in page.note_line.text() and page.note_line.isVisibleTo(page)
    open_(qtbot, page, samples.picture(tmp_path, 'photo.jpg'))
    assert texts.HEIC_STAYS not in page.note_line.text()


def test_what_stays_inside_the_picture_of_a_film_is_said(qtbot, tmp_path, page):
    open_(qtbot, page, samples.film(tmp_path))
    assert texts.FILM_STAYS in page.note_line.text() and page.note_line.isVisibleTo(page)
    page.accept_files([samples.film(tmp_path), samples.picture(tmp_path, 'photo.jpg')])
    settle(qtbot, page)
    assert page.note_line.text().count(texts.FILM_STAYS) == 1
    open_(qtbot, page, tmp_path / 'photo.jpg')
    assert texts.FILM_STAYS not in page.note_line.text()
