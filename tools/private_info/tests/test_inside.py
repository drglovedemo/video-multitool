"""What ffprobe does not report: each made-up file hides details where only the file's own structure shows them."""
import struct
import time

import pytest

from tools.private_info import logic, texts
from tools.private_info.tests import samples

SERIAL = 'SN-ZZ-4815162342'
FOLDER = r'D:\Videos of Persona Inventada\trip.mp4'
XMP_ID = bytes.fromhex('BE7ACFCB97A942E89C71999491E3AFAC')
XMP = ('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:Description exif:GPSLatitude="12,20.7336N" xmpDM:filePath="' + FOLDER +
       '"><dc:creator><rdf:Seq><rdf:li>' + samples.PERSON + '</rdf:li></rdf:Seq></dc:creator></rdf:Description>'
       '</x:xmpmeta>').encode()
HIDDEN = (SERIAL, samples.PERSON, '12,20.7336N', 'trip.mp4')


@pytest.fixture
def guard(ctx, tmp_path):
    return ctx.guard(tmp_path / 'Output')


def plain(folder, name, *options):
    """A short file that tells nothing."""
    from conftest import ffmpeg
    path = folder / name
    sound = ('-f', 'lavfi', '-i', 'sine=duration=1')
    picture = ('-f', 'lavfi', '-i', 'testsrc2=size=160x90:rate=10:duration=1')
    options = {'.3gp': ('-c:v', 'mpeg4', '-c:a', 'aac'), '.mpg': ('-r', '25')}.get(path.suffix, ()) + options
    source = sound if path.suffix in ('.mp3', '.m4a', '.wav', '.flac', '.aiff', '.aac', '.ogg', '.opus', '.wma') \
        else (*picture, *sound, '-pix_fmt', 'yuv420p', '-shortest')
    ffmpeg(*source, '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:v', '+bitexact', '-flags:a', '+bitexact',
           *options, path)
    return path


def box(kind: bytes, content: bytes) -> bytes:
    return struct.pack('>I', len(content) + 8) + kind + content


def top_level(data: bytes) -> dict:
    found, place = {}, 0
    while place + 8 <= len(data):
        size, kind = struct.unpack('>I4s', data[place:place + 8])
        if size == 1:
            size = struct.unpack('>Q', data[place + 8:place + 16])[0]
        found[kind] = (place, size or len(data) - place)
        place += size or len(data)
    return found


def into_moov(path, child: bytes):
    """ffmpeg writes ``moov`` last, so it can grow without moving the picture and sound."""
    data = path.read_bytes()
    at, size = top_level(data)[b'moov']
    assert at + size == len(data)
    path.write_bytes(data[:at] + struct.pack('>I', size + len(child)) + data[at + 4:] + child)


def told(path):
    report = logic.read(path)
    return report, ' | '.join(f'{one.kind}: {one.says}' for one in report.findings)


def clean_copy_of(guard, path):
    made = logic.save(guard, path)
    data = made.read_bytes()
    for word in HIDDEN:
        assert word.encode() not in data and word.encode('utf-16-le') not in data, word
    assert not logic.read(made).findings
    return made


@pytest.mark.parametrize('name', ['a.mp4', 'a.mov', 'a.mkv', 'a.webm', 'a.avi', 'a.m4a', 'a.mp3', 'a.wav', 'a.flac',
                                  'a.aiff', 'a.aac', 'a.ogg', 'a.opus', 'a.3gp', 'a.m4v'])
def test_an_ordinary_file_with_nothing_in_it_is_read_whole(tmp_path, name):
    report, said = told(plain(tmp_path, name))
    assert not report.findings and not report.partial, said


@pytest.mark.parametrize('name', ['trip.mp4', 'trip.mov', 'trip.mkv', 'trip.m4a', 'trip.mp3'])
def test_what_an_ordinary_program_writes_is_all_known(tmp_path, guard, name):
    path = samples.film(tmp_path, name)
    report, said = told(path)
    assert texts.UNREAD.split('(')[0] not in said, said
    assert not logic.read(logic.save(guard, path)).findings


@pytest.mark.parametrize('name', ['a.ts', 'a.mpg', 'a.flv', 'a.wmv', 'a.wma'])
def test_a_kind_that_cannot_be_looked_at_fully_says_so(tmp_path, name):
    assert logic.read(plain(tmp_path, name)).partial


def test_xmp_in_a_box_of_its_own_at_the_top(tmp_path, guard):
    path = plain(tmp_path, 'edited.mp4')
    path.write_bytes(path.read_bytes() + box(b'uuid', XMP_ID + XMP))
    report, said = told(path)
    assert {'place', 'name', 'path', 'other'} <= {one.kind for one in report.findings}, said
    assert FOLDER in said and samples.PERSON in said
    clean_copy_of(guard, path)


def test_xmp_under_the_movie_s_user_data(tmp_path, guard):
    path = plain(tmp_path, 'edited.mov')
    into_moov(path, box(b'udta', box(b'XMP_', XMP)))
    report, said = told(path)
    assert {'place', 'name', 'path'} <= {one.kind for one in report.findings}, said
    clean_copy_of(guard, path)


def test_a_camera_s_own_box(tmp_path, guard):
    path = plain(tmp_path, 'camera.mp4')
    into_moov(path, box(b'udta', box(b'CAMx', b'\x01\x02' + SERIAL.encode() + b'\0')))
    report, said = told(path)
    assert [one.says for one in report.findings] == [texts.UNREAD.format(where='moov/udta/CAMx')], said
    clean_copy_of(guard, path)


@pytest.mark.parametrize('extra, where', [
    (box(b'abcd', SERIAL.encode()), 'abcd'),
    (box(b'free', b'old ' + SERIAL.encode()), 'free'),
    (b'\x00\x00', None),                                                    # zeros at the end are nothing
    (SERIAL.encode()[:6], 'end of the file')])
def test_what_is_left_over_in_an_mp4(tmp_path, extra, where):
    path = plain(tmp_path, 'left.mp4')
    path.write_bytes(path.read_bytes() + extra)
    report, said = told(path)
    assert [one.says for one in report.findings] == ([texts.UNREAD.format(where=where)] if where else []), said


def element(number: int, content: bytes) -> bytes:
    """A Matroska element with its size in eight bytes."""
    return number.to_bytes((number.bit_length() + 7) // 8, 'big') + (0x01 << 56 | len(content)).to_bytes(8, 'big') + content


def into_segment(path, child: bytes):
    data = path.read_bytes()
    at = data.index(b'\x18\x53\x80\x67') + 4
    width = 1 + next(i for i in range(8) if data[at] & 0x80 >> i)
    size = int.from_bytes(data[at:at + width], 'big') & (1 << 7 * width) - 1
    assert at + width + size == len(data)
    grown = (1 << 7 * width | size + len(child)).to_bytes(width, 'big')
    path.write_bytes(data[:at] + grown + data[at + width:] + child)


@pytest.mark.parametrize('name', ['unknown.mkv', 'unknown.webm'])
def test_an_element_matroska_does_not_have(tmp_path, guard, name):
    path = plain(tmp_path, name)
    into_segment(path, element(0x1ABCDEF0, SERIAL.encode()))
    report, said = told(path)
    assert [one.says for one in report.findings] == [texts.UNREAD.format(where='Segment/0x1ABCDEF0')], said
    clean_copy_of(guard, path)


def into_riff(path, *chunks):
    data = path.read_bytes()
    extra = b''.join(kind + struct.pack('<I', len(body)) + body + b'\0' * (len(body) & 1) for kind, body in chunks)
    assert struct.unpack('<I', data[4:8])[0] + 8 == len(data)
    path.write_bytes(data[:4] + struct.pack('<I', len(data) - 8 + len(extra)) + data[8:] + extra)


def test_chunks_in_an_avi(tmp_path, guard):
    path = plain(tmp_path, 'cam.avi')
    into_riff(path, (b'JUNK', b'made by ' + samples.PERSON.encode()), (b'IDIT', b'Sat Feb 03 04:05:06 2001\n'),
              (b'abcd', SERIAL.encode()))
    report, said = told(path)
    assert {'date', 'other'} <= {one.kind for one in report.findings} and len(report.findings) == 3, said
    clean_copy_of(guard, path)


def test_chunks_in_a_wav(tmp_path, guard):
    path = plain(tmp_path, 'take.wav')
    bext = (b'Interview'.ljust(256, b'\0') + samples.PERSON.encode().ljust(32, b'\0') + SERIAL.encode().ljust(32, b'\0') +
            b'2001-02-0304:05:06').ljust(602, b'\0')
    into_riff(path, (b'bext', bext), (b'_PMX', XMP))
    report, said = told(path)
    assert {'name', 'serial', 'date', 'path'} <= {one.kind for one in report.findings}, said
    clean_copy_of(guard, path)


def id3(*frames) -> bytes:
    body = b''.join(kind + bytes(len(content) >> shift & 0x7F for shift in (21, 14, 7, 0)) + b'\0\0' + content
                    for kind, content in frames)
    return b'ID3\x04\x00\x00' + bytes(len(body) >> shift & 0x7F for shift in (21, 14, 7, 0)) + body


@pytest.mark.parametrize('name', ['song.mp3', 'song.aac'])
def test_private_frames_in_a_sound_file(tmp_path, guard, name):
    path = plain(tmp_path, name)
    data = path.read_bytes()
    if data[:3] == b'ID3':
        data = data[10 + sum(byte << shift for byte, shift in zip(data[6:10], (21, 14, 7, 0))):]
    path.write_bytes(id3((b'PRIV', b'WM/Owner\0' + SERIAL.encode()),
                         (b'GEOB', b'\0text/plain\0' + samples.PERSON.encode() + b'.txt\0\0x')) + data)
    report, said = told(path)
    assert {'other', 'file'} <= {one.kind for one in report.findings}, said
    clean_copy_of(guard, path)


@pytest.mark.parametrize('frame, words_', [((b'TXXX', b'\x03\0' + samples.PERSON.encode()), samples.PERSON), ((b'TXXX', b'\x03' + samples.PERSON.encode() + b'\0'), samples.PERSON),
                                           ((b'PCNT', b'\0\0\0\x07' + samples.PERSON.encode()), 'PCNT')])
def test_words_in_odd_places_of_an_id3_tag(tmp_path, guard, frame, words_):
    path = plain(tmp_path, 'a.mp3')
    path.write_bytes(id3((b'PCNT', bytes(4))) + path.read_bytes())
    assert not told(path)[0].findings                   # a counter that never counted
    path.write_bytes(id3(frame) + path.read_bytes())
    assert words_ in told(path)[1]
    clean_copy_of(guard, path)


@pytest.mark.parametrize('kind, content, words_', [
    (b'cue ', (1).to_bytes(4, 'little') + bytes(24) + samples.PERSON.encode(), 'cue'), (b'smpl', bytes(36) + samples.PERSON.encode(), 'smpl'),
    (b'inst', bytes(7) + samples.PERSON.encode(), 'inst'), (b'levl', bytes(32) + b'2019:06:07:13:55:40:967' + bytes(65), '2019')])
def test_words_behind_the_numbers_of_a_wav(tmp_path, guard, kind, content, words_):
    path = plain(tmp_path, 'take.wav')
    numbers = {b'levl': bytes(120)}.get(kind, content[:content.find(samples.PERSON.encode())])
    before = path.read_bytes()
    into_riff(path, (kind, numbers))
    assert not told(path)[0].findings
    path.write_bytes(before)
    into_riff(path, (kind, content))
    assert words_ in told(path)[1]
    clean_copy_of(guard, path)


def test_the_comments_of_a_flac_inside_an_mp4(tmp_path, guard):
    path = plain(tmp_path, 'song.mp4', '-vn', '-c:a', 'flac', '-strict', '-2')
    assert not told(path)[0].findings
    said = f'ARTIST={samples.PERSON}'.encode()
    comments = bytes(4) + (1).to_bytes(4, 'little') + len(said).to_bytes(4, 'little') + said
    new, data, place = b'\x84' + len(comments).to_bytes(3, 'big') + comments, bytearray(path.read_bytes()), 0
    for name in (b'moov', b'trak', b'mdia', b'minf', b'stbl', b'stsd', b'fLaC', b'dfLa'):      # (``moov`` is the last box: nothing moves)
        place = data.index(name, place) - 4
        size = int.from_bytes(data[place:place + 4], 'big')
        data[place:place + 4] = (size + len(new)).to_bytes(4, 'big')
        place += 4
    end = place - 4 + size
    path.write_bytes(bytes(data[:end]) + new + bytes(data[end:]))
    assert samples.PERSON in told(path)[1]
    clean_copy_of(guard, path)


def test_a_block_of_a_program_s_own_in_a_flac(tmp_path, guard):
    path = plain(tmp_path, 'song.flac')
    data = path.read_bytes()
    assert data[:4] == b'fLaC'
    after = 8 + int.from_bytes(data[5:8], 'big')
    mine = b'\x02' + (4 + len(SERIAL)).to_bytes(3, 'big') + b'abcd' + SERIAL.encode()
    head = data[:4] + bytes([data[4] & 0x7F]) + data[5:after]
    path.write_bytes(head + (mine if not data[4] & 0x80 else bytes([mine[0] | 0x80]) + mine[1:]) + data[after:])
    report, said = told(path)
    assert [one.kind for one in report.findings] == ['other'], said
    clean_copy_of(guard, path)


def test_bytes_after_the_last_frame_of_a_flac(tmp_path):
    path = plain(tmp_path, 'tail.flac')
    path.write_bytes(path.read_bytes() + b'made by ' + samples.PERSON.encode())
    report, said = told(path)
    assert [one.says for one in report.findings] == [texts.UNREAD.format(where=texts.END_OF_FILE)], said


def test_a_ts_programme_s_title(tmp_path, guard):
    path = plain(tmp_path, 'show.ts', '-metadata', f'service_name={samples.PERSON}', '-metadata',
                 'service_provider=Imaginary Station')
    report, said = told(path)
    assert samples.PERSON in said and 'Imaginary Station' in said and report.partial
    clean_copy_of(guard, path)


@pytest.mark.parametrize('name, spoil', [
    ('huge.mp4', lambda data: data + struct.pack('>I4sQ', 1, b'abcd', 1 << 62)),
    ('tiny.mp4', lambda data: data + struct.pack('>I4s', 3, b'abcd') + b'x' * 40),
    ('deep.mp4', lambda data: data + box(b'moov', _nested(300))),
    ('huge.mkv', lambda data: data + b'\x1a\xbc\xde\xf0\x01\x7f\xff\xff\xff\xff\xff\xfe' + b'x' * 9),
    ('noise.mkv', lambda data: data + bytes(range(256)) * 40),
    ('huge.wav', lambda data: data + b'abcd\xff\xff\xff\xff'),
    ('huge.mp3', lambda data: data + b'APETAGEX' + struct.pack('<IIII', 2000, 0xFFFFFFF0, 0xFFFFFFF0, 0) + bytes(8)),
    ('noise.mp3', lambda data: data + b'\xff' * 200_000),
    ('cut.mp4', lambda data: data + box(b'uuid', XMP_ID + XMP)[:40])])
def test_nonsense_sizes_neither_hang_nor_crash(tmp_path, name, spoil):
    path = plain(tmp_path, name)
    path.write_bytes(spoil(path.read_bytes()))
    started = time.monotonic()
    report = logic.read(path)
    assert time.monotonic() - started < 20 and report.findings


def _nested(times: int) -> bytes:
    inner = b''
    for _ in range(times):
        inner = box(b'trak', inner)
    return inner
