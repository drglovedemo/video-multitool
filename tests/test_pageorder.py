"""Where each page stands (app/pageorder.py): the rules alone, without a window."""
import json

import pytest

from app.pageorder import Order, Place, arranged, everywhere, from_saved, standard, to_save

PAGES = [Place('convert'), Place('qr', False), Place('trim'), Place('images', False), Place('player'), Place('library'), Place('join')]
STANDARD = Order(('convert', 'trim', 'player', 'library', 'join'), ('qr', 'images'))
MINE = ['player', 'join', 'convert', 'library', 'trim']


def saved(bar, extras=('qr', 'images')) -> dict:
    return json.loads(json.dumps({'bar': list(bar), 'extras': list(extras)}))        # as it comes out of the file


def test_the_standard_order_is_not_saved():
    assert standard(PAGES) == STANDARD == from_saved(PAGES, None) and to_save(PAGES, STANDARD) is None


def test_an_order_comes_back_as_it_was_saved():
    order = arranged(PAGES, MINE)
    assert order == Order(tuple(MINE), ('qr', 'images')) == from_saved(PAGES, json.loads(json.dumps(to_save(PAGES, order))))


def test_pages_go_into_extras_and_out_of_it():
    order = from_saved(PAGES, saved(['images', 'player', 'convert'], ['trim', 'join', 'library', 'qr']))
    assert order == Order(('images', 'player', 'convert'), ('qr', 'trim', 'library', 'join')), 'first those that belong there'


@pytest.mark.parametrize('new, bar, expected', [
    ('trim', ['player', 'join', 'convert', 'library'], ['player', 'join', 'convert', 'trim', 'library']),      # behind the one before it
    ('convert', ['player', 'join', 'trim', 'library'], ['player', 'join', 'convert', 'trim', 'library']),      # nothing before it: before the next
    ('join', ['library', 'player', 'convert', 'trim'], ['library', 'join', 'player', 'convert', 'trim'])])
def test_a_new_page_stands_among_its_neighbours(new, bar, expected):
    assert list(from_saved(PAGES, saved(bar)).bar) == expected


def test_two_new_pages_beside_each_other_keep_their_order():
    assert from_saved(PAGES, saved(['join', 'convert', 'library'])).bar == ('join', 'convert', 'trim', 'player', 'library')


def test_a_new_page_of_extras_goes_there():
    assert from_saved(PAGES, saved(MINE, ['images'])) == Order(tuple(MINE), ('qr', 'images'))


def test_a_page_that_is_gone_is_left_out():
    order = from_saved(PAGES, saved(['player', 'karaoke', 'join', 'convert', 'library', 'trim'], ['qr', 'images', 'tarot']))
    assert order == Order(tuple(MINE), ('qr', 'images'))


def test_when_no_page_of_the_bar_is_left_the_standard_order_is_back():
    assert from_saved(PAGES, saved(['karaoke'], [page.id for page in PAGES])) == STANDARD


@pytest.mark.parametrize('broken', [
    7, 'player', [], ['player'], {}, {'bar': MINE}, {'bar': None, 'extras': []}, {'bar': 'player', 'extras': []}, {'bar': [1, 2], 'extras': []},
    {'bar': [['player']], 'extras': []}, {'bar': ['player', 'player'], 'extras': []}, {'bar': ['player'], 'extras': ['player']}, True])
def test_a_damaged_setting_gives_the_standard_order(broken):
    assert from_saved(PAGES, broken) == STANDARD


def test_lists_of_all_pages_follow_the_bar_and_keep_extras_where_it_was():
    assert everywhere(PAGES, STANDARD) == [page.id for page in PAGES]
    assert everywhere(PAGES, arranged(PAGES, MINE)) == ['player', 'qr', 'join', 'images', 'convert', 'library', 'trim']
    order = arranged(PAGES, ['images', 'player', 'convert'])
    assert sorted(everywhere(PAGES, order)) == sorted(page.id for page in PAGES)
    assert [page for page in everywhere(PAGES, order) if page in order.bar] == ['images', 'player', 'convert']
