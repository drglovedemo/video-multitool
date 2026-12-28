"""Subtitle files read and written: kinds, odd files, old encodings, languages. No ffmpeg."""
import time

import pytest

from core.errors import MediaError
from core.subtitles import cues, letters
from core.subtitles import texts as file_texts
from core.subtitles.cues import Cue
from tools.subtitles import languages, texts

SRT = '1\n00:00:01,000 --> 00:00:02,500\nHello\n<i>there</i>\n\n2\n00:01:00,000 --> 01:00:00,001\nBye\n'


def said(text, kind='srt'):
    return cues.parse(text, kind).cues


def test_srt_vtt_and_ass_say_the_same():
    vtt = 'WEBVTT - a title\n\nSTYLE\n::cue { color: red }\n\nNOTE\nnothing\n\nfirst\n00:01.000 --> 00:02.500 line:80% align:start\n<v Ann>Hello\n<i.loud>there</i>\n\n01:00.000 --> 01:00:00.001\nBye\n'
    ass = ('[Script Info]\nTitle: x\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
           'Dialogue: 0,0:00:01.00,0:00:02.50,Default,,0,0,0,,{\\pos(3,4)}Hello\\N{\\i1}there{\\i0}\n'
           'Comment: 0,0:00:03.00,0:00:04.00,Default,,0,0,0,,not said\n'
           'Dialogue: 0,0:01:00.00,1:00:00.00,Default,,0,0,0,,Bye\nDialogue: 0,0:01:00.00,0:01:09.00,Default,,0,0,0,,{\\p1}m 0 0 l 9 9{\\p0}\n')
    wanted = (Cue(1, 2.5, 'Hello\n<i>there</i>'), Cue(60, 3600.001, 'Bye'))
    assert said(SRT) == said(vtt, 'vtt') == wanted and said(vtt) == wanted           # also under the wrong name
    assert said(ass)[0] == wanted[0] and [cue.text for cue in said(ass)] == ['Hello\n<i>there</i>', 'Bye']


@pytest.mark.parametrize('text', [
    SRT.replace('\n', '\r\n'), SRT.replace('\n', '\r'), '\ufeff' + SRT, SRT.replace('1\n00', '00', 1), SRT.replace('\n\n2\n', '\n2\n'),
    SRT.replace(',', '.'), SRT.replace(' --> ', '-->'), SRT.replace(',000 ', ' '), SRT.replace('\nHello', '\n\nHello'), SRT.rstrip()])
def test_srt_files_as_they_are_out_there(text):
    assert said(text) == said(SRT)


def test_numbers_that_are_said_stay():
    found = said('1\n00:00:01,000 --> 00:00:02,000\nHow many?\n42\n\n2\n00:00:03,000 --> 00:00:04,000\n1984\n')
    assert [cue.text for cue in found] == ['How many?\n42', '1984']


def test_only_the_marks_every_player_knows_stay_and_all_are_closed():
    found = said('1\n00:00:01,000 --> 00:00:02,000\n{\\an8}<font color="#ff0000">Red</font> <b>bold <i>both</b> tilted\n3 < 4 & 5 > 2 <3\n')
    assert found[0].text == 'Red <b>bold <i>both</i></b><i> tilted\n3 < 4 & 5 > 2 <3</i>'


def test_braces_that_are_letters_and_words_after_a_drawing_are_read():
    def first(text):
        return cues.parse('[Events]\nDialogue: 0,0:00:01.00,0:00:02.00,A,,0,0,0,,' + text + '\n').cues[0].text
    assert first(r'\{\an8} up {\i1}so\} ') == r'{\an8} up <i>so}</i>'
    assert first(r'\{你好\} {\an8}ok') == '{你好} ok'
    assert first(r'{\p1}m 0 0 l 9 9{\p(0)}Hello {\p2\bord1}m 1 1{\pos(1,1)} l 2 2{\p}you') == 'Hello you'


def test_odd_files_are_read_quickly():
    long = '[Events]\nDialogue: 0,0:00:01.00,0:00:02.00,A,,0,0,0,,{\\p' + '9' * 9000 + '}m 0 0{\\p0}ok\n'
    assert cues.parse(long).cues[0].text == 'ok'
    began = time.perf_counter()
    for line in (' ' * 50000 + '-->', '1' * 50000 + ' -->', '1 ' * 25000 + '-->', '00:00:' + '1' * 50000 + '-->', '00:00:01' + ' ' * 50000 + '-->'):
        cues.parse(SRT + '\n' + line + '\n')
    assert time.perf_counter() - began < 5


def test_an_arrow_among_the_words_is_no_piece_left_out():
    for text in ('x --> y', 'Go home --> now', '--> this way', 'at 10:30 --> the bus', '10:30 --> the bus', 'Bus --> 10:30', '2 --> 3', '1.5 --> 2.5', '1.2.3 --> 1.2.4', '3 buses --> 10:30'):
        words = cues.parse(SRT + f'\n3\n00:00:07,000 --> 00:00:08,000\n{text}\n')
        assert words.left_out == 0 and words.cues[1].text == text
    for broken in ('00;00;11,000 --> 00;00;12,000', '00.00.11.000 --> 00.00.12.000', '3 00:00:11,000 --> 00:00:12,000', '3. 00:00:11,000 --> soon',
                   '00:xx --> 00:00:12,000', '00:00:11,000 --> soon', '--> 00:00:12,000', '00:00:11,000 -->', 'xx --> 00:00:12,000'):
        assert cues.parse(SRT + f'\n3\n{broken}\nno time\n').left_out == 1, broken


def test_what_makes_no_sense_is_counted():
    words = cues.parse(SRT + '\n3\n00:00:09,000 --> 00:00:08,000\nbackwards\n\n4\n00:xx --> 00:00:12,000\nno time\n')
    assert len(words.cues) == 2 and words.left_out == 2


def test_lines_out_of_order_are_sorted():
    assert [cue.start for cue in said('1\n00:00:05,000 --> 00:00:06,000\nb\n\n2\n00:00:01,000 --> 00:00:02,000\na\n')] == [1, 5]


@pytest.mark.parametrize('kind', ['srt', 'vtt'])
def test_written_and_read_again_nothing_changes(kind):
    words = cues.parse(SRT + '\n3\n02:00:00,007 --> 99:00:00,999\nTom & Jerry: a < b, x --> y, ♪ ñ 日本 שלום\n')
    data = cues.write(words, kind)
    assert cues.parse(data.decode('utf-8'), kind).cues == words.cues
    assert (b'\r\n' in data) == (kind == 'srt') and data.startswith(b'WEBVTT') == (kind == 'vtt')


def test_an_ass_file_is_written_as_it_was():
    source = '[Script Info]\n; mine\n[V4+ Styles]\nStyle: A,Papyrus,20\n[Events]\nDialogue: 0,0:00:01.00,0:00:02.00,A,,0,0,0,,{\\fad(9,9)}Hé\n'
    assert cues.write(cues.parse(source, 'ass'), 'ass').decode('utf-8-sig') == source


@pytest.mark.parametrize('data, sentence', [(b'', file_texts.EMPTY_FILE), (b'Buy milk.\n', file_texts.NOT_SUBTITLES), (bytes(range(256)) * 40, file_texts.NOT_SUBTITLES),
                                            (b'WEBVTT\n\n', file_texts.NOT_SUBTITLES)])
def test_files_that_are_no_subtitles(tmp_path, data, sentence):
    (tmp_path / 'a.srt').write_bytes(data)
    with pytest.raises(MediaError) as problem:
        cues.read(tmp_path / 'a.srt')
    assert str(problem.value) == sentence.format(name='a.srt')


# ----- letters -----

SAMPLES = {
    'cp1252': ['¿Dónde está el niño? ¡Mañana será otro día!', 'Où est passé le garçon ? Ça va très bien, à bientôt.', 'Schöne Grüße aus München.',
               'Não há razões para isso, são só opções.', 'Hej, hvad gør du på søndag?', 'It’s over “now” – really…', 'Señor'],
    'cp1250': ['Zażółć gęślą jaźń, proszę się pośpieszyć.', 'Příliš žluťoučký kůň úpěl ďábelské ódy.', 'Árvíztűrő tükörfúrógép, köszönöm szépen.',
               'Nie wiem, dokąd idziesz.'],
    'cp1251': ['Привет, как дела? Я не знаю, что делать.', 'ПОМОГИТЕ! Где он?', 'Дякую, це дуже гарно, її тут немає.'],
    'cp1253': ['Καλημέρα, πού είσαι; Δεν ξέρω τίποτα.'], 'cp1254': ['Nasılsın? Çok teşekkür ederim, güneş doğdu, şimdi değil.'],
    'cp1255': ['שלום, מה שלומך היום? אני לא יודע.'], 'cp1256': ['مرحبا، كيف حالك اليوم؟ لا أعرف ماذا أفعل.'],
    'cp874': ['สวัสดีครับ คุณเป็นอย่างไรบ้าง ผมไม่รู้'], 'cp932': ['こんにちは、元気ですか？私は分かりません。'],
    'gb18030': ['你好，你在哪里？我不知道该怎么办。'], 'big5': ['你好，你在哪裡？我不知道該怎麼辦。'], 'cp949': ['안녕하세요, 잘 지내세요? 나는 몰라요.']}


@pytest.mark.parametrize('encoding, text', [(name, text) for name, all_ in SAMPLES.items() for text in all_])
def test_old_encodings_are_recognised(encoding, text):
    assert letters.decode(text.encode(encoding)) == (text, encoding, True)


@pytest.mark.parametrize('encoding', ['utf-8', 'utf-8-sig', 'utf-16'])
def test_unicode_is_no_guess(encoding):
    text, _, guessed = letters.decode('Niño 日本'.encode(encoding))
    assert text == 'Niño 日本' and not guessed


def test_utf_16_without_its_mark():
    for name in ('utf-16-le', 'utf-16-be'):
        assert letters.decode(SRT.encode(name)) == (SRT, name, True)


def test_the_users_choice_wins_and_every_choice_works():
    data = 'Привет'.encode('cp1251')
    assert letters.decode(data, 'cp1252') == ('Ïðèâåò', 'cp1252', False)
    for name in letters.ENCODINGS:
        assert letters.decode(b'\x81\xff abc', name)[0].endswith('abc')
    assert set(texts.ENCODINGS) == set(letters.ENCODINGS)


# ----- languages -----

def test_languages():
    assert [languages.short(code) for code in ('spa', 'ES', 'pt-BR', 'ger', 'und', '', 'qaa', '../x')] == ['es', 'es', 'pt', 'de', '', '', 'qaa', '']
    assert [languages.long(code) for code in ('es', 'ger', 'qaa', 'xx', '')] == ['spa', 'deu', 'qaa', 'und', 'und']
    names = ('film.es', 'film_eng', 'Film (2019) [fr]', 'film.es-MX', 'film.en.sdh', 'film', 'Made in de', 'es')
    assert [languages.of_name(name) for name in names] == ['es', 'en', 'fr', 'es', 'en', '', 'de', '']
    assert set(texts.LANGUAGES) == set(languages.SHORT)
