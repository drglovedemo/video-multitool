"""Correcting lines, without a window."""
import pytest

from tools.subtitles import edit
from tools.subtitles.cues import Cue, Words

WORDS = Words('srt', (Cue(1, 2, 'One'), Cue(3, 5, '<i>Two, and a half</i>'), Cue(6, 7, 'Three')))


def test_other_words():
    new = edit.say(WORDS, 1, 'Two  words \n here ')
    assert new.cues[1] == Cue(3, 5, '<i>Two words\nhere</i>') and WORDS.cues[1].text == '<i>Two, and a half</i>'
    assert edit.say(WORDS, 1, 'Two, and a half') is WORDS and edit.say(WORDS, 0, ' ').cues == WORDS.cues[1:]


def test_moving_keeps_the_time_between_lines_and_never_goes_below_zero():
    def starts(*args):
        return [cue.start for cue in edit.shift(WORDS, *args)[0].cues]
    assert starts(0.5) == [1.5, 3.5, 6.5] and starts(-10) == [0, 2, 5]
    assert edit.shift(WORDS, 1, []) == (WORDS, [])
    at_zero, _ = edit.shift(WORDS, -10)
    assert edit.shift(at_zero, -1)[0] is at_zero
    passed, rows = edit.shift(WORDS, -10, [2])                  # past the others: in order of time again
    assert [cue.text for cue in passed.cues] == ['Three', 'One', '<i>Two, and a half</i>'] and rows == [0]


def test_taking_out():
    assert edit.drop(WORDS, [0, 2]).cues == (WORDS.cues[1],) and edit.drop(WORDS, []) is WORDS
    assert edit.drop(WORDS, [0, 1, 2]).cues == ()


@pytest.mark.parametrize(('text', 'halves'), [
    ('One row\nand another', ('One row', 'and another')), ('I know. Go home now, please', ('I know.', 'Go home now, please')),
    ('word word word word', ('word word', 'word word')), ('Word', None), ('', None)])
def test_where_a_line_falls_apart(text, halves):
    assert edit.halves(text) == halves


def test_dividing():
    new = edit.split(WORDS, 1)
    first, second = new.cues[1:3]
    assert (first.text, second.text) == ('Two,', 'and a half') and first.start == 3 and first.end == second.start and second.end == 5
    assert not edit.can_split(WORDS, 0) and edit.split(WORDS, 0) is WORDS


def test_a_styled_file_becomes_plain_when_it_is_corrected():
    styled = Words('ass', WORDS.cues, source='[Script Info]')
    new = edit.drop(styled, [0])
    assert new.kind == 'srt' and new.source == '' and styled.source
