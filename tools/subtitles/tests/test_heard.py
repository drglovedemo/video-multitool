"""From heard words to lines: no programs, no sound."""
import json

import pytest

from tools.subtitles import heard
from tools.subtitles.heard import Stretch, Word


def said(text, start=0.0, each=0.3):
    return [Word(start + number * each, start + number * each + each - 0.05, f' {word}') for number, word in enumerate(text.split())]


def test_stretches_are_put_close_together_in_pieces_of_half_a_minute():
    pieces = heard.pack([Stretch(10, 20), Stretch(60, 70), Stretch(100, 109), Stretch(200, 227)])
    assert [[(s.start, round(s.at, 2)) for s in piece] for piece in pieces] == [[(10, 0), (60, 10.4)], [(100, 0)], [(200, 0)]]
    assert heard.pack([]) == []


def token(text, start, end, exact=-1):
    return {'text': text, 'offsets': {'from': start, 'to': end}, 't_dtw': exact}


def test_words_are_joined_from_their_parts():
    data = {'result': {'language': 'es'}, 'transcription': [{'tokens': [
        token('[_BEG_]', 0, 0), token(' Ma', 0, 200, 10), token('ñana', 200, 400, 30), token('.', 400, 410, 45), token(' Sí', 900, 1000)]}]}
    words, language = heard.words_of(json.dumps(data).encode())
    assert language == 'es' and [word.text for word in words] == [' Mañana.', ' Sí']
    assert words[0].start == 0.1 and words[1].start == 0.9
    assert heard.words_of(json.dumps(data).encode(), exact=False)[0][0].start == 0


def test_a_letter_cut_in_two_by_the_program_is_whole_again():
    broken = b'{"transcription":[{"tokens":[' + b','.join(
        b'{"text":"%s","offsets":{"from":0,"to":1}}' % part for part in (b' a\xc3', b'\xb1o')) + b']}]}'
    assert heard.words_of(broken)[0][0].text == ' año'


def test_words_go_back_to_where_they_were_said():
    piece = heard.pack([Stretch(10, 11.5), Stretch(60, 62)])[0]
    words = said('Where are you now?', 0.1) + said('I am at home.', 1.45)       # (heard a little early: 1.9 is right)
    placed = heard.place(words, piece)
    assert placed[0].start == 10 and placed[3].end == 11.5 and placed[4].start == 60 and placed[-1].end == 62
    assert all(a.start <= b.start for a, b in zip(placed, placed[1:]))
    assert heard.place([], piece) == [] and heard.place(words, ()) == []


def test_a_stretch_without_words_is_noticed():
    piece = heard.pack([Stretch(10, 12), Stretch(20, 23), Stretch(30, 30.5), Stretch(40, 42)])[0]
    placed = [Word(10, 12, ' Hello there, how are you?'), Word(40, 42, ' And now something else.')]
    assert heard.gap(piece, placed) == 1 and heard.gap(piece, [*placed, Word(20, 23, ' This was said too.')]) is None
    assert heard.gap(piece, []) == 0
    first, second = heard.divide(piece, 1)
    assert [s.start for s in first] == [10] and [(s.start, round(s.at, 2)) for s in second] == [(20, 0), (30, 3.4), (40, 4.3)]
    assert [len(part) for part in heard.divide(piece, 0)] == [1, 3]


def test_a_line_ends_with_a_sentence_and_at_a_pause():
    lines = heard.lines([*said('This is the first sentence. This one is the second'), *said('and it goes on', 8)])
    assert [line.text for line in lines] == ['This is the first sentence.', 'This one is the second', 'and it goes on']
    assert all(a.end <= b.start for a, b in zip(lines, lines[1:]))


@pytest.mark.parametrize('text', ['word ' * 90, 'a' * 200, 'one, two, three, ' * 12, '漢' * 100])
def test_no_row_is_longer_than_42_letters(text):
    lines = heard.lines(said(text))
    rows = [row for line in lines for row in line.text.split('\n')]
    assert max(map(len, rows)) <= heard.LETTERS
    assert ''.join(''.join(rows).split()) == ''.join(text.split())
    if ' ' in text:
        assert all(line.text.count('\n') < heard.ROWS and line.end - line.start <= heard.LONGEST + heard.LINGER for line in lines)


def test_a_short_answer_is_up_long_enough_to_read():
    lines = heard.lines([Word(1, 1.2, ' No.'), Word(5, 5.3, ' Yes.')])
    assert lines[0].end - lines[0].start >= heard.SHORTEST and len(lines) == 2
    assert [line.text for line in heard.lines([Word(1, 1.2, ' No.'), Word(1.25, 2.4, ' Never.')])] == ['No. Never.']
    assert heard.lines([]) == ()
