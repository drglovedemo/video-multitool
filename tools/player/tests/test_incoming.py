"""What arrives at the Player: videos, subtitles, photos, playlists and files whose name says nothing."""
import shutil

import pytest

from conftest import ffmpeg, make_clip
from tools.player import incoming, texts

from .helpers import add, film, new_page, page, playing, ready, stay, videos  # noqa: F401

SRT = '1\n00:00:00,100 --> 00:00:05,500\n{words}\n'


def words(path, said):
    path.write_text(SRT.format(words=said), 'utf-8')
    return path


@pytest.fixture
def heard(page):            # noqa: F811
    said = []
    page.ctx.bus.message.connect(said.append)
    return said


def test_files_are_sorted_out(tmp_path, videos):            # noqa: F811
    (tmp_path / 'note.txt').write_text('just words')
    (tmp_path / 'photo.jpg').write_bytes(b'x')
    words(tmp_path / 'a.srt', 'x')
    shutil.copy(videos[0], tmp_path / 'strange.xyz')
    found = incoming.sort_out([*videos, *(tmp_path / name for name in ('note.txt', 'photo.jpg', 'a.srt', 'strange.xyz', 'lost.mp4'))])
    assert [path.name for path in found.files] == ['a.mp4', 'b.mp4', 'c.mp4', 'strange.xyz']
    assert [path.name for path in found.words] == ['a.srt'] and found.photos == 1 and found.skipped == 2


def test_a_playlist_names_only_files_of_this_computer(tmp_path, videos):            # noqa: F811
    plain = videos[0].parent / 'evening.m3u'
    plain.write_text(f'#EXTM3U\n#EXTINF:2,A\n{videos[0].name}\n{videos[1]}\nhttps://example.com/x.mp4\n\\\\server\\share\\y.mp4\n'
                     f'//server/share/y.mp4\nlost.mp4\nnote.txt\n', 'utf-8')
    (plain.parent / 'there.txt').write_text('words')
    with plain.open('a', encoding='utf-8') as file:
        file.write('there.txt\n')
    found = incoming.playlist(plain)
    assert [path.name for path in found.files] == ['a.mp4', 'b.mp4'] and (found.elsewhere, found.missing, found.skipped) == (3, 2, 1)
    web = tmp_path / 'web.m3u8'
    web.write_text('#EXTM3U\n#EXT-X-TARGETDURATION:4\na.mp4\n')
    assert incoming.playlist(web) == incoming.Incoming(elsewhere=1)


def test_other_computers_are_never_asked(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(incoming.Path, 'is_file', lambda path: asked.append(str(path)) or False)
    file = tmp_path / 'a.m3u'
    file.write_bytes(b'\\\\server\\share\\y.mp4\n//server/share/z.mp4\nfile:///c:/x.mp4\n\\/server/share/w.mp4\n')
    assert incoming.playlist(file) == incoming.Incoming(elsewhere=4) and asked == []


def test_a_file_missing_from_a_playlist_is_called_missing(page, qtbot, videos, heard):            # noqa: F811
    file = videos[0].parent / 'evening.m3u'
    file.write_text(f'{videos[0].name}\nlost.mp4\n', 'utf-8')
    page.accept_files([file])
    qtbot.waitUntil(lambda: any(texts.LIST_MISSING.format(count=1) in line for line in heard), timeout=10000)
    assert not any(texts.LIST_LEFT_OUT.format(count=1) in line for line in heard)


def test_photos_and_notes_leave_the_open_film_alone(page, qtbot, videos, tmp_path, heard):            # noqa: F811
    add(page, qtbot, videos[:1])
    (tmp_path / 'photo.jpg').write_bytes(b'x')
    (tmp_path / 'note.txt').write_text('just words')
    page.accept_files([tmp_path / 'photo.jpg', tmp_path / 'note.txt'])
    qtbot.waitUntil(lambda: any(texts.NO_PHOTOS in line for line in heard), timeout=10000)
    assert len(page.session.queue) == 1 and page.session.current.name == 'a.mp4' and not page.session.notice


# ----- subtitles -----

def test_the_file_beside_the_video_is_shown_by_itself(page, qtbot, videos):            # noqa: F811
    words(videos[2].with_name('c.es.srt'), 'Hola')
    words(videos[2].with_name('c.en.srt'), '<i>Hello</i>')
    add(page, qtbot, videos[2:])
    qtbot.waitUntil(lambda: page.player._words is not None, timeout=5000)
    names = [action.text() for action in page.subtitles.menu.actions()]
    assert names == [texts.SUBTITLES_OFF, 'English (file)', 'Español (file)', '', texts.CHOOSE_WORDS]
    assert page.subtitles.menu.actions()[1].isChecked()
    page.session.seek(1.0)
    assert page.player.subtitle == 'Hello'
    page.session.seek(5.8)
    assert page.player.subtitle == ''
    page.session.next_track('subtitles')
    page.session.seek(1.0)
    qtbot.waitUntil(lambda: page.player.subtitle == 'Hola', timeout=5000)
    page.session.next_track('subtitles')                    # after the last one: none
    assert page.player.subtitle == '' and page.session.track('subtitles') is None


def test_off_stays_off_and_a_language_is_kept(new_page, qtbot, videos):            # noqa: F811
    for name in 'abc':
        words(videos[0].with_name(f'{name}.srt'), f'plain {name}')
        words(videos[0].with_name(f'{name}.es.srt'), f'Hola {name}')
    first = new_page()
    add(first, qtbot, videos)
    qtbot.waitUntil(lambda: first.player.subtitle == '' and first.player._words is not None, timeout=5000)
    first.session.set_track('subtitles', videos[0].with_name('a.es.srt'))
    first.session.go(1)
    ready(first, qtbot)
    assert first.session.track('subtitles').name == 'b.es.srt'
    first.session.set_track('subtitles', None)
    first.session.go(1)
    ready(first, qtbot)
    assert first.session.track('subtitles') is None
    first.shutdown()
    again = new_page()
    ready(again, qtbot)
    assert again.session.track('subtitles') is None


@pytest.mark.parametrize('mark, there', [('forced', True), ('default', True), ('0', False)])
def test_what_the_video_asks_for_is_shown(page, qtbot, tmp_path, mark, there):            # noqa: F811
    words(tmp_path / 'x.srt', 'Forced words')
    ffmpeg('-f', 'lavfi', '-i', 'color=gray:s=160x90:r=10:d=3', '-i', tmp_path / 'x.srt', '-map', 0, '-map', 1, '-c:v', 'libx264', '-c:s', 'srt',
           '-metadata:s:s:0', 'language=eng', '-disposition:s:0', mark, tmp_path / 'film.mkv')
    add(page, qtbot, [tmp_path / 'film.mkv'])
    assert (page.session.track('subtitles') == 0) is there


def test_dropped_subtitles_go_to_the_open_film(page, qtbot, videos, tmp_path, heard):            # noqa: F811
    file = words(tmp_path / 'anything.srt', 'Dropped')
    page.accept_files([file])
    qtbot.waitUntil(lambda: texts.WORDS_NEED_VIDEO in heard, timeout=10000)
    add(page, qtbot, videos[2:])
    page.session.toggle()
    playing(page, qtbot, 'c.mp4')
    page.accept_files([file])
    qtbot.waitUntil(lambda: page.player.subtitle == 'Dropped', timeout=10000)
    assert page.player.playing and len(page.session.queue) == 1


def test_subtitles_dropped_with_their_video(page, qtbot, videos, tmp_path):            # noqa: F811
    page.accept_files([words(tmp_path / 'other.srt', 'Together'), videos[2]])
    qtbot.waitUntil(lambda: len(page.session.queue) == 1, timeout=10000)
    ready(page, qtbot)
    qtbot.waitUntil(lambda: page.player._words is not None, timeout=5000)
    assert page.session.track('subtitles').name == 'other.srt'


def test_each_part_gets_its_own_subtitles(page, qtbot, tmp_path, heard):            # noqa: F811
    parts = [make_clip(tmp_path / f'part {number}.mp4', seconds=1) for number in (1, 10)]
    folder = tmp_path / 'elsewhere'
    folder.mkdir()
    page.accept_files([*parts, *(words(folder / f'{name}.srt', name) for name in ('part 10', 'part 1', 'other'))])
    qtbot.waitUntil(lambda: len(page.session.queue) == 2, timeout=10000)
    ready(page, qtbot)
    assert [entry.chosen_words.name for entry in page.session.queue.entries] == ['part 1.srt', 'part 10.srt']
    assert any(texts.WORDS_ADDED_MANY.format(count=2) in line for line in heard)


def test_a_broken_subtitle_file_is_said(page, qtbot, videos, tmp_path, heard):            # noqa: F811
    add(page, qtbot, videos[:1])
    (tmp_path / 'broken.srt').write_text('nothing with a time in it')
    page.accept_files([tmp_path / 'broken.srt'])
    qtbot.waitUntil(lambda: any('broken.srt cannot be read' in line for line in heard), timeout=10000)
    assert page.session.track('subtitles') is None and page.session.current.words == []


# ----- the folder -----

def test_next_goes_on_with_the_folder(page, qtbot, tmp_path):            # noqa: F811
    paths = [make_clip(tmp_path / f'part {number}.mp4', seconds=1) for number in (1, 2, 10)]
    add(page, qtbot, paths[:1])
    qtbot.waitUntil(lambda: page.keys.next.isEnabled(), timeout=5000)
    page.session.go(1)
    ready(page, qtbot)
    assert [entry.name for entry in page.session.queue.entries] == ['part 1.mp4', 'part 2.mp4'] and not page.player.playing
    page.session.toggle()
    qtbot.waitUntil(lambda: page.player.position > 0.9 and not page.player.playing, timeout=10000)
    stay(qtbot)
    assert page.session.current.name == 'part 2.mp4'        # by itself only when somebody wants that
    page.session.set_folder(True)
    page.session.toggle()
    qtbot.waitUntil(lambda: page.session.current.name == 'part 10.mp4', timeout=10000)


# ----- a song's cover -----

def test_a_songs_cover_is_shown(page, qtbot, tmp_path):            # noqa: F811
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=300x200', '-frames:v', 1, tmp_path / 'cover.jpg')
    ffmpeg('-f', 'lavfi', '-i', 'sine=440:d=2', '-i', tmp_path / 'cover.jpg', '-map', 0, '-map', 1, '-c:a', 'libmp3lame', '-c:v', 'copy',
           '-disposition:v', 'attached_pic', tmp_path / 'song.mp3')
    add(page, qtbot, [tmp_path / 'song.mp3'])
    qtbot.waitUntil(lambda: page.session.cover is not None, timeout=10000)
    colour = page.picture.grab().toImage().pixelColor(page.picture.width() // 2, page.picture.height() // 2)
    assert colour.red() > 200 and colour.green() < 60 and page.picture.hint.text() == ''
    qtbot.waitUntil(lambda: page.session.current in page.session.pictures, timeout=10000)


def test_av1_that_does_not_play_has_a_sentence_of_its_own(page, qtbot, videos):            # noqa: F811
    from dataclasses import replace
    add(page, qtbot, videos[:1])
    session = page.session
    session.clip = replace(session.clip, video=replace(session.clip.video, codec='av1'))
    session._failed('')
    assert session.notice == texts.CANNOT_PLAY_AV1 and page.reason.text() == texts.CANNOT_PLAY_AV1
