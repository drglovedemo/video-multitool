"""Thousands of pictures: the work is counted, not the time."""
from pathlib import Path

import pytest

from tools.images import convert, texts
from tools.images.ui import ImagesPage

MANY = 2000


@pytest.fixture
def page(qtbot, ctx):
    made = ImagesPage(ctx)
    qtbot.addWidget(made)
    made.resize(1100, 700)
    made.show()
    yield made
    for job in ctx.jobs.active():
        job.cancel()
    made.shutdown()


def counted(monkeypatch, page):
    """How often the whole page was brought up to date (each time all rows are gone through once)."""
    calls = []
    real = page.pending

    def pending():
        calls.append(1)
        return real()
    monkeypatch.setattr(page, 'pending', pending)
    return calls


def test_reading_many_brings_the_page_up_to_date_a_few_times(qtbot, tmp_path, page, monkeypatch):
    for number in range(MANY):
        (tmp_path / f'{number:05d}.jpg').write_bytes(b'x')
    monkeypatch.setattr(convert, 'info', lambda path: convert.Info(40, 30, 1, False))
    calls = counted(monkeypatch, page)
    page.accept_files([tmp_path])
    qtbot.waitUntil(lambda: not page.reading and not len(page.coming), timeout=120_000)
    assert len(page.rows) == MANY == page.tree.topLevelItemCount() and len(page.ready()) == MANY
    qtbot.waitUntil(page.main.isEnabled, timeout=5000)           # the last ones are shown a moment (``SOON``) after they were read
    assert page.main.text() == texts.CONVERT_MANY.format(count=MANY)
    assert len(calls) < MANY // 10                              # (once for every 100 ms, not once for every picture)


def test_the_rows_go_in_by_groups(qtbot, page):
    page._found([Path(f'C:/pictures/{number}.jpg') for number in range(MANY)])
    assert 0 < page.tree.topLevelItemCount() < MANY and len(page.coming) == MANY - len(page.rows)
    assert not page.main.isEnabled()                            # not while some are still to come
    qtbot.waitUntil(lambda: not len(page.coming), timeout=60_000)
    assert page.tree.topLevelItemCount() == MANY and [path.name for path in page.rows][:3] == ['0.jpg', '1.jpg', '2.jpg']


def test_what_is_read_before_its_row_is_there_is_not_lost(qtbot, page):
    paths = [Path(f'C:/pictures/{number}.jpg') for number in range(MANY)]
    page._found(paths)
    page._read(paths[-1], convert.Info(40, 30, 1, False))
    qtbot.waitUntil(lambda: not len(page.coming), timeout=60_000)
    assert page.rows[paths[-1]].info.width == 40


def test_nothing_is_asked_of_the_disk_to_say_what_is_left_to_do(page, monkeypatch):
    paths = [Path(f'C:/pictures/{number}.jpg') for number in range(20)]
    page._found(paths)
    for path in paths:
        row = page.rows[path]
        row.info = convert.Info(40, 30, 1, False)
        options = page.options_of(row)
        row.made[options] = convert.Result(path.with_name('made ' + path.name), 1, 40, 30, ())
    asked = []
    monkeypatch.setattr(Path, 'exists', lambda self: asked.append(self) or True)
    assert page.pending() == [] and not asked
    page.gone = {page.rows[paths[3]].made[page.options_of(page.rows[paths[3]])].path}
    assert [row.path for row in page.pending()] == [paths[3]] and not asked


def test_taking_many_out_keeps_the_others_in_their_order(page):
    paths = [Path(f'C:/pictures/{number}.jpg') for number in range(200)]
    page._found(paths)
    page.coming.finish()
    for path in paths[::2]:
        page.rows[path].item.setSelected(True)
    page.remove_selected()
    assert list(page.rows) == paths[1::2]
    assert [page.tree.topLevelItem(at).text(0) for at in range(page.tree.topLevelItemCount())] == [path.name for path in paths[1::2]]
    page.undo()
    assert list(page.rows) == paths == [Path(page.tree.topLevelItem(at).data(0, 0x100)) for at in range(200)]
