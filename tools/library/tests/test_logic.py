"""The list behind the page: folders, what is remembered, searching and sorting, and what plays where."""
import json
import time
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import make_clip
from core import tags
from core import texts as core_texts
from core.errors import Cancelled, MultitoolError
from core.media import AudioTrack
from core.proc import CancelToken
from tools.library import logic, plays, texts
from tools.library.logic import Known, Video


def names(videos):
    return [video.name for video in videos]


# ----- folders -----

def test_a_folder_inside_another_counts_once(tmp_path):
    top, inside, other = str(tmp_path / 'a'), str(tmp_path / 'a' / 'b'), str(tmp_path / 'ab')
    assert logic.with_places([], [inside]) == ([inside], [inside])
    assert logic.with_places([inside], [top]) == ([top], [top])
    assert logic.with_places([top], [inside, other]) == ([top, other], [other])         # "ab" is not inside "a"
    assert logic.with_places([], [inside, top]) == ([top], [top])
    assert logic.usable_places(['x', 3, '', None]) == ['x'] and logic.usable_places('x') == []


def test_only_new_and_changed_files_are_read_again(tmp_path):
    folder = tmp_path / 'Videos'
    folder.mkdir()
    for name in ('a.mp4', 'b.mkv', 'notes.txt'):
        (folder / name).write_bytes(b'x' * 10)
    videos, missing = logic.look([str(folder)], {})
    assert [video.path.name for video in videos] == ['a.mp4', 'b.mkv'] and not missing and not any(video.ready for video in videos)
    for video in videos:
        video.ready, video.title = True, 'read'
    known = {video.key: video for video in videos}
    (folder / 'b.mkv').write_bytes(b'y' * 11)
    (folder / 'c.mov').write_bytes(b'z')
    again, _ = logic.look([str(folder), str(folder / 'a.mp4')], known)
    assert [(video.path.name, video.ready) for video in again] == [('a.mp4', True), ('b.mkv', False), ('c.mov', False)]


def test_the_videos_of_a_drive_that_is_off_stay_listed(tmp_path):
    gone = tmp_path / 'Drive'
    known = {video.key: video for video in (Video(gone / '2.mp4', ready=True, title='Two'), Video(gone / '1.mp4', ready=True),
                                            Video(tmp_path / 'other' / '3.mp4', ready=True))}
    videos, missing = logic.look([str(gone)], known)
    assert missing == [str(gone)] and [(video.path.name, video.away) for video in videos] == [('1.mp4', True), ('2.mp4', True)]
    gone.mkdir()
    assert logic.look([str(gone)], known) == ([], [])


@pytest.mark.alone
def test_a_thousand_single_files_are_added_at_once(tmp_path):
    """Comparing each with each took seconds, in the window's thread."""
    many = [str(tmp_path / 'videos' / f'{number}.mp4') for number in range(3000)]
    began = time.perf_counter()
    places, fresh = logic.with_places(many[:1500], many)
    assert places == many and fresh == many[1500:] and time.perf_counter() - began < 0.5
    assert logic.with_places(places, [str(tmp_path / 'videos')]) == ([str(tmp_path / 'videos')],) * 2


def test_a_file_that_is_gone_is_told_apart_from_a_drive_that_is_off(tmp_path):
    here, off = tmp_path / 'one.mp4', tmp_path / 'Drive' / 'two.mp4'
    known = {video.key: video for video in (Video(here, ready=True), Video(off, ready=True))}
    videos, missing = logic.look([str(here), str(off)], known)
    assert [(video.away, video.gone) for video in videos] == [(True, True), (True, False)] and len(missing) == 2
    assert logic.sorted_out([here, off, __file__]) == ([Path(__file__)], [here], [off])
    with pytest.raises(logic.Gone, match=r'one\.mp4'):
        logic.check_there(here)
    with pytest.raises(MultitoolError) as told:
        logic.check_there(off)
    assert str(told.value) == texts.AWAY_TIP


def test_looking_can_be_stopped(tmp_path):
    token = CancelToken()
    token.cancel()
    with pytest.raises(Cancelled):
        logic.look([str(tmp_path)], {}, token)


# ----- what is remembered -----

def test_what_was_read_comes_back(tmp_path):
    known = Known(tmp_path / 'deep' / 'library.json')
    one = Video(tmp_path / 'ñandú ☃.mp4', 5, 6, ready=True, title='T', year='2020', show='S', season=0, episode=3, cover=True,
                seconds=1.5, codec='h264')
    assert known.save([one, Video(tmp_path / 'unread.mp4'), Video(tmp_path / 'bad.mp4', ready=True, problem='no')])
    assert known.load() == {one.key: one}


def test_an_older_memory_keeps_its_videos_and_they_are_read_once_more(tmp_path):
    """It knows neither the size of the picture nor when the file came."""
    file, known = tmp_path / 'a.mp4', Known(tmp_path / 'library.json')
    file.write_bytes(b'x')
    stat = file.stat()
    known.save([Video(file, stat.st_size, stat.st_mtime_ns, ready=True, title='Kept')])
    saved = json.loads(known.path.read_text('utf-8'))
    for name in logic.LATER:
        del saved['videos'][str(file)][name]
    del saved['unreadable']
    known.path.write_text(json.dumps(saved), 'utf-8')
    videos, _ = logic.look([str(tmp_path)], known.load())
    assert [(video.title, video.ready, video.old) for video in videos] == [('Kept', True, True)] and videos[0].added
    known.save(videos)                                          # stopped before it was read: the next time again
    assert [video.old for video in known.load().values()] == [True]


def test_only_a_file_that_is_no_video_is_remembered_as_unreadable(tmp_path, monkeypatch):
    known, name = Known(tmp_path / 'library.json'), 'bad.mp4'
    (tmp_path / name).write_bytes(b'x')
    (tmp_path / 'busy.mp4').write_bytes(b'x')
    stats = {each: (tmp_path / each).stat() for each in (name, 'busy.mp4')}
    known.save([Video(tmp_path / each, stat.st_size, stat.st_mtime_ns, ready=True,
                      problem=core_texts.MEDIA_NOT_MEDIA.format(name=each) if each == name else 'Access was denied.') for each, stat in stats.items()])
    loaded = known.load()
    assert [video.path.name for video in loaded.values()] == [name]
    assert {video.path.name: video.ready for video in logic.look([str(tmp_path)], loaded)[0]} == {name: True, 'busy.mp4': False}
    assert not any(video.ready for video in logic.look([str(tmp_path)], known.load(), again=True)[0])
    monkeypatch.setattr(core_texts, 'MEDIA_NOT_MEDIA', 'No se pudo leer {name}.')               # the app speaks another language now
    assert not known.load()


@pytest.mark.parametrize('text', ['', '{', '[]', '{"version": 99, "videos": {}}', '{"version": 1}', '{"version": 1, "videos": {"a": {}}}',
                                  '{"version": 1, "videos": {"a": 4}}', '\0'])
def test_a_damaged_memory_only_means_reading_again(tmp_path, text):
    (tmp_path / 'library.json').write_text(text, 'utf-8')
    assert Known(tmp_path / 'library.json').load() == {}


def test_an_odd_entry_is_left_out(tmp_path):
    known = Known(tmp_path / 'library.json')
    known.save([Video(tmp_path / 'a.mp4', ready=True), Video(tmp_path / 'b.mp4', ready=True)])
    data = json.loads(known.path.read_text('utf-8'))
    data['videos'][str(tmp_path / 'a.mp4')]['season'] = 'x'
    known.path.write_text(json.dumps(data), 'utf-8')
    assert [video.path.name for video in known.load().values()] == ['b.mp4']


# ----- one file -----

def test_a_file_says_what_it_is(tmp_path):
    plain = make_clip(tmp_path / 'plain.mkv', seconds=2)
    path = tags.write(plain, tmp_path / 'full.mkv', {'title': 'North', 'show': 'Coast', 'season': 1, 'episode': 2, 'year': '2023'})
    video = logic.read_video(path)
    assert (video.title, video.show, video.season, video.episode, video.year, video.codec, video.cover, video.problem) == (
        'North', 'Coast', 1, 2, '2023', 'h264', False, '')
    assert video.ready and video.size == path.stat().st_size and video.changed == path.stat().st_mtime_ns and abs(video.seconds - 2) < 0.2
    (tmp_path / 'bad.mp4').write_bytes(b'nothing' * 99)
    assert logic.read_video(tmp_path / 'bad.mp4').problem and logic.read_video(tmp_path / 'gone.mp4').problem


# ----- searching and sorting -----

SHELF = [Video(Path('/v/Canción 2.mp4'), 30, title='Canción de cuna', year='2020', codec='hevc', seconds=9),
         Video(Path('/v/Episode 10.mkv'), 10, show='Coast', season=1, episode=10, codec='h264', seconds=5),
         Video(Path('/v/Episode 2.mkv'), 20, show='Coast', season=1, episode=2, codec='h264'),
         Video(Path('/w/zoo.avi'), 5, codec='mpeg4', year='1999', seconds=7)]


@pytest.mark.parametrize('words, found', [('cancion', 1), ('CUNA 2020', 1), ('h.265', 1), ('coast 10', 1), ('coast', 2), ('  ', 4),
                                          ('penguins', 0), ('avi', 1)])
def test_searching(words, found):
    assert len(logic.arranged(SHELF, words)) == found


def test_sorting_puts_what_has_no_value_last_both_ways():
    assert names(logic.arranged(SHELF, column='title')) == ['Canción de cuna', 'Episode 2', 'Episode 10', 'zoo']
    assert names(logic.arranged(SHELF, column='show'))[:2] == ['Episode 2', 'Episode 10']
    assert names(logic.arranged(SHELF, column='year')) == ['zoo', 'Canción de cuna', 'Episode 10', 'Episode 2']
    assert names(logic.arranged(SHELF, column='year', down=True)) == ['Canción de cuna', 'zoo', 'Episode 10', 'Episode 2']
    assert names(logic.arranged(SHELF, column='length', down=True))[-1] == 'Episode 2'
    for column in logic.SORTS:
        for down in (False, True):
            assert len(logic.arranged(SHELF, column=column, down=down)) == 4
    logic.arranged([Video(Path('/v') / ('9' * 200), title='9' * 9000), *SHELF], column='title')


# ----- what plays where -----

def clip(name='a.mp4', codec='h264', sound='aac', **video):
    values = dict(codec=codec, width=1920, height=1080, fps=Fraction(30), variable=False, pixels='yuv420p', bits=8, hdr='', dolby_vision=False,
                  interlaced=False, rotation=0) | video
    track = AudioTrack(1, sound, 2, 48000, 'eng', '', True, 0, None) if sound else None
    return SimpleNamespace(path=Path(name), video=SimpleNamespace(**values), sound=track)


@pytest.mark.parametrize('made, phone, tv', [
    (clip(), 0, 0), (clip('a.mov'), 0, 1), (clip('a.mkv'), 1, 0), (clip('a.mkv', sound='dts'), 2, 1), (clip(codec='hevc'), 1, 1),
    (clip(bits=10, pixels='yuv420p10le'), 1, 1), (clip(width=3840, height=2160), 0, 1), (clip('a.webm', 'vp9', 'opus'), 3, 3),
    (clip(fps=Fraction(120)), 1, 1), (clip(hdr='pq'), 1, 1), (clip(sound=None), 0, 0), (clip('a.avi', 'mpeg4', 'mp3'), 2, 2)])
def test_what_may_not_play(made, phone, tv):
    assert [len(answer.reasons) for answer in plays.answers(made)] == [phone, tv]


def test_what_is_inside_in_words():
    assert plays.video_line(clip(rotation=90, hdr='pq', bits=10, fps=Fraction(30000, 1001))) == (
        'H.264, 1920 × 1080, 29.97 frames per second, 10-bit colour, HDR10, turned 90°')
    assert plays.sound_line(clip().sound) == 'English, AAC, stereo'
    assert plays.language('und') == '' and plays.language('spa') == texts.LANGUAGES['es'] and plays.language('qqq') == 'qqq'
    assert plays.codec_name('pcm_s16le') == 'PCM' and plays.codec_name('some_new') == 'SOME NEW'
