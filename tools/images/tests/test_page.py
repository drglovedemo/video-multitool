"""The page: the list, converting it, stopping, and what it remembers."""
import pytest

from core import safety
from tools.images import convert, crowd, texts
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
    assert page.state.words.text() == f"{texts.NOT_READABLE.format(name='map.webp')} {texts.ALL_DONE.format(count=3)}"


def test_a_file_that_was_moved_away_is_not_called_unreadable(qtbot, tmp_path, page):
    folder = listed(qtbot, page, tmp_path)
    (folder / 'map.webp').rename(tmp_path / 'elsewhere.webp')
    page.start()
    settle(qtbot, page)
    page.rows[(folder / 'map.webp').resolve()].item.setSelected(True)
    assert page.failed == 1 and page.state.words.text().startswith('map.webp is no longer where it was')


def made_files():
    return sorted(path.name for path in safety.output_folder().joinpath('Images').iterdir())


def test_a_second_press_makes_nothing_twice(qtbot, tmp_path, page):
    folder = listed(qtbot, page, tmp_path)
    good = (folder / 'map.webp').read_bytes()
    (folder / 'map.webp').write_bytes(b'broken since')
    page.start()
    settle(qtbot, page)
    first = made_files()
    assert len(first) == 3 and page.main.text() == texts.CONVERT_ONE and page.main.isEnabled()      # the one that failed
    (folder / 'map.webp').write_bytes(good)
    page.start()
    settle(qtbot, page)
    assert len(made_files()) == 4 and page.state.words.text() == texts.ALL_DONE_ONE
    assert not page.main.isEnabled() and page.main.toolTip() == texts.CONVERTED
    page.start()
    assert not page.converting
    page.level.set_value('small')                               # another choice: all of them again
    assert page.main.isEnabled() and page.main.text() == texts.CONVERT_MANY.format(count=4)
    page.level.set_value('good')
    assert not page.main.isEnabled()
    next(iter(page.rows.values())).result.path.unlink()         # a file that is gone can be made again
    page.check_files()                                          # (as when one comes back from another program)
    qtbot.waitUntil(page.main.isEnabled)
    assert page.main.text() == texts.CONVERT_ONE


def test_a_format_that_is_made_already_is_not_made_again(qtbot, tmp_path, page):
    listed(qtbot, page, tmp_path)
    for format_ in ('jpg', 'png'):
        page.formats.set_value(format_)
        page.start()
        settle(qtbot, page)
    names = made_files()
    page.formats.set_value('jpg')
    assert not page.main.isEnabled() and page.main.toolTip() == texts.CONVERTED
    assert all(row.result.path.suffix == '.jpg' for row in page.ready())        # the list shows these ones again
    page.start()
    assert not page.converting and made_files() == names


def test_what_was_made_is_still_said_beside_a_failed_one(qtbot, tmp_path, page):
    folder = listed(qtbot, page, tmp_path)
    bad = next(row for row in page.rows.values() if row.problem)
    bad.item.setSelected(True)
    assert page.state.words.text() == bad.problem and not page.state.show_button.isVisibleTo(page)
    page.start()
    settle(qtbot, page)
    assert page.state.words.text() == f'{bad.problem} {texts.ALL_DONE.format(count=4)}'
    assert page.state.show_button.isVisibleTo(page) and len(page.state.paths) == 4 and folder.is_dir()


def test_equal_names_are_given_in_the_order_of_the_list(qtbot, tmp_path, page, monkeypatch):
    import time

    from PIL import Image
    for number in range(6):
        (tmp_path / str(number)).mkdir()
        Image.new('RGB', (40 + number, 30), 'red').save(tmp_path / str(number) / 'same.png')
    real = convert.encode

    def slow_first(picture, *args):
        time.sleep(0.15 if picture.width < 42 else 0)
        return real(picture, *args)
    monkeypatch.setattr(convert, 'encode', slow_first)
    page.accept_files([tmp_path / str(number) / 'same.png' for number in range(6)])
    settle(qtbot, page)
    page.start()
    settle(qtbot, page)
    folder = safety.output_folder() / 'Images'
    names = ['same.jpg', *(f'same ({number}).jpg' for number in range(1, 6))]
    assert [Image.open(folder / name).width for name in names] == [40, 41, 42, 43, 44, 45]


def test_several_at_once_but_only_as_many_as_there_is_room_for():
    import threading
    import time

    from core import parallel
    many, lock = crowd.Crowd(room=100), threading.Lock()
    at_work, most, order = [], [], []

    def one(index, pixels):
        with many.place(index, pixels):
            with lock:
                order.append(index)
                at_work.append(pixels)
                most.append(list(at_work))
            time.sleep(0.03)
            with lock:
                at_work.remove(pixels)
    parallel.run_all(one, [30, 30, 30, 500, 60, 60, 10], workers=3)
    assert order == list(range(7))
    assert max(map(len, most)) == 3 and all(sum(now) <= 100 or now == [500] for now in most)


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
    assert page.main.property('role') == 'line'            # as large and as outlined as "Stop" everywhere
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
