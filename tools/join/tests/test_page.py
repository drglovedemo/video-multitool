"""The page: the list and its order, what it says, joining, stopping and failing."""
from __future__ import annotations

import threading
import time

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QFileDialog

from core import media
from core import texts as core_texts
from core import unfinished
from core.errors import MediaError
from tools.join import leftover, plan, texts, work
from tools.join.ui import JoinPage

from .helpers import flashing


@pytest.fixture(scope='module')
def clips(tmp_path_factory):
    folder = tmp_path_factory.mktemp('clips')
    return [flashing(folder / f'{name}.mp4', 1.2, size=size) for name, size in (('a', '320x180'), ('b', '320x180'), ('c', '320x180'),
                                                                                ('big', '640x360'))]


@pytest.fixture
def the_page(ctx, qtbot):
    made = JoinPage(ctx)
    qtbot.addWidget(made)
    made.resize(960, 640)
    made.show()
    yield made
    made.shutdown()


def add(page, qtbot, paths):
    count = len(page.list.rows) + len(paths)
    assert page.accept_files(paths) is None
    qtbot.waitUntil(lambda: len(page.list.rows) == count and all(row.ready or row.error for row in page.list.rows)
                    and not page._soon.isActive(), timeout=20000)


def names(page) -> list[str]:
    return [row.path.stem for row in page.list.rows]


def over(page, qtbot):
    qtbot.waitUntil(lambda: not page.working() and page.job is not None and any(page.said), timeout=60000)


def test_empty_and_one_clip(the_page, qtbot, clips):
    assert the_page.empty.isVisible() and not the_page.main.isEnabled() and the_page.main.toolTip() == texts.ADD_TWO
    add(the_page, qtbot, clips[:1])
    assert not the_page.main.isEnabled() and the_page.result.text() == texts.ADD_TWO


def test_it_says_what_happens_before_the_start(the_page, qtbot, clips):
    add(the_page, qtbot, clips[:2])
    assert the_page.main.isEnabled() and the_page.result.text() == texts.COPIED and not the_page.pick.isVisible()
    add(the_page, qtbot, clips[3:])
    assert the_page.result.text() == texts.CONVERTED.format(why=texts.WHY_SIZE)
    assert [row.changes.text() for row in the_page.list.rows] == [texts.ENLARGED, texts.ENLARGED, '']
    the_page.choose_size((320, 180))
    assert [row.changes.text() for row in the_page.list.rows] == ['', '', texts.REDUCED] and the_page.pick.text() == '320 × 180'
    the_page.take_off(the_page.list.rows[2])
    assert the_page.result.text() == texts.COPIED and the_page.size == (320, 180)


def test_the_order_is_changed_with_the_arrows(the_page, qtbot, clips):
    add(the_page, qtbot, clips[:3])
    first = the_page.list.rows[0]
    assert not first.up.isEnabled()
    qtbot.mouseClick(first.down, Qt.MouseButton.LeftButton)
    assert names(the_page) == ['b', 'a', 'c'] and [row.place.text() for row in the_page.list.rows] == ['1', '2', '3']
    qtbot.mouseClick(first.down, Qt.MouseButton.LeftButton)
    assert names(the_page) == ['b', 'c', 'a'] and not first.down.isEnabled()


def drag(row, spots):
    """The left button goes down on the first spot (in the window), over the others, and up on the last."""
    for number, spot in enumerate(spots):
        kinds = [QEvent.Type.MouseButtonPress if not number else QEvent.Type.MouseMove]
        kinds += [QEvent.Type.MouseButtonRelease] if number == len(spots) - 1 else []
        for kind in kinds:
            place = QPointF(row.mapFromGlobal(spot))
            QApplication.sendEvent(row, QMouseEvent(kind, place, QPointF(spot), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                                                    Qt.KeyboardModifier.NoModifier))


def test_the_order_is_changed_by_dragging(the_page, qtbot, clips):
    add(the_page, qtbot, clips[:3])
    rows, moved = the_page.list.rows, []
    the_page.list.order_changed.connect(lambda: moved.append(names(the_page)))
    first, last = rows[0], rows[2]
    begin, end = first.mapToGlobal(QPoint(200, 12)), last.mapToGlobal(QPoint(200, last.height() - 5))
    drag(first, [begin, begin + QPoint(0, 3)])                          # hardly moved: no drag
    assert names(the_page) == ['a', 'b', 'c'] and not moved
    drag(first, [begin, (begin + end) / 2, end])
    assert names(the_page) == ['b', 'c', 'a'] and moved == [['b', 'c', 'a']] and first.place.text() == '3'
    drag(first, [first.mapToGlobal(QPoint(200, 12)), the_page.list.mapToGlobal(QPoint(200, 2))])
    assert names(the_page) == ['a', 'b', 'c']


def test_a_clip_can_be_in_the_list_twice(the_page, qtbot, clips):
    add(the_page, qtbot, clips[:1])
    add(the_page, qtbot, clips[:1])
    the_page.add_again(the_page.list.rows[0])
    assert names(the_page) == ['a', 'a', 'a'] and the_page.main.isEnabled()


def test_files_that_cannot_be_used_say_why(the_page, qtbot, clips, tmp_path):
    from conftest import ffmpeg
    broken, sound = tmp_path / 'broken.mp4', tmp_path / 'sound.mp4'
    broken.write_bytes(b'nothing' * 50)
    ffmpeg('-f', 'lavfi', '-i', 'sine=d=1', sound)
    add(the_page, qtbot, [clips[0], broken, sound])
    assert not the_page.main.isEnabled() and the_page.main.toolTip() == texts.NOT_READABLE
    assert the_page.list.rows[1].problem.isVisible() and the_page.list.rows[2].problem.text() == texts.SOUND_ONLY
    for row in the_page.list.rows[1:]:
        the_page.take_off(row)
    assert names(the_page) == ['a']


def test_joining(the_page, qtbot, clips):
    add(the_page, qtbot, [clips[1], clips[0]])
    the_page.press()
    assert the_page.working() and the_page.main.text() == texts.STOP
    assert the_page.accept_files(clips) == texts.BUSY and not the_page.list.rows[0].cross.isVisible()
    the_page.take_off(the_page.list.rows[0])
    assert names(the_page) == ['b', 'a']                                # nothing changes while it works
    over(the_page, qtbot)
    made = media.read(the_page.made.path)
    assert the_page.made.path.name == 'b, joined.mp4' and the_page.made.path.parent.name == 'Joined'
    assert made.seconds == pytest.approx(2.4, abs=0.05)
    assert the_page.result.show_button.isVisible() and 'b, joined.mp4' in the_page.result.text() and the_page.main.text() == texts.JOB_JOIN.format(count=2)
    the_page.list.rows[0].down.click()
    assert the_page.made is None and not the_page.result.show_button.isVisible()       # another order: another video


def test_stopping(the_page, qtbot, clips):
    add(the_page, qtbot, [clips[0], clips[3]])
    for _ in range(8):
        the_page.add_again(the_page.list.rows[0])
    the_page.press()
    qtbot.wait(300)
    the_page.press()
    over(the_page, qtbot)
    assert the_page.result.text() == texts.STOPPED and the_page.main.isEnabled() and the_page.made is None


def test_it_waits_while_another_video_is_made_and_says_so(the_page, qtbot, clips, ctx):
    end = threading.Event()
    other = ctx.jobs.submit('Convert 1 video', 'Convert', lambda job: end.wait(30), heavy=True)
    add(the_page, qtbot, clips[:2])
    the_page.press()
    qtbot.waitUntil(lambda: the_page.result.text() == core_texts.JOB_WAITING.format(title=other.title), timeout=5000)
    assert the_page.working() and not the_page.percent.isVisible() and the_page.main.text() == texts.STOP
    end.set()
    over(the_page, qtbot)
    assert the_page.made is not None and the_page.result.text().startswith(the_page.said[1][:20]) and not the_page._waits


def test_the_clip_that_stops_it_is_marked(the_page, qtbot, clips, monkeypatch):
    add(the_page, qtbot, clips[:3])

    def fails(*_args, **_options):
        raise plan.ClipProblem(1, texts.DAMAGED.format(time='0:01'), 0.6)
    monkeypatch.setattr(work, 'join', fails)
    the_page.press()
    over(the_page, qtbot)
    row = the_page.list.rows[1]
    assert row.problem.isVisible() and row.strip.state == 'failed' and row.strip.done == pytest.approx(0.5, abs=0.02)
    assert the_page.result.text().startswith('Clip 2') and the_page.main.isEnabled()


def test_a_failed_clip_has_details(the_page, qtbot, clips, monkeypatch, tmp_path):
    odd = tmp_path / 'odd.mp4'
    odd.write_bytes(b'words ' * 99)
    add(the_page, qtbot, [*clips[:2], odd])
    good, _, bad = the_page.list.rows
    menus = [[action.text() for action in the_page._menu(row, row.mapToGlobal(QPoint(5, 5))).actions()] for row in (good, bad)]
    assert core_texts.DETAILS_MENU not in menus[0] and core_texts.DETAILS_MENU in menus[1]
    window = bad.show_details()
    qtbot.addWidget(window)
    assert window.summary.text() == f'odd.mp4: {texts.FAILED}'
    assert str(bad.error) in window.body.toPlainText() and str(odd) in window.body.toPlainText()
    window.close()
    the_page.take_off(bad)

    def fails(*_args, **_options):
        raise plan.ClipProblem(1, MediaError('Too bad.', details='moov atom not found'), 0.6)
    monkeypatch.setattr(work, 'join', fails)
    the_page.press()
    over(the_page, qtbot)
    window = the_page.list.rows[1].show_details()
    qtbot.addWidget(window)
    assert 'moov atom not found' in window.body.toPlainText() and 'moov' not in the_page.result.text()
    window.close()


def test_the_keys_of_the_page(the_page, qtbot, clips, monkeypatch):
    add(the_page, qtbot, clips[:3])
    the_page.window().activateWindow()
    a, b, c = the_page.list.rows
    seen = []
    monkeypatch.setattr(b, 'show_details', lambda: seen.append(b))
    b.cross.setFocus()
    qtbot.keyClick(b.cross, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    assert not seen                                     # there is nothing to say about a good one
    b.error = MediaError('Too bad.')
    qtbot.keyClick(b.cross, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    assert seen == [b]
    b.error = None
    qtbot.keyClick(b.cross, Qt.Key.Key_Delete)
    assert the_page.list.rows == [a, c] and the_page._focused() is c
    qtbot.keyClick(c.cross, Qt.Key.Key_Delete)
    assert the_page.list.rows == [a] and the_page._focused() is a and clips[2].is_file()
    begun, chosen = [], []
    monkeypatch.setattr(the_page, '_start', lambda: begun.append(1))
    qtbot.keyClick(the_page, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
    assert not begun                                    # one clip alone cannot be joined
    add(the_page, qtbot, clips[1:2])
    qtbot.keyClick(the_page, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
    assert begun == [1]
    with monkeypatch.context() as now:
        now.setattr(the_page, 'working', lambda: True)
        the_page._start_key()                           # it would stop the work
        the_page._take_off_focused()
    assert begun == [1] and len(the_page.list.rows) == 2
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *_: chosen.append(1) or ([], ''))
    qtbot.keyClick(the_page, Qt.Key.Key_O, Qt.KeyboardModifier.ControlModifier)
    assert chosen == [1]


def test_a_copy_that_did_not_work_offers_to_convert(the_page, qtbot, clips, monkeypatch):
    add(the_page, qtbot, clips[:2])

    def fails(*_args, **_options):
        raise work.NotTheSame(texts.NOT_THE_SAME)
    with monkeypatch.context() as patched:
        patched.setattr(work, 'join', fails)
        the_page.press()
        over(the_page, qtbot)
    assert the_page.result.text() == texts.NOT_THE_SAME and the_page.decision.how == plan.CONVERT
    the_page.press()
    over(the_page, qtbot)
    assert the_page.made is not None


@pytest.mark.alone
def test_a_long_list_stays_quick(the_page, qtbot, clips):
    """200 clips: putting one elsewhere is not felt."""
    import time
    add(the_page, qtbot, clips[:1])
    look, listed = the_page.list.rows[0].look, the_page.list
    for _ in range(199):
        listed.add(look.clip.path).look = look
    the_page._changed()
    began = time.perf_counter()
    listed.rows[0].down.click()
    assert time.perf_counter() - began < 0.5 and the_page.decision.how == plan.COPY


@pytest.mark.alone
def test_two_hundred_clips_come_without_the_window_standing_still(the_page, qtbot, tmp_path, monkeypatch):
    """The rows come in groups, and a file that was read changes its own row only. (How long it stands still is measured here with a
    generous limit: the computer may be busy with something else.)"""
    from core.errors import MediaError
    page, shown = the_page, []
    monkeypatch.setattr(plan, 'look', lambda path, cancel=None: (_ for _ in ()).throw(MediaError('odd')))
    many = [tmp_path / f'Clip {number}.mp4' for number in range(1, 201)]
    for path in many:
        path.write_bytes(b'x')
    monkeypatch.setattr(type(page), '_show', lambda self, every_row=True, own=type(page)._show: (shown.append(every_row), own(self, every_row)))
    longest, last, timer = [0.0], [time.perf_counter()], QTimer()

    def tick():
        now = time.perf_counter()
        longest[0], last[0] = max(longest[0], now - last[0]), now
    timer.timeout.connect(tick)
    timer.start(0)
    page.accept_files([str(tmp_path)])
    qtbot.waitUntil(lambda: len(page.list.rows) == 200 and all(row.error for row in page.list.rows) and not page._soon.isActive(), timeout=30000)
    timer.stop()
    assert [row.path.name for row in page.list.rows] == [path.name for path in many]
    assert [row.number for row in page.list.rows] == list(range(1, 201)) and not page.list.rows[-1].down.isEnabled()
    assert shown.count(True) < 10                                   # not once for every file
    assert longest[0] < 0.4


def test_every_button_of_a_clip_says_what_it_does_to_which(the_page, qtbot, clips):
    add(the_page, qtbot, clips[:2])
    second = the_page.list.rows[1]
    assert second.up.accessibleName() == texts.EARLIER_NAME.format(number=2, name='b.mp4')
    assert second.down.accessibleName() == texts.LATER_NAME.format(number=2, name='b.mp4')
    assert second.cross.accessibleName() == texts.TAKE_OFF_NAME.format(number=2, name='b.mp4')
    the_page.list._step(second, -1)
    assert second.up.accessibleName() == texts.EARLIER_NAME.format(number=1, name='b.mp4')


def test_stop_looks_as_on_every_page(the_page, qtbot, clips, monkeypatch):
    add(the_page, qtbot, clips[:2])
    monkeypatch.setattr(the_page, 'working', lambda: True)
    the_page.job = type('Job', (), {'token': type('Token', (), {'cancelled': False})(), 'active': True})()
    the_page._show()
    assert the_page.main.text() == texts.STOP and the_page.main.property('strong') is True
    the_page.job = None


def test_a_clip_that_was_cut_off_is_found_before_the_work(the_page, qtbot, clips, tmp_path):
    whole = flashing(tmp_path / 'whole.mp4', 30, size='320x180', extra=('-movflags', '+faststart'))
    half = tmp_path / 'half.mp4'
    half.write_bytes(whole.read_bytes()[:whole.stat().st_size // 2])
    add(the_page, qtbot, [clips[3], half])                  # (another size: everything would be converted)
    ran = []
    real = work.run
    work.run = lambda *args, **more: ran.append(args) or real(*args, **more)
    try:
        the_page.press()
        over(the_page, qtbot)
    finally:
        work.run = real
    assert not ran and the_page.made is None
    row = the_page.list.rows[1]
    assert 10 < row.error.at < 20 and the_page.result.text().startswith('Clip 2: Damaged at 0:1')


# ----- after a crash -----

def crash(page, monkeypatch):
    """The app ends while it joins: nothing is tidied up."""
    monkeypatch.setattr(unfinished.Work, 'end', lambda self: None)
    unfinished._at_work.clear()


def test_after_a_crash_the_clips_come_back_in_their_order(the_page, ctx, qtbot, clips, monkeypatch):
    gone = clips[0].with_name('gone.mp4')
    leftover.begin([clips[3], clips[0], gone, clips[3]], (320, 180))
    crash(the_page, monkeypatch)
    page = JoinPage(ctx)
    qtbot.addWidget(page)
    page.show()
    said = []
    ctx.bus.message.connect(said.append)
    try:
        assert page.offer.isVisible() and page.offer_words.text() == texts.LEFT.format(count=4)
        qtbot.mouseClick(page.put_back, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: len(page.list.rows) == 3 and all(row.ready for row in page.list.rows) and not page._soon.isActive(),
                        timeout=20000)
        assert names(page) == ['big', 'a', 'big'] and page.size == (320, 180) and page.job is None      # nothing starts by itself
        assert not page.offer.isVisible() and any('gone.mp4' in one for one in said)
        assert leftover.found() is None
    finally:
        page.shutdown()


def test_no_thanks_is_final_and_an_odd_note_does_no_harm(ctx, qtbot):
    unfinished.begin(leftover.PAGE, ['a.mp4', 'b.mp4'], {'size': ['x', None]})
    unfinished._at_work.clear()
    page = JoinPage(ctx)
    qtbot.addWidget(page)
    assert page.before.size is None
    page.forget.click()
    assert not page.list.rows and leftover.found() is None
    page.shutdown()


def test_what_ends_in_the_ordinary_way_leaves_nothing(the_page, qtbot, clips, monkeypatch):
    begun = []
    real = leftover.begin
    monkeypatch.setattr(leftover, 'begin', lambda *args: begun.append(real(*args)) or begun[-1])
    add(the_page, qtbot, clips[:2])
    the_page.press()
    assert begun[0].path.exists()
    over(the_page, qtbot)
    assert the_page.made is not None and not begun[0].path.exists()
