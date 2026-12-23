"""The page: reading a file, showing what it tells, saving the clean copy."""
import pytest

from core import safety
from tools.private_info import texts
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


def test_before_a_file(page):
    assert page.empty_words.text() == texts.DROP and not page.main.isEnabled()
    page.save()
    assert page.job is None


def test_a_photo_and_its_clean_copy(qtbot, tmp_path, page):
    open_(qtbot, page, samples.picture(tmp_path, 'photo.jpg'))
    assert page.tree.topLevelItemCount() == len(page.report.findings) > 3 and page.main.isEnabled()
    assert page.headline.text() == texts.FOUND_MANY.format(count=len(page.report.findings))
    shown = [page.tree.topLevelItem(row).text(0) for row in range(page.tree.topLevelItemCount())]
    assert texts.KINDS['place'] in shown and texts.KINDS['device'] in shown
    page.save()
    settle(qtbot, page)
    assert page.saved.parent == safety.output_folder() / 'Without private info'
    assert page.words.text() == texts.SAVED.format(name=page.saved.name, same=texts.SAME_PICTURE)
    assert page.show_button.isVisibleTo(page)


def test_nothing_to_tell(qtbot, tmp_path, page):
    samples.plain().save(tmp_path / 'plain.png')
    open_(qtbot, page, tmp_path / 'plain.png')
    assert page.headline.text() == texts.FOUND_NONE and not page.main.isEnabled()
    assert not page.tree.isVisibleTo(page) and page.main.toolTip() == texts.NOTHING_TO_REMOVE


def test_a_file_that_cannot_be_read(qtbot, tmp_path, page):
    (tmp_path / 'bad.jpg').write_bytes(b'no')
    open_(qtbot, page, tmp_path / 'bad.jpg')
    assert page.words.text() == texts.NOT_READABLE.format(name='bad.jpg') and page.report is None


def test_choosing_another_file_while_one_is_read(qtbot, tmp_path, page):
    page.accept_files([samples.film(tmp_path)])
    open_(qtbot, page, samples.picture(tmp_path, 'photo.png'))
    assert page.report.path.name == 'photo.png'


def test_busy_while_saving(page, tmp_path):
    page.unanswered = True
    assert page.accept_files([tmp_path])
    page.unanswered = False
