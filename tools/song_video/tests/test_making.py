"""Real videos out of made-up songs and pictures, looked at with ffprobe and picture by picture."""
import json
import math
import os
import struct
from array import array
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QColor, QColorSpace, QImage

from conftest import ffmpeg, make_clip, snapshot
from core import encode, hidden, media, proc
from core.errors import Cancelled, MultitoolError
from core.proc import CancelToken
from tools.song_video import logic, maker, pictures, sound, texts
from tools.song_video.logic import Look, Source
from tools.song_video.tests import samples

FOLDER = 'Song videos'


@pytest.fixture
def folder(tmp_path):
    made = tmp_path / 'Mine'
    made.mkdir()
    return made


def read(path, *own, **more):
    song = sound.read_song(path)
    song.pictures = [Source(one) for one in own]
    for key, value in more.items():
        setattr(song, key, value)
    return song


def probe(path) -> tuple[dict, dict, dict]:
    done = hidden.run([proc.exe('ffprobe'), '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', str(path)],
                      capture_output=True, text=True)
    info = json.loads(done.stdout)
    video, audio = info['streams']
    return video, audio, info['format']


def raw(path, *how) -> bytes:
    return hidden.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-i', str(path), *how, '-'], capture_output=True).stdout


def colours(path) -> list[str]:
    """The name of the colour in the middle of each picture of the video."""
    data = raw(path, '-vf', 'crop=16:16,scale=1:1', '-pix_fmt', 'rgb24', '-f', 'rawvideo')
    return [min(samples.COLOURS, key=lambda name: math.dist(samples.COLOURS[name], data[at:at + 3])) for at in range(0, len(data), 3)]


def loudness(path, piece=0.1) -> list[float]:
    """The loudest moment of each tenth of a second."""
    heard = array('h', raw(path, '-map', '0:a', '-ac', '1', '-ar', '8000', '-f', 's16le'))
    step = round(8000 * piece)
    return [max(map(abs, heard[at:at + step])) / 32768 for at in range(0, len(heard) - step + 1, step)]


# ----- the format -----

@pytest.mark.parametrize('shape', logic.SHAPES)
def test_the_video_is_what_sites_and_phones_take(guard, folder, shape):
    song = read(samples.song(folder / 'song.wav', 2), samples.picture(folder / 'red.png'))
    made = maker.make(song.order(Look(shape)), guard, FOLDER)
    video, audio, whole = probe(made.path)
    assert (video['codec_name'], video['profile'], video['pix_fmt']) == ('h264', 'High', 'yuv420p')
    assert (video['width'], video['height']) == logic.SHAPES[shape] and video.get('sample_aspect_ratio', '1:1') == '1:1'
    assert video['r_frame_rate'] == video['avg_frame_rate'] == '30/1' and int(video['nb_read_frames']) == 60
    assert video['level'] <= 41 and video['color_space'] == 'bt709' and video['color_range'] == 'tv'
    assert (audio['codec_name'], audio['sample_rate'], audio['channels']) == ('aac', '44100', 2)
    assert made.path.name == f'song {shape.replace(":", "x")}.mp4' and made.path.parent == guard.folder(FOLDER)
    data = made.path.read_bytes()
    assert 0 < data.index(b'moov') < data.index(b'mdat')            # fast start
    assert not (whole.get('tags') or {}).get('title')


KINDS = {'song.mp3': (), 'song.wav': ('-c:a', 'pcm_s24le'), 'song.flac': (), 'song.m4a': (), 'song.aac': (), 'song.ogg': ('-c:a', 'libvorbis'),
         'song.opus': ('-c:a', 'libopus', '-ar', 48000), 'song.aiff': ()}


@pytest.mark.parametrize('name', KINDS)
def test_every_kind_of_song_keeps_its_length(guard, folder, name):
    song = read(samples.song(folder / name, 2.5, more=KINDS[name]), samples.picture(folder / 'red.png'))
    assert song.seconds == pytest.approx(2.5, abs=0.06) and not song.notes and max(song.peaks) > 0.05
    video, audio, _ = probe(maker.make(song.order(Look('1:1')), guard, FOLDER).path)
    assert float(audio['duration']) == pytest.approx(song.seconds, abs=0.05)
    assert float(video['duration']) == pytest.approx(song.seconds, abs=0.05)


def test_mono_at_a_high_rate_becomes_stereo_as_loud_as_it_was(guard, folder):
    song = read(samples.song(folder / 'voice.wav', 2, rate=96000, channels=1), samples.picture(folder / 'red.png'))
    made = maker.make(song.order(Look('1:1')), guard, FOLDER)
    _, audio, _ = probe(made.path)
    assert (audio['sample_rate'], audio['channels']) == ('48000', 2)
    assert loudness(made.path)[10] == pytest.approx(loudness(song.path)[10], rel=0.05)


def test_surround_becomes_stereo(guard, folder):
    song = read(samples.song(folder / 'film.flac', 1, channels=6), samples.picture(folder / 'red.png'))
    assert probe(maker.make(song.order(Look('1:1')), guard, FOLDER).path)[1]['channels'] == 2


def test_the_sound_is_encoded_once_straight_from_the_song(guard, folder, monkeypatch):
    runs = []
    real = encode.run
    monkeypatch.setattr(maker.encode, 'run', lambda args, **more: (runs.append(args), real(args, **more))[1])
    song = read(samples.song(folder / 'song.mp3', 1), samples.picture(folder / 'red.png'))
    maker.make(song.order(Look('1:1')), guard, FOLDER)
    (args,) = runs
    assert args.count('-c:a') == 1 and os.path.abspath(song.path) in args


# ----- the pictures -----

def test_each_picture_gets_its_share(guard, folder):
    names = ['red', 'lime', 'blue']
    song = read(samples.song(folder / 'song.wav', 3.2), *(samples.picture(folder / f'{name}.png', name) for name in names))
    seen = colours(maker.make(song.order(Look('1:1')), guard, FOLDER).path)
    assert len(seen) == 96 and seen == ['red'] * 32 + ['lime'] * 32 + ['blue'] * 32


def test_what_the_page_shows_is_what_is_seen_in_the_video(guard, folder):
    """The number of the picture under the player's time, and the picture itself, for each way to fill the shape."""
    painted = samples.painting(folder / 'painting.png', 1, (900, 600))
    song = read(samples.song(folder / 'song.wav', 2), painted, samples.picture(folder / 'lime.jpg', 'lime', (300, 500)))
    for fit in logic.FITS:
        look = Look('4:5', fit, '#2f4858')
        path = maker.make(song.order(look), guard, FOLDER).path
        for seconds in (0.0, 0.95, 1.05, 1.9):
            data = raw(path, '-vf', f'select=eq(n\\,{round(seconds * 30)}),scale=108:135:in_color_matrix=bt709', '-frames:v', '1',
                       '-pix_fmt', 'rgb24', '-f', 'rawvideo')
            shown = pictures.compose(pictures.load(song.used[song.picture_at(seconds)]), look)
            shown = QImage(shown.scaled(108, 135, mode=pictures._SMOOTH)).convertToFormat(QImage.Format.Format_RGB888)
            rows = b''.join(bytes(shown.constScanLine(y))[:108 * 3] for y in range(135))
            apart = sum(abs(a - b) for a, b in zip(data, rows)) / len(rows)
            assert len(data) == len(rows) and apart < 3, (fit, seconds, apart)


def test_the_cover_is_used_when_no_picture_was_given(guard, folder):
    for name, more in (('song.mp3', ()), ('song.flac', ()), ('song.m4a', ('-c:a', 'aac'))):
        cover = samples.picture(folder / 'cover.jpg', 'blue')
        song = read(samples.song(folder / name, 1, cover=cover, more=more))
        assert song.cover == Source(song.path, 1) and song.used == [song.cover]
        assert set(colours(maker.make(song.order(Look('1:1')), guard, FOLDER).path)) == {'blue'}


def test_a_cover_of_a_kind_qt_cannot_read_is_drawn_by_ffmpeg(folder, monkeypatch):
    song = read(samples.song(folder / 'song.mp3', 1, cover=samples.picture(folder / 'cover.png', 'lime')))
    real = pictures.cover_bytes
    monkeypatch.setattr(pictures, 'cover_bytes', lambda found, as_png=False, cancel=None: real(found, as_png=True) if as_png else b'odd')
    assert pictures.load(song.cover).pixelColor(9, 9).getRgb()[:3] == pytest.approx((0, 255, 0), abs=3)


def test_a_song_without_a_picture_makes_nothing(guard, folder):
    song = read(samples.song(folder / 'song.wav', 1))
    with pytest.raises(MultitoolError, match='no picture'):
        maker.make(song.order(Look()), guard, FOLDER)
    assert not (guard.root / FOLDER).exists()


def turned_jpeg(path, orientation: int):
    """A picture whose left half is red and right half blue, with the camera's note on how to turn it."""
    image = QImage(400, 200, QImage.Format.Format_RGB32)
    image.fill(QColor('red'))
    for y in range(200):
        for x in range(200, 400):
            image.setPixel(x, y, 0xff0000ff)
    image.save(str(path), 'JPG', 95)
    note = b'Exif\0\0MM\0*\0\0\0\x08' + struct.pack('>HHHIHHI', 1, 0x0112, 3, 1, orientation, 0, 0)
    data = path.read_bytes()
    path.write_bytes(data[:2] + b'\xff\xe1' + struct.pack('>H', len(note) + 2) + note + data[2:])
    return path


def test_the_turn_a_camera_noted_is_respected(folder):
    image = pictures.load(Source(turned_jpeg(folder / 'phone.jpg', 6)))
    assert (image.width(), image.height()) == (200, 400)
    assert image.pixelColor(100, 50).red() > 200 and image.pixelColor(100, 350).blue() > 200


@pytest.mark.parametrize('kind', ('heic', 'avif'))
def test_phone_photos_upright_and_in_the_usual_colours(guard, folder, kind):
    from PIL import Image, ImageCms
    import pillow_heif
    pillow_heif.register_heif_opener()
    photo = Image.new('RGB', (600, 300), COLOUR_LEFT := (255, 0, 0))
    photo.paste((0, 0, 255), (300, 0, 600, 300))
    exif = Image.Exif()
    exif[274] = 6                                           # a phone held upright: to be turned a quarter to the right
    photo.save(folder / f'IMG_1.{kind}', format={'heic': 'HEIF', 'avif': 'AVIF'}[kind], quality=95, exif=exif.tobytes(),
               icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes())
    image = pictures.load(Source(folder / f'IMG_1.{kind}'))
    assert (image.width(), image.height()) == (300, 600)
    top, bottom = image.pixelColor(150, 50), image.pixelColor(150, 550)
    assert math.dist((top.red(), top.green(), top.blue()), COLOUR_LEFT) < 20 and bottom.blue() > 235 > 20 > bottom.red()
    song = read(samples.song(folder / 'song.wav', 1), folder / f'IMG_1.{kind}')
    assert set(colours(maker.make(song.order(Look('1:1', 'fill')), guard, FOLDER).path)) <= {'red', 'blue'}


def test_a_very_large_or_broken_phone_photo(folder):
    from PIL import Image
    Image.new('RGB', (4000, 3000), 'lime').save(folder / 'large.avif', quality=30, speed=10)
    image = pictures.load(Source(folder / 'large.avif'))
    assert (image.width(), image.height()) == (2560, 1920)
    (folder / 'half.avif').write_bytes((folder / 'large.avif').read_bytes()[:300])
    with pytest.raises(MultitoolError, match='half.avif'):
        pictures.load(Source(folder / 'half.avif'))


@pytest.mark.parametrize('kind', ('mp3', 'ogg', 'm4a', 'flac'))
def test_title_artist_and_album_come_along_and_nothing_else(guard, folder, kind):
    said = {'title': 'La canción = 1', 'artist': 'Made Up', 'album': 'First; second', 'comment': 'Not for the video', 'date': '1999'}
    more = [part for key, value in said.items() for part in ('-metadata', f'{key}={value}')]
    song = read(samples.song(folder / f'song.{kind}', 1.2, more=more), samples.picture(folder / 'red.png'))
    tags = {key.lower(): value for key, value in media.read(maker.make(song.order(Look()), guard, FOLDER).path).tags.items()}
    assert {key: tags.get(key) for key in said} == {**said, 'comment': None, 'date': None}


def test_webp_and_see_through_pictures(folder):
    logo = QImage(100, 100, QImage.Format.Format_ARGB32)
    logo.fill(QColor(0, 0, 0, 0))
    logo.setPixelColor(50, 50, QColor('red'))
    for name in ('logo.webp', 'logo.png'):
        assert logo.save(str(folder / name), quality=100)
        frame = pictures.compose(pictures.load(Source(folder / name)), Look('1:1', 'plain', '#00ff00'))
        assert frame.pixelColor(20, 20).getRgb()[:3] == (0, 255, 0) and frame.pixelColor(545, 545).red() > 150


def test_colours_of_a_modern_phone_become_the_usual_ones(folder):
    image = QImage(50, 50, QImage.Format.Format_RGB32)
    image.fill(QColor(200, 100, 50))
    image.setColorSpace(QColorSpace(QColorSpace.NamedColorSpace.DisplayP3))
    image.save(str(folder / 'p3.png'))
    found = pictures.load(Source(folder / 'p3.png')).pixelColor(20, 20)
    assert found.red() > 210 and found.blue() < 40


@pytest.mark.parametrize('size', [(1, 1), (3000, 2), (2, 3000), (5000, 4000)])
def test_odd_sizes(folder, size):
    image = QImage(*size, QImage.Format.Format_RGB32)
    image.fill(QColor('red'))
    image.save(str(folder / 'odd.png'))
    for fit in logic.FITS:
        frame = pictures.compose(pictures.load(Source(folder / 'odd.png')), Look('9:16', fit))
        assert (frame.width(), frame.height()) == (1080, 1920)


# ----- the part and the fades -----

def steps(path, seconds=6):
    """Louder every second: 0.1, 0.2 ... Which second is this?"""
    ffmpeg('-f', 'lavfi', '-i', f'aevalsrc=0.1*(1+floor(t))*sin(2*PI*440*t):s=44100:d={seconds}', path)
    return path


@pytest.mark.parametrize('name', ['steps.wav', 'steps.mp3', 'steps.ogg'])
def test_the_part_is_exact(guard, folder, name):
    song = read(steps(folder / name), samples.picture(folder / 'red.png'), start=2.0, end=4.5)
    made = maker.make(song.order(Look('1:1')), guard, FOLDER)
    video, audio, _ = probe(made.path)
    assert float(audio['duration']) == pytest.approx(2.5, abs=0.03) and int(video['nb_read_frames']) == 75
    heard = loudness(made.path)
    assert heard[3:9] == pytest.approx([0.3] * 6, abs=0.03) and heard[12:18] == pytest.approx([0.4] * 6, abs=0.03)
    assert heard[21:24] == pytest.approx([0.5] * 3, abs=0.03)


def test_the_fades(guard, folder):
    song = read(samples.song(folder / 'song.wav', 6), samples.picture(folder / 'red.png'), start=1.0, end=5.0, fade_in=1, fade_out=2)
    heard = loudness(maker.make(song.order(Look('1:1')), guard, FOLDER).path)
    full = max(heard)
    assert heard[0] < 0.2 * full and heard[4] == pytest.approx(full / 2, rel=0.2)
    assert heard[15] == pytest.approx(full, rel=0.05) and heard[30] == pytest.approx(full / 2, rel=0.2) and heard[-1] < 0.12 * full
    for number, found in enumerate(heard[:39]):         # what is heard on the page is what is saved
        assert found / full == pytest.approx(song.loudness_at(1 + (number + 0.5) / 10), abs=0.1)


# ----- nothing gets lost -----

def test_nothing_is_overwritten_and_the_sources_stay_as_they_are(guard, folder):
    song = read(samples.song(folder / 'song.mp3', 1), samples.picture(folder / 'red.png'))
    before = snapshot(folder)
    first = maker.make(song.order(Look('1:1')), guard, FOLDER)
    kept = first.path.read_bytes()
    second = maker.make(song.order(Look('1:1')), guard, FOLDER)
    assert second.path.name == 'song 1x1 (1).mp4' and first.path.read_bytes() == kept and snapshot(folder) == before


def test_a_very_long_name(guard, folder):
    song = read(samples.song(folder / f'{"Sunday session " * 8}.wav', 1), samples.picture(folder / 'red.png'))
    made = maker.make(song.order(Look('1:1')), guard, FOLDER)
    assert made.path.is_file() and made.path.name.startswith('Sunday session') and made.path.suffix == '.mp4'


def test_stopping_leaves_nothing(guard, folder):
    song = read(samples.song(folder / 'song.wav', 60), samples.picture(folder / 'red.png'))
    token = CancelToken()

    def progress(percent, _left):
        if percent > 10:
            token.cancel()
    with pytest.raises(Cancelled):
        maker.make(song.order(Look()), guard, FOLDER, progress=progress, cancel=token)
    assert list((guard.root / FOLDER).iterdir()) == []


def test_a_song_that_was_changed_meanwhile(guard, folder):
    song = read(samples.song(folder / 'song.wav', 1), samples.picture(folder / 'red.png'))
    samples.song(folder / 'song.wav', 2)
    with pytest.raises(MultitoolError, match='changed after it was added'):
        maker.make(song.order(Look()), guard, FOLDER)


class Job:
    """Stands in for core.jobs' job."""

    def __init__(self):
        self.token, self.said, self.log = CancelToken(), [], lambda line: None

    def report(self, progress=None, message=None):
        if message:
            self.said.append(message)


def test_several_songs_and_one_that_fails(guard, folder):
    red = samples.picture(folder / 'red.png')
    good = [read(samples.song(folder / f'{name}.wav', 1), red) for name in ('one', 'two', 'three')]
    good[1].path.unlink()
    job, ended, lines = Job(), {}, []
    tell = SimpleNamespace(began=lambda key: None, moved=lambda key, percent, line: lines.append(line),
                           ended=lambda key, outcome: ended.update({key: outcome}))
    maker.make_all(job, {number: song.order(Look('1:1')) for number, song in enumerate(good)}, guard, FOLDER, tell)
    assert [isinstance(ended[number], encode.Made) for number in range(3)] == [True, False, True]
    assert isinstance(ended[1], MultitoolError) and str(ended[1]) != texts.SONG_CHANGED and job.said == ['2 made, 1 failed. The list says why.']
    assert sorted(path.name for path in (guard.root / FOLDER).glob('*.mp4')) == ['one 1x1.mp4', 'three 1x1.mp4']
    assert lines[0].startswith('Making video 1 of 3.')


# ----- files that cannot be used -----

def test_what_is_no_song_is_said_plainly(folder):
    (folder / 'text.mp3').write_bytes(b'just words ' * 100)
    (folder / 'empty.mp3').write_bytes(b'')
    make_clip(folder / 'silent.mp4', sound=False)
    make_clip(folder / 'film.mp4')
    for name, said in (('text.mp3', texts.NOT_A_SONG), ('film.mp4', texts.IS_VIDEO), ('silent.mp4', texts.IS_VIDEO)):
        with pytest.raises(MultitoolError) as problem:
            sound.read_song(folder / name)
        assert str(problem.value) == said
    with pytest.raises(MultitoolError, match='empty'):
        sound.read_song(folder / 'empty.mp3')


def test_an_audiobook_with_chapter_pictures_is_sound(guard, folder):
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=2', '-f', 'lavfi', '-i', 'color=c=blue:s=64x64:r=1:d=2', '-map', 0, '-map', 1,
           '-c:v', 'libx264', folder / 'book.mka')
    assert media.read(folder / 'book.mka').video is not None
    song = read(folder / 'book.mka', samples.picture(folder / 'red.png'))
    assert song.clip.video is None and set(colours(maker.make(song.order(Look('1:1')), guard, FOLDER).path)) == {'red'}


def test_a_song_that_ends_too_early_is_usable_and_says_so(guard, folder):
    whole = samples.song(folder / 'song.wav', 6).read_bytes()
    (folder / 'cut.wav').write_bytes(whole[:len(whole) // 2])
    flac = samples.song(folder / 'song.flac', 6).read_bytes()
    (folder / 'cut.flac').write_bytes(flac[:len(flac) // 2])
    song = read(folder / 'cut.flac', samples.picture(folder / 'red.png'))
    assert song.notes == (texts.ENDS_EARLY,) and 1 < song.seconds < 5
    made = maker.make(song.order(Look('1:1')), guard, FOLDER)
    assert media.read(made.path).seconds == pytest.approx(song.seconds, abs=0.06)
    assert read(folder / 'cut.wav').seconds == pytest.approx(3, abs=0.05)


def test_broken_pictures_are_said_plainly(folder):
    whole = samples.painting(folder / 'whole.png', 2, (600, 600)).read_bytes()
    (folder / 'cut.png').write_bytes(whole[:len(whole) // 2])
    ffmpeg('-i', folder / 'whole.png', folder / 'whole.jpg')
    jpeg = (folder / 'whole.jpg').read_bytes()
    (folder / 'cut.jpg').write_bytes(jpeg[:len(jpeg) // 2])
    (folder / 'words.webp').write_bytes(b'just words')
    for name in ('cut.png', 'cut.jpg', 'words.webp'):
        with pytest.raises(MultitoolError) as problem:
            pictures.load(Source(folder / name))
        assert str(problem.value) == texts.PICTURE_BROKEN.format(name=name)
    assert not pictures.load(Source(folder / 'whole.jpg')).isNull()
