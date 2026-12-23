"""core/words.py: sizes, times and time left."""
import pytest

from core import language, words


@pytest.mark.parametrize('count, text', [
    (0, '0 KB'), (300, '1 KB'), (850_000, '850 KB'), (999_900, '1 MB'), (96_400_000, '96.4 MB'), (100_000_000, '100 MB'),
    (812_000_000, '812 MB'), (1_500_000_000, '1.5 GB'), (4_720_000_000, '4.72 GB'), (999_960_000, '1 GB')])
def test_size(count, text):
    assert words.size(count) == text


@pytest.mark.parametrize('seconds, digits, text', [
    (0, 0, '0:00'), (59.99, 0, '0:59'), (130, 0, '2:10'), (3723, 0, '1:02:03'), (130.4, 1, '2:10.4'), (59.96, 1, '0:59.9'),
    (0.3, 1, '0:00.3'), (-1, 0, '0:00'), (3600.25, 2, '1:00:00.25')])
def test_clock(seconds, digits, text):
    assert words.clock(seconds, digits) == text


def test_time_left():
    assert words.short_left(None) == words.about_left(None) == ''
    assert words.short_left(19) == '20 s left'
    assert words.about_left(1) == 'About 1 second left.'
    assert words.about_left(240) == 'About 4 minutes left.'
    assert words.about_left(58) == 'About 1 minute left.'
    assert words.short_left(3600) == '1 h left'
    assert words.short_left(5400) == '1 h 30 min left'


def test_time_left_in_spanish():
    language.use(language.SPANISH)
    try:
        assert words.about_left(60) == 'Falta cerca de 1 minuto.'
        assert words.shorter(100, 12) == '88% más chico'
    finally:
        language.use(language.ENGLISH)


def test_shorter():
    assert words.shorter(812, 96.4) == '88% smaller'
    assert words.shorter(100, 112) == '12% bigger'
    assert words.shorter(1000, 1001) == 'same size'
    assert words.shorter(100_000, 1) == '99% smaller'          # never "100% smaller"
    assert words.shorter(0, 5) == ''
