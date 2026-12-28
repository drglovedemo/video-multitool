"""The page: its figures follow every choice, and it remembers the choices."""
import pytest
from PySide6.QtWidgets import QWidget

from core import words
from tools.size_calc import logic, texts
from tools.size_calc.ui import DEFAULTS, MOST, NOTHING, SizeCalcPage, usable


@pytest.fixture
def page(qtbot, ctx):
    made = SizeCalcPage(ctx)
    qtbot.addWidget(made)
    made.resize(1000, 700)
    made.show()
    return made


def figures(page):
    return {key: answer.figure.text() for key, answer in page.answers.items()}


def test_how_long_fits(page):
    seen = figures(page)
    choice = ('1080', '30', 'h264', True)
    for quality in logic.QUALITIES:
        assert seen[quality] == words.clock(logic.seconds_under(19_000_000, quality, *choice))
    assert seen[MOST] == words.clock(logic.longest(19_000_000, *choice))
    assert page.answers[MOST].isVisibleTo(page) and not page.custom.isVisibleTo(page)
    assert page.note.text() == texts.ROUGH and page.about.text() == texts.ABOUT_LONG


def test_every_choice_changes_the_figures(page):
    for change in (lambda: page.choose_target('nitro'), lambda: page.picture.set_value('480'),
                   lambda: page.rate.set_value('60'), lambda: page.codec.set_value('av1'),
                   lambda: page.sound.setChecked(False)):
        before = figures(page)
        change()
        assert figures(page) != before


def test_another_size_and_one_too_small(page):
    page.choose_target('custom')
    assert page.custom.isVisibleTo(page)
    page.custom.setValue(500)
    assert figures(page)['good'] == words.clock(logic.seconds_under(500_000_000, 'good', '1080', '30', 'h264', True))
    page.rate.set_value('60')
    page.custom.setValue(1)
    assert figures(page)['high'] != NOTHING
    page.picture.set_value('1080')
    assert figures(page)['high'] == words.clock(logic.seconds_under(1_000_000, 'high', '1080', '60', 'h264', True)) \
        or figures(page)['high'] == texts.UNDER_A_SECOND


def test_the_choices_below_come_right_after_what_is_asked(page, qtbot):
    """No gap under "Largest file", whether another size is typed beside it or not; and nothing is cut under "Length"."""
    for change in (lambda: None, lambda: page.choose_target('custom'), lambda: page.modes.set_value('size')):
        change()
        qtbot.wait(10)
        shown = page.asked.currentWidget()
        lowest = max(part.mapTo(shown, part.rect().bottomLeft()).y() for part in shown.findChildren(QWidget) if part.isVisible())
        assert shown.height() - 3 <= lowest + 1 <= shown.height()


def test_how_big_it_gets(page):
    page.modes.set_value('size')
    assert not page.answers[MOST].isVisibleTo(page) and page.about.text() == texts.ABOUT_BIG
    page.hours.setValue(1)
    page.minutes.setValue(2)
    page.secs.setValue(3)
    assert page.seconds() == 3723
    assert figures(page)['good'] == words.size(logic.bytes_for(3723, 'good', '1080', '30', 'h264', True))
    for stepper in (page.hours, page.minutes, page.secs):
        stepper.setValue(0)
    assert figures(page)['good'] == NOTHING and page.note.text() == texts.NO_LENGTH


def test_the_choices_are_remembered(qtbot, ctx, page):
    page.choose_target('custom')
    page.custom.setValue(75)
    page.modes.set_value('size')
    page.minutes.setValue(9)
    page.codec.set_value('hevc')
    page.sound.setChecked(False)
    again = SizeCalcPage(ctx)
    qtbot.addWidget(again)
    assert (again.modes.value(), again.target, again.custom.value(), again.seconds(), again.codec.value()) == \
        ('size', 'custom', 75, 540, 'hevc')
    assert not again.sound.isChecked()


@pytest.mark.parametrize('saved', [{'mode': 'x'}, {'target': 'gold'}, {'custom_mb': 0}, {'custom_mb': '5'},
                                   {'seconds': -1}, {'picture': '9000'}, {'rate': 30}, {'codec': 'vp9'}])
def test_odd_settings_fall_back_to_the_standard(saved):
    assert usable(saved) == DEFAULTS


def test_no_file_is_written_and_no_program_started(qtbot, ctx, tmp_path, monkeypatch):
    from core import hidden

    def never(*_args, **_kwargs):
        raise AssertionError('a program was started')
    for name in ('run', 'Popen'):
        if hasattr(hidden, name):
            monkeypatch.setattr(hidden, name, never)
    made = SizeCalcPage(ctx)
    qtbot.addWidget(made)
    made.choose_target('nitro')
    made.modes.set_value('size')
    assert not (tmp_path / 'Output').exists()
