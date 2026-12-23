"""The header of a track in an MKV may hold words: subtitle programs keep names and folders there, and ffmpeg copies it as it is."""
import pytest

from core import media
from tools.private_info import logic, texts
from tools.private_info.inside import headers
from tools.private_info.inside.notes import Notes
from tools.private_info.tests.samples import PERSON
from tools.private_info.tests.test_inside import FOLDER, clean_copy_of, guard, plain, told  # noqa: F401 (guard is a fixture)

STYLES = """[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, Alignment, Encoding
Style: Default,Arial,20,&H00FFFFFF,2,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:01.00,Default,,0,0,0,,Hello
"""
PLAIN_INFO = '[Script Info]\nScriptType: v4.00+\nPlayResX: 640\nPlayResY: 360\nWrapStyle: 0\n'


def with_track(folder, name, words, kind, *options):
    from conftest import ffmpeg
    (folder / f'words.{kind}').write_text(words, 'utf-8')
    video = plain(folder, f'video{name[name.index("."):]}')
    ffmpeg('-i', video, '-i', folder / f'words.{kind}', '-map', 0, '-map', 1, '-c', 'copy', '-map_metadata', -1, '-fflags', '+bitexact',
           *options, folder / name)
    return folder / name


def test_what_a_subtitle_program_keeps_for_itself(tmp_path, guard):  # noqa: F811
    words = (PLAIN_INFO + f'; made by {PERSON}\nOriginal Script: {PERSON}\nTitle: A day out\n\n[Aegisub Project Garbage]\n'
             f'Video File: {FOLDER}\nScroll Position: 4\n\n' + STYLES)
    path = with_track(tmp_path, 'words.mkv', words, 'ass')
    report, said = told(path)
    assert f'path: {FOLDER}' in said and f'name: {PERSON}' in said and 'text: A day out' in said and not report.partial, said
    made = clean_copy_of(guard, path)
    assert b'A day out' not in made.read_bytes() and b'Aegisub' not in made.read_bytes()
    from core import proc
    shown = proc.run([proc.exe('ffmpeg'), '-v', 'error', '-i', str(made), '-map', '0:s', '-f', 'ass', '-']).stdout
    assert 'PlayResX: 640' in shown and 'Style: Default,Arial,20' in shown and 'Hello' in shown
    assert media.probe(made)['streams'][-1]['codec_name'] == 'ass'


@pytest.mark.parametrize('title', ['Default', 'Hello', 'Arial'])
def test_words_that_the_subtitles_have_too(tmp_path, guard, title):  # noqa: F811
    words = PLAIN_INFO + f'Title: {title}\nOriginal Script: {title}\n\n[Aegisub Project Garbage]\nVideo File: {FOLDER}\n\n' + STYLES
    path = with_track(tmp_path, 'words.mkv', words, 'ass')
    assert {('text', title), ('name', title), ('path', FOLDER)} <= {(one.kind, one.says) for one in told(path)[0].findings}
    clean_copy_of(guard, path)


@pytest.mark.parametrize('name, codec', [('film.mkv', 'srt'), ('film.mp4', 'mov_text'), ('film.mov', 'mov_text')])
def test_a_film_whose_title_is_said_in_its_subtitles(tmp_path, guard, name, codec):  # noqa: F811
    said = f'1\n00:00:00,000 --> 00:00:00,500\nThis is {PERSON}\n\n2\n00:00:00,500 --> 00:00:00,900\n{PERSON}, {PERSON}!\n'
    path = with_track(tmp_path, name, said, 'srt', '-c:s', codec, '-metadata', f'title={PERSON}')
    made = logic.save(guard, path)
    assert made.read_bytes().count(PERSON.encode()) == 3 and not logic.read(made).findings


def test_one_more_than_the_subtitles_say_is_too_many(tmp_path):
    from tools.private_info.findings import Finding
    (tmp_path / 'x').write_bytes(b'..Ana Maria..Ana Maria..')
    name = [Finding('name', 'n', 'Ana Maria')]
    assert logic.left_in(tmp_path / 'x', name, b'Ana Maria') == ['n'] and not logic.left_in(tmp_path / 'x', name, b'Ana Maria, Ana Maria')


def test_a_film_called_video(tmp_path, guard):  # noqa: F811
    path = plain(tmp_path, 'film.mp4', '-metadata', 'title=Video')
    assert not logic.read(logic.save(guard, path)).findings


def test_ordinary_ass_subtitles_tell_nothing(tmp_path, guard):  # noqa: F811
    path = with_track(tmp_path, 'words.mkv', PLAIN_INFO + '\n' + STYLES, 'ass')
    report, said = told(path)
    assert not report.findings and not report.partial, said


def test_the_sum_over_the_tracks_is_right_after_blanking(tmp_path, guard):  # noqa: F811
    import zlib
    path = with_track(tmp_path, 'words.mkv', PLAIN_INFO + f'Title: {PERSON}\n\n' + STYLES, 'ass')
    data = logic.save(guard, path).read_bytes()
    at = data.index(b'\x16\x54\xae\x6b', data.index(b'\x15\x49\xa9\x66', data.index(b'\x15\x49\xa9\x66') + 4)) + 4       # not the list of places
    width = 9 - data[at].bit_length()
    size = int.from_bytes(data[at:at + width], 'big') & (1 << 7 * width) - 1
    tracks = data[at + width:at + width + size]
    assert tracks[:2] == b'\xbf\x84' and int.from_bytes(tracks[2:6], 'little') == zlib.crc32(tracks[6:])


def test_vorbis_sound_from_elsewhere(tmp_path, guard):  # noqa: F811
    from conftest import ffmpeg
    ffmpeg('-f', 'lavfi', '-i', 'sine=d=1', '-c:a', 'libvorbis', tmp_path / 'song.mkv')
    data = (tmp_path / 'song.mkv').read_bytes()
    at = data.index(b'encoder=Lavc')
    word = f'artist={PERSON}'.encode()
    size = int.from_bytes(data[at - 4:at], 'little')
    assert size <= len(word)
    word = word[:size]                                                  # the same length, so that nothing else moves
    path = tmp_path / 'other.mkv'
    path.write_bytes(data[:at] + word + data[at + size:])
    report, said = told(path)
    assert f'name: {word[7:].decode()}' in said, said
    made = logic.save(guard, path)
    assert word[7:] not in made.read_bytes() and not logic.read(made).findings
    assert media.stream_hashes(made) == media.stream_hashes(path)


@pytest.mark.parametrize('codec, raw, found', [
    ('S_TEXT/WEBVTT', f'WEBVTT - {PERSON}\n\nNOTE by {PERSON}\n\nSTYLE\n::cue {{ color: red }}\n', {('text', PERSON), ('text', f'by {PERSON}')}),
    ('S_TEXT/WEBVTT', 'WEBVTT\n\nSTYLE\n::cue { color: red }\n', set()),
    ('S_VOBSUB', f'# VobSub index file, v7\n# made by {PERSON}\nsize: 720x576\npalette: 000000, 828282\n',
     {('text', 'VobSub index file, v7'), ('text', f'made by {PERSON}')}),
    ('S_TEXT/ASS', '[Script Info]\r\n; Script generated by FFmpeg/Lavc62\r\nScriptType: v4.00+\r\n\r\n[V4+ Styles]\r\nStyle: D,Arial\r\n', set()),
    ('S_TEXT/ASS', f'[Script Info]\r\nLast Style Storage: {PERSON}\r\n', {('text', PERSON)})])
def test_what_each_kind_of_header_tells(codec, raw, found):
    findings: list = []
    notes = Notes(findings)
    spans = headers.private(codec, raw.encode(), notes)
    assert {(one.kind, one.says) for one in findings} == found and notes.full
    left = bytearray(raw.encode())
    for start, end in spans:
        left[start:end] = b' ' * (end - start)
    again: list = []
    assert PERSON.encode() not in left and headers.private(codec, bytes(left), Notes(again)) == [] and not again


def test_words_in_a_header_nobody_knows_are_not_called_nothing():
    notes = Notes([])
    headers.private('S_TEXT/SOMETHING', b'made by somebody', notes)
    assert not notes.full


@pytest.mark.parametrize('name, options', [
    ('edit.mov', ('-c:v', 'dnxhd', '-profile:v', 'dnxhr_lb', '-pix_fmt', 'yuv422p', '-s', '320x180', '-c:a', 'pcm_s16le')),
    ('film.mp4', ('-c:a', 'truehd', '-strict', '-2'))])
def test_less_usual_formats_can_be_cleaned(tmp_path, guard, name, options):  # noqa: F811
    path = plain(tmp_path, name, *options)
    report, said = told(path)
    assert not report.findings and not report.partial, said
    from conftest import ffmpeg
    ffmpeg('-i', path, '-map', 0, '-c', 'copy', '-strict', -2, '-metadata', f'title={PERSON}', tmp_path / f'named-{name}')
    clean_copy_of(guard, tmp_path / f'named-{name}')


@pytest.mark.parametrize('codec', ['adpcm_ms', 'adpcm_ima_wav'])
def test_old_sound_in_a_mov_is_known(tmp_path, codec):
    """ffmpeg itself cannot copy it, so there is no clean copy."""
    report, said = told(plain(tmp_path, 'old.mov', '-c:a', codec))
    assert not report.findings and not report.partial, said


def test_a_tag_with_a_technical_name_and_other_words():
    from tools.private_info import tags
    findings: list = []
    for key, value in (('language', 'eng'), ('language', 'es-MX'), ('DURATION', '00:00:01.000'), ('BPS-eng', '1234'), ('_STATISTICS_TAGS', 'BPS')):
        tags.tag(findings, key, value)
    assert not findings
    for key in ('language', 'duration', 'bps', 'filename'):
        tags.tag(findings, key, f'by {PERSON}')
    assert len(findings) == 4
