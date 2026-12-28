"""The page: the list, converting it, stopping, and what it remembers."""
import pytest

from core import safety
from tools.images import convert, texts
from tools.images.tests.scenes import samples
from tools.images.ui import DEFAULTS, OTHER, RESULT, ImagesPage, usable


@pytest.fixture
def page(qtbot, ctx):
    made = ImagesPage(ctx)
    qtbot.addWidget(made)
    made.resize(1100, 700)
    made.show()
    yield made
    for job in ctx.jobs.active():
        job.cancel()


def settle(qtbot, page):
    qtbot.waitUntil(lambda: not page.reading and not page.converting, timeout=60_000)


def listed(qtbot, page, tmp_path):
    folder = samples(tmp_path)
    page.accept_files([folder])
    settle(qtbot, page)
    return folder


def test_nothing_to_convert_yet(page):
    assert page.main.text() == texts.CONVERT_NONE and not page.main.isEnabled() and not page.clear.isEnabled()
    page.start()
    assert page.job is None


def test_a_folder_fills_the_list(qtbot, tmp_path, page):
    folder = listed(qtbot, page, tmp_path)
    assert len(page.rows) == 5 and len(page.ready()) == 4
    assert page.main.text() == texts.CONVERT_MANY.format(count=4) and page.main.isEnabled()
    assert page.state.words.text() == texts.ADDED.format(count=5)
    assert page.flatten.isVisibleTo(page)
    page.accept_files([folder])
    settle(qtbot, page)
    assert len(page.rows) == 5 and page.state.words.text() == texts.ADDED_NONE


def test_converting_the_list(qtbot, tmp_path, page):
    listed(qtbot, page, tmp_path)
    page.side.choose(1280)
    page.start()
    settle(qtbot, page)
    made = sorted(safety.output_folder().joinpath('Images').iterdir())
    assert len(made) == 4 and all(path.suffix == '.jpg' for path in made)
    assert page.state.words.text() == texts.ALL_DONE.format(count=4) and page.state.show_button.isVisibleTo(page)
    row = next(row for row in page.rows.values() if row.path.suffix == '.png')
    assert texts.NOTES['flattened'] in row.item.text(RESULT)
    row.item.setSelected(True)
    assert page.state.words.text() == row.result.path.name


def test_one_that_fails_does_not_stop_the_others(qtbot, tmp_path, page):
    folder = listed(qtbot, page, tmp_path)
    (folder / 'map.webp').write_bytes(b'broken since')
    page.start()
    settle(qtbot, page)
    assert (len(page.files), page.failed) == (3, 1)
    assert page.state.words.text() == texts.SOME_FAILED.format(count=3, failed=1)
    row = page.rows[(folder / 'map.webp').resolve()]
    assert row.item.text(RESULT) == texts.FAILED
    row.item.setSelected(True)
    assert page.state.words.text() == texts.NOT_READABLE.format(name='map.webp')


def test_stopping(qtbot, tmp_path, page, monkeypatch):
    import time

    listed(qtbot, page, tmp_path)
    real = convert.convert

    def slow(*args, **kwargs):
        time.sleep(0.3)
        return real(*args, **kwargs)
    monkeypatch.setattr(convert, 'convert', slow)
    page.start()
    assert page.main.text() == texts.STOP and page.saving() and not page.clear.isEnabled()
    page.clear_list()
    assert page.rows
    page.press()
    settle(qtbot, page)
    assert page.state.words.text() == texts.STOPPED.format(count=len(page.files)) and len(page.files) < 4
    assert all(not row.working for row in page.rows.values())


def test_removing_and_clearing(qtbot, tmp_path, page):
    listed(qtbot, page, tmp_path)
    next(iter(page.rows.values())).item.setSelected(True)
    page.remove_selected()
    assert len(page.rows) == 4 == page.tree.topLevelItemCount()
    page.clear_list()
    assert not page.rows and not page.tree.topLevelItemCount()


def test_the_choices_make_the_options_and_are_remembered(qtbot, ctx, page):
    page.formats.set_value('avif')
    page.level.set_value('high')
    page.side.choose(OTHER)
    page.other_side.setValue(900)
    page.limit.choose(500)
    assert page.options() == convert.Options('avif', 'high', 900, 500_000)
    again = ImagesPage(ctx)
    qtbot.addWidget(again)
    assert again.options() == page.options()
    page.formats.set_value('png')
    assert not page.level.isVisibleTo(page) and page.exact.isVisibleTo(page)


@pytest.mark.parametrize('saved', [{'format': 'gif'}, {'level': 'x'}, {'side': 7}, {'limit': 3}, {'other_side': 1},
                                   {'other_limit': '5'}])
def test_odd_settings_fall_back_to_the_standard(saved):
    assert usable(saved) == DEFAULTS
