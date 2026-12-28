"""The order files come in, which of them a page can use, and what is said of the rest (core/folders.py, core/intake.py, core/bus.py)."""
from __future__ import annotations

import random

import pytest

from core import folders, intake, media, page_texts as texts
from core.bus import Bus

EPISODES = ['Episode 1.mp4', 'Episode 2.mp4', 'Episode 10.mp4', 'Episode 11.mp4']


def made(folder, *names):
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(b'x')
    return [folder / name for name in names]


def names(paths):
    return [path.name for path in paths]


def test_a_folder_comes_in_the_order_people_count_in(tmp_path):
    made(tmp_path, *reversed(EPISODES))
    assert names(media.collect([tmp_path])[0]) == EPISODES


def test_files_of_one_folder_stay_together_and_season_2_comes_before_season_10(tmp_path):
    made(tmp_path, 'Season 10/1.mp4', 'Season 2/10.mp4', 'Season 2/9.mp4', 'Season 2/extra/3.mp4', 'zebra.mp4', 'Season 2 bonus/1.mp4')
    found = [path.relative_to(tmp_path.resolve()).as_posix() for path in intake.take([tmp_path]).files]
    assert found == ['zebra.mp4', 'Season 2/9.mp4', 'Season 2/10.mp4', 'Season 2/extra/3.mp4', 'Season 2 bonus/1.mp4', 'Season 10/1.mp4']


def test_what_is_dropped_comes_in_the_order_of_names_and_what_a_list_sends_keeps_its_own():
    bus, got = Bus(), []
    bus.receiver = lambda target, paths: got.append(paths)
    mixed = ['/v/Episode 10.mp4', '/v/Episode 1.mp4', '/v/Episode 2.mp4']
    bus.send('join', mixed)
    bus.send('join', mixed, arranged=True)
    assert got == [['/v/Episode 1.mp4', '/v/Episode 2.mp4', '/v/Episode 10.mp4'], mixed]


def test_a_page_can_ask_whether_files_are_the_rest_of_a_selection():
    bus, asked = Bus(), []
    bus.receiver = lambda target, paths: asked.append(bus.rest)
    bus.send('player', ['/a.mp4'])
    bus.send('player', ['/b.mp4'], rest=True)
    assert asked == [False, True] and bus.rest is False
    bus.receiver = lambda target, paths: 1 / 0
    with pytest.raises(ZeroDivisionError):
        bus.send('player', ['/b.mp4'], rest=True)
    assert bus.rest is False


def test_late_files_go_to_their_place_among_those_they_came_with():
    before, after = ['/x/zoo.mp4', '/x/ant.mp4'], ['/y/last.mp4']
    for _ in range(20):
        come = [f'/v/{name}' for name in EPISODES]
        random.shuffle(come)
        first, late = come[:1], come[1:]
        assert folders.put_among([*before, *first, *after], first, late) == [*before, *(f'/v/{name}' for name in EPISODES), *after]
    assert folders.put_among(before, [], ['/v/2.mp4', '/v/1.mp4']) == [*before, '/v/1.mp4', '/v/2.mp4']      # nothing it came with
    held = [{'path': '/v/10.mp4'}]
    assert [item['path'] for item in folders.put_among(held, held, [{'path': '/v/9.mp4'}], lambda item: item['path'])] == ['/v/9.mp4', '/v/10.mp4']


@pytest.mark.parametrize('name, kind', [('a.MP4', 'video'), ('a.mp3', 'audio'), ('a.jpg', 'image'), ('a.en.srt', 'subtitles'), ('a.m3u8', 'playlist'),
                                        ('a.txt', 'other'), ('a.strange', None), ('noending', None)])
def test_the_kinds(name, kind):
    assert intake.kind_of(name) == kind


def test_what_is_plainly_something_else_is_left_out_and_named(tmp_path):
    film, words, photo, odd = made(tmp_path, 'film.mp4', 'film.srt', 'photo.jpg', 'odd.xyz')
    taken = intake.take([film, words])
    assert names(taken.files) == ['film.mp4'] and taken.left('subtitles') == [words]
    assert taken.note() == '“film.srt” is a subtitle file, so it was left out: this page takes videos.'
    assert taken.said(1).startswith('Added 1 file. “film.srt”')
    both = intake.take([words, photo], ('video', 'audio'))
    assert both.files == [] and both.nothing() == '2 files were left out: this page takes videos and music.'
    assert intake.take([odd]).files == [odd.resolve()]                          # nobody knows this ending: it is tried
    assert names(intake.take([words, film], ('video', 'subtitles')).files) == ['film.srt', 'film.mp4']


def test_a_song_a_gif_and_a_video_are_still_tried_where_they_may_be_of_use(tmp_path):
    song, moving, film = made(tmp_path, 'song.ogg', 'cat.gif', 'film.mp4')
    assert len(intake.take([song, moving, film]).files) == 3                    # the page says what is wrong with one
    assert intake.take([moving], ('audio',)).left_out == [moving]
    assert intake.take([film], ('audio', 'image')).files == [film.resolve()]    # its sound
    assert intake.take([film], ('image',)).nothing() == '“film.mp4” is a video, so it was left out: this page takes pictures.'


def test_what_is_not_there_or_not_in_a_folder_is_said(tmp_path):
    made(tmp_path / 'texts', 'a.txt')
    assert intake.take([tmp_path / 'gone.mp4']).nothing() == 'gone.mp4 could not be found (moved or deleted).'
    assert intake.take([tmp_path / 'texts'], ('image', 'video')).nothing() == 'Nothing was added: there are no pictures or videos there.'
    assert media.collect([tmp_path / 'gone.mp4', *made(tmp_path, 'b.txt')]) == ([], ['gone.mp4 (not found)', 'b.txt'])


def test_every_sentence_is_there_for_every_kind(in_language):
    for kind in texts.LEFT_OUT_ONE:
        assert '{' not in texts.LEFT_OUT_ONE[kind].format(name='x', wanted=intake.wanted(('video', 'audio', 'image')))
    assert set(texts.WANTED) == set(intake._ORDER) and set(texts.LEFT_OUT_ONE) == {*media._KINDS, *intake._KINDS}
