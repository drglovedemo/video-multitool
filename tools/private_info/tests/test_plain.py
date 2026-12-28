"""The page's words: dates and places as people write them, equal ones once."""
import pytest

from tools.private_info import plain, texts, texts_es_mx
from tools.private_info.findings import Finding


@pytest.mark.parametrize('was, shown', [
    ('2001:02:03 04:05:06', '3 February 2001, 04:05'), ('2001-02-03T04:05:06.000000Z', '3 February 2001, 04:05 (world time, UTC)'),
    ('2001-02-03 04:05Z', '3 February 2001, 04:05 (world time, UTC)'), ('2001-02-03T04:05:06+0000', '3 February 2001, 04:05 (world time, UTC)'),
    ('2001-02-03T04:05:06-0600', '3 February 2001, 04:05'), ('2001-02-03', '3 February 2001'), ('2001', '2001'),
    ('2001-13-03', '2001-13-03'), ('some day', 'some day')])
def test_dates(was, shown):
    assert plain.say('date', was) == shown


@pytest.mark.parametrize('was, shown', [
    ('+12.3456-045.6789/', '12.3456, −45.6789'), ('12.34556, -45.67889', '12.3456, −45.6789'),
    ('+12.3456-045.6789+123.456/', '12.3456, −45.6789'), ('-12.3456+045.6789CRSWGS_84/', '−12.3456, 45.6789')])
def test_places(was, shown):
    assert plain.say('place', was) == f'{shown} (where it was made)'


def test_a_place_in_words_and_numbers_that_are_none_stay():
    assert plain.say('place', 'By the river') == 'By the river' and plain.say('place', '95, 200') == '95, 200'


def test_names_of_programs_become_words():
    assert plain.say('other', 'com.apple.quicktime.live-photo.auto: 1') == 'live photo auto: 1'
    assert plain.say('other', 'handler_name: Made up') == texts.TRACK_NAME.format(name='Made up')
    assert plain.say('other', texts.UNREAD.format(where='moov/udta/CAMx')) == texts.UNREAD_PLAIN
    assert plain.say('text', 'com.apple.quicktime.x: 1') == 'com.apple.quicktime.x: 1'         # words of a person stay


def test_equal_ones_once_in_the_order_of_the_kinds_with_the_exact_words():
    found = plain.lines([Finding('text', 'b'), Finding('date', '2001:02:03 04:05:06'), Finding('place', '+12.3456-045.6789/'),
                         Finding('date', '2001-02-03 04:05:06'), Finding('place', '12.34560, -45.67890')])
    assert [(one.kind, one.says) for one in found] == [('place', '12.3456, −45.6789 (where it was made)'),
                                                       ('date', '3 February 2001, 04:05'), ('text', 'b')]
    assert found[1].exact == '2001:02:03 04:05:06\n2001-02-03 04:05:06' and not found[2].exact


def test_in_spanish(monkeypatch):
    for name in ('MONTHS', 'DAY', 'DAY_TIME', 'SPOT'):
        monkeypatch.setattr(texts, name, getattr(texts_es_mx, name), raising=False)
    assert plain.say('date', '2001:02:03 04:05:06') == '3 de febrero de 2001, 04:05'
    assert plain.say('place', '+12.3456-045.6789/') == '12.3456, −45.6789 (donde se hizo)'
