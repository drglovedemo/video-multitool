"""The proof that saving details changed nothing else (core/proof). It is what lets a new file take the place of somebody's only
copy, so these tests mostly try to fool it: every kind of damage has to be caught by each of its two looks where both can see it."""
import io
import struct

import pytest

from conftest import ffmpeg
from core import media, proof, tags
from core.proof import Unproven, seen
from core.proc import CancelToken
from core.errors import Cancelled
from tests.tag_help import HDR, KINDS, box, boxes, changes_for, ebml, in_moov, picture, rebox, rich

ALL = [*KINDS, 'fast']


@pytest.fixture(scope='module')
def files(tmp_path_factory):
    folder = tmp_path_factory.mktemp('proof')
    return folder, rich(folder)


def look(old: bytes, new: bytes, kind: str, changed) -> str:
    """The first look alone, in memory: '' when it finds nothing, else what it says differs."""
    a, b = io.BytesIO(old), io.BytesIO(new)
    try:
        ranges = proof._LOOKS[kind](a, len(old), b, len(new), frozenset(changed))
        proof._read_both(a, len(old), b, len(new), ranges, None, lambda share: None)
    except Unproven as error:
        return error.what
    except (IndexError, ValueError, StopIteration):
        return 'build'
    return ''


def seen_as(old, new, changed=()) -> str:
    """The second look alone."""
    try:
        seen.same(old, new, frozenset(changed))
    except Unproven as error:
        return error.what
    return ''


# ----- honest changes -----

@pytest.mark.parametrize('kind', ALL)
def test_a_change_of_details_only_is_proven(files, tmp_path, kind):
    folder, made = files
    source, new = made[kind], tmp_path / f'new{made[kind].suffix}'
    changes = changes_for(source, picture(folder, 'other.png', 'blue'))
    tags.write(source, new, changes)
    told = []
    found = proof.prove(source, new, changes, moved=told.append)
    from core.safety import file_sha256
    assert (found.before, found.after, found.changed) == (file_sha256(source), file_sha256(new), set(changes))
    assert told == sorted(told) and told[-1] == 1.0
    gone = tags.write(new, tmp_path / f'gone{source.suffix}', dict.fromkeys(changes))
    assert proof.prove(new, gone, changes)


@pytest.mark.parametrize('kind', ALL)
def test_each_single_edit_is_proven_and_only_under_its_own_name(files, tmp_path, kind):
    folder, made = files
    source = made[kind]
    for name, value in changes_for(source, picture(folder, 'other.png', 'blue')).items():
        new = tags.write(source, tmp_path / f'{name}{source.suffix}', {name: value})
        family = tags.family(source)
        assert look(source.read_bytes(), new.read_bytes(), family, {name}) == ''
        for other in {'title', 'year', 'genre'} - {name, 'genre'}:
            assert look(source.read_bytes(), new.read_bytes(), family, {other}), (name, other)
        assert look(source.read_bytes(), new.read_bytes(), family, ())
        assert seen_as(source, new, {name}) == '' and seen_as(source, new) != ''


# ----- one wrong byte anywhere -----

@pytest.mark.parametrize('kind', ALL)
def test_no_wrong_byte_gets_through(files, tmp_path, kind):
    """Bytes of the new file are changed one by one, all over it. What passes is only the edited detail itself and empty room."""
    source, family = files[1][kind], tags.family(files[1][kind])
    old, mark = source.read_bytes(), 'QXZQXZQXZ'
    new = tags.write(source, tmp_path / 'new', {'title': mark}).read_bytes()
    assert look(old, new, family, {'title'}) == ''
    around = [at for at in range(len(new)) if new.startswith(mark.encode(), at)]
    passed = []
    # near the start, near the end and around the title every few bytes; in between now and then
    step = max(1, len(new) // 700)
    spots = {*range(0, len(new), step), *range(0, 400, 3), *range(max(0, len(new) - 400), len(new), 3),
             *(at + near for at in around for near in range(-40, 40) if 0 <= at + near < len(new))}
    for at in sorted(spots):
        wrong = bytearray(new)
        wrong[at] ^= 0x55
        if not look(old, bytes(wrong), family, {'title'}):
            passed.append(at)
    for at in passed:
        near_title = any(-24 <= at - start < len(mark) + 4 for start in around)
        empty_room = any(not any(new[start:start + 8]) for start in range(at - 7, at + 1))
        assert near_title or empty_room, (at, new[max(0, at - 12):at + 12])
    assert len(passed) < len(spots) / 3
    for wrong in (new[:-1], new[:len(new) // 2], new + b'\0', new + b'more', b'', new[1:]):
        assert look(old, wrong, family, {'title'})


# ----- damage by another program: the second look alone has to see it -----

REMUX = {
    'a sound track is gone': (['-map', '0', '-map', '-0:a:1'], 'tracks'),
    'the subtitles are gone': (['-map', '0', '-map', '-0:s'], 'tracks'),
    'two tracks changed places': (['-map', '0:v', '-map', '0:a:1', '-map', '0:a:0', '-map', '0:s', '-map', '0:t?'], None),
    'another language': (['-map', '0', '-metadata:s:a:0', 'language=deu'], 'about'),
    'another default track': (['-map', '0', '-disposition:a:0', 'default', '-disposition:a:1', '0'], 'about'),
    'forced subtitles': (['-map', '0', '-disposition:s:0', 'forced'], 'about'),
    'no chapters': (['-map', '0', '-map_chapters', '-1'], None),
    'the end is gone': (['-map', '0', '-t', '1.5'], None),
    'a later start': (['-map', '0', '-output_ts_offset', '0.3', '-avoid_negative_ts', 'disabled'], None),
    'the sound a little later': (['-itsoffset', '0.05'], None),
    'another detail': (['-map', '0', '-metadata', 'genre=Horror'], 'details'),
}


@pytest.mark.parametrize('damage', REMUX)
@pytest.mark.parametrize('kind', ['mkv', 'fast'])
def test_what_another_program_changed_is_seen(files, tmp_path, kind, damage):
    options, what = REMUX[damage]
    source = files[1][kind]
    plain, wrong = tmp_path / f'plain{source.suffix}', tmp_path / f'wrong{source.suffix}'
    ffmpeg('-i', source, '-map', '0', '-c', 'copy', plain)              # the same file by the same program, undamaged
    if damage == 'the sound a little later':
        ffmpeg('-i', source, *options, '-i', source, '-map', '0:v', '-map', '1:a', '-map', '0:s', '-map', '0:t?', '-c', 'copy', wrong)
    else:
        ffmpeg('-i', source, *options, '-c', 'copy', wrong)
    assert seen_as(plain, plain) == ''
    found = seen_as(plain, wrong, {'title'})
    assert found and (what is None or found == what), found
    assert look(plain.read_bytes(), wrong.read_bytes(), tags.family(source), {'title'})


def test_the_font_that_is_gone_is_missed(files, tmp_path):
    source, wrong = files[1]['mkv'], tmp_path / 'wrong.mkv'
    ffmpeg('-i', source, '-map', '0', '-map', '-0:t', '-c', 'copy', wrong)
    assert seen_as(source, wrong, {'title'})
    assert look(source.read_bytes(), wrong.read_bytes(), 'mkv', {'title'})
    data = source.read_bytes()
    changed = data.replace(b'not really a font', b'not really a fond', 1)
    new = tmp_path / 'new.mkv'
    new.write_bytes(changed)
    assert seen_as(source, new, {'cover'}) == 'attachments' and look(data, changed, 'mkv', {'cover'})


# ----- damage by hand, in the file's own structure -----

def swap(data: bytes, old: bytes, new: bytes, which=0) -> bytes:
    """The same length, so everything else stays right."""
    assert len(old) == len(new)
    at = -1
    for _ in range(which + 1):
        at = data.index(old, at + 1)
    return data[:at] + new + data[at + len(old):]


def with_screen(data: bytes, screen: bytes) -> bytes:
    """The screen an HDR film was made on, put beside its colours (in an MP4 whose index stands at the end)."""
    at = data.index(b'colr') - 4
    more = bytearray(data[:at] + box(b'mdcv', screen) + data[at:])
    for parent in (b'moov', b'trak', b'mdia', b'minf', b'stbl', b'stsd', b'hvc1'):
        size = data.rindex(parent, 0, at) - 4
        struct.pack_into('>I', more, size, struct.unpack_from('>I', more, size)[0] + 8 + len(screen))
    return bytes(more)


def test_rotation_colour_and_hdr_data_are_compared(files, tmp_path):
    turned, straight = files[1]['fast'].read_bytes(), files[1]['mp4'].read_bytes()
    matrix = struct.pack('>9i', 0, 65536, 0, -65536, 0, 0, 0, 0, 0x40000000)
    found = next((at for at in range(len(turned)) if turned[at:at + 4] == b'tkhd'), 0)
    there = turned[found + 44:found + 80]
    assert there != straight[straight.index(b'tkhd') + 44:straight.index(b'tkhd') + 80] and there != matrix[::-1]
    unturned = turned[:found + 44] + struct.pack('>9i', 65536, 0, 0, 0, 65536, 0, 0, 0, 0x40000000) + turned[found + 80:]
    colours = swap(straight, b'colrnclx\0\x09\0\x10', b'colrnclx\0\x01\0\x01')
    screen = struct.pack('>8H2I', 13250, 34500, 7500, 3000, 34000, 16000, 15635, 16450, 10000000, 50)
    hdr, brighter = (with_screen(straight, screen[:-8] + struct.pack('>II', light, 50)) for light in (10000000, 40000000))
    (tmp_path / 'hdr.mp4').write_bytes(hdr)
    assert 'Mastering display metadata' in str(media.read(tmp_path / 'hdr.mp4').info)
    for number, (old, new) in enumerate(((turned, unturned), (straight, colours), (hdr, brighter), (hdr, straight))):
        a, b = tmp_path / f'a{number}.mp4', tmp_path / f'b{number}.mp4'
        a.write_bytes(old)
        b.write_bytes(new)
        assert look(old, new, 'mp4', {'title'}) == 'about'
        assert seen_as(a, b, {'title'}) == 'about'


def test_the_same_in_an_mkv(files, tmp_path):
    data = files[1]['mkv'].read_bytes()
    transfer = b'\x55\xba\x81\x10'                      # PQ, the light curve of HDR
    changed = swap(data, transfer, b'\x55\xba\x81\x01')
    old, new = files[1]['mkv'], tmp_path / 'new.mkv'
    new.write_bytes(changed)
    assert look(data, changed, 'mkv', {'title'}) and seen_as(old, new, {'title'}) == 'about'


def test_places_that_point_at_the_wrong_picture_are_caught(files, tmp_path):
    """The table of places in a file whose index comes first: moved by one byte too many, or not moved at all."""
    source = files[1]['fast']
    old = source.read_bytes()
    new = tags.write(source, tmp_path / 'new.mp4', {'title': 'A much longer title than before' * 3}).read_bytes()
    assert look(old, new, 'mp4', {'title'}) == '' and new.index(b'mdat') != old.index(b'mdat')
    at = new.index(b'stco') + 12
    for by in (1, -1, old.index(b'mdat') - new.index(b'mdat')):
        first = struct.unpack_from('>I', new, at)[0]
        wrong = new[:at] + struct.pack('>I', first + by) + new[at + 4:]
        assert look(old, wrong, 'mp4', {'title'})
        (tmp_path / 'wrong.mp4').write_bytes(wrong)
        assert seen_as(source, tmp_path / 'wrong.mp4', {'title'})


def test_a_list_of_places_the_app_does_not_know_stops_a_move_but_not_a_save_in_place(files, tmp_path):
    """Dashcams keep GPS data in "free" boxes and a list of their places in the index."""
    data = files[1]['mov'].read_bytes()
    parts = boxes(in_moov(data, lambda parts: [*parts, (b'gps ', struct.pack('>IIII', 0, 1, 4000, 100))]))
    parts.insert(1, (b'free', b'GPS ' * 30))
    at_end = tmp_path / 'dashcam.mov'
    at_end.write_bytes(rebox(parts))
    new = tags.write(at_end, tmp_path / 'new.mov', {'title': 'A long title that was not there before'})
    assert proof.prove(at_end, new, {'title'}) and b'GPS GPS ' in new.read_bytes()
    index = parts.pop()
    in_front = rebox([parts[0], index, *parts[1:]])
    longer = rebox([parts[0], (b'moov', index[1] + box(b'udta')), *parts[1:]])
    assert look(in_front, longer, 'mov', {'title'}) == 'build'


def test_where_ffprobe_keeps_its_things_in_memory_is_no_difference():
    """Windows writes "@ 000001f3a2b4c5d0", a Mac "@ 0x600003b04a80"; everything else in a complaint counts."""
    line = 'Invalid NAL unit size (0x1f > 3449) @ 0x20.'
    for address in ('000001f3a2b4c5d0', '0000020b11e0ff40', '0x600003b04a80', '0x13f704a80'):
        assert seen._complaint(f'[h264 @ {address}] {line}') == f'[h264] {line}'
        assert seen._complaint(f'[mov,mp4 @ {address}] [h264 @ {address}] {line}') == f'[mov,mp4] [h264] {line}'
    assert seen._complaint(line) == line and seen._complaint('[aac] 0x12') == '[aac] 0x12'


@pytest.fixture
def complaining(files, monkeypatch):
    """ffprobe reads both files of a good pair and complains as told: {file name: lines}, with a Mac's changing addresses."""
    source, said, count = files[1]['mkv'], {}, iter(range(0x600003b00000, 0x600003c00000, 64))
    new = tags.write(source, files[0] / f'complained{len(list(files[0].iterdir()))}.mkv', {'title': 'Other'})
    real = seen.proc.stream

    def stream(command, *, on_stderr, **options):
        code = real(command, on_stderr=on_stderr, **options)
        for text in said.get('old' if str(source) in command else 'new', ()):
            on_stderr(f'[h264 @ {next(count):#x}] {text}')
        return code
    monkeypatch.setattr(seen.proc, 'stream', stream)
    return source, new, said


def test_the_same_complaints_on_a_mac_are_the_same(complaining):
    source, new, said = complaining
    said['old'] = said['new'] = ['missing picture', 'Invalid NAL unit size (7 > 5).', 'missing picture']
    seen.same(source, new, frozenset({'title'}))


@pytest.mark.parametrize('after, told', [
    (['a', 'b'], '3 lines before, 2 after; only before: [h264] b; only after: nothing'),            # one less, or one more
    (['a', 'b', 'b', 'c 0x2'], '3 lines before, 4 after; only before: nothing; only after: [h264] c 0x2'),
    (['b', 'a', 'b'], 'the same 3 lines in another order, from line 1: [h264] a | [h264] b'),
    ([], '3 lines before, 0 after; only before: [h264] a | [h264] b | [h264] b; only after: nothing')])
def test_other_complaints_are_refused_and_told(complaining, after, told):
    source, new, said = complaining
    said.update(old=['a', 'b', 'b'], new=after)
    with pytest.raises(Unproven) as refused:
        seen.same(source, new, frozenset({'title'}))
    assert refused.value.what == 'reading' and refused.value.why.endswith(told)
    assert refused.value.__notes__ == [f'Not proven: {refused.value.why}']                          # shown by a failing test


def test_what_is_told_of_complaints_names_no_file(complaining):
    source, new, said = complaining
    said['new'] = [f'{new}: broken', f'cannot follow {new.name}', *'defgh']
    with pytest.raises(Unproven) as refused:
        seen.same(source, new, frozenset({'title'}))
    assert new.name not in refused.value.why and str(new.parent) not in refused.value.why
    assert '<file>: broken' in refused.value.why and 'and 4 more' in refused.value.why


def test_data_hidden_in_empty_room_is_not_lost(files):
    parts = boxes(files[1]['mov'].read_bytes())
    old = rebox([*parts, (b'free', b'secret')])
    assert look(old, rebox(parts), 'mov', {'title'}) and look(old, rebox([*parts, (b'free', b'SECRET')]), 'mov', {'title'})
    assert look(rebox([*parts, (b'free', bytes(9))]), rebox(parts), 'mov', {'title'}) == ''


def test_a_detail_that_is_there_twice_or_was_not_asked_for_is_caught(files, tmp_path):
    source = files[1]['mov']
    old = source.read_bytes()

    def with_words(*words):
        def change(parts):
            return [(kind, body + b''.join(words)) if kind == b'udta' else (kind, body) for kind, body in parts]
        return in_moov(old, change)
    extra = box(b'\xa9nam', struct.pack('>HH', 1, 0x55C4) + b'x')
    assert look(old, with_words(extra), 'mov', {'title'}) == 'details'
    assert look(old, with_words(box(b'\xa9ART', struct.pack('>HH', 1, 0x55C4) + b'x')), 'mov', {'title'}) == 'details'


def test_the_order_of_everything_in_an_mkv_front_is_free_but_nothing_may_be_missing(files, tmp_path):
    from core.tags import matroska as mkv
    source = files[1]['mkv']
    old = source.read_bytes()
    with open(source, 'rb') as file:
        layout = mkv.Layout(file, len(old))
    front, middle = [old[p[1]:p[3]] for p in layout.front], old[layout.first:layout.last]
    kinds, back = [p[0] for p in layout.front], old[layout.last:]

    def whole(parts, back=back, middle=middle):
        head = b''.join(parts)
        room = layout.first - layout.start - len(head)
        return old[:layout.at] + ebml(b'\x18\x53\x80\x67', head + (ebml(b'\xec', bytes(room - 9)) if room else b'') + middle + back)
    without_list = [part for kind, part in zip(kinds, front) if kind not in (mkv.SEEK_HEAD, mkv.VOID)]
    assert look(old, whole(without_list), 'mkv', {'title'}) == 'build'          # the list of contents is wiped
    old = whole(without_list)                                                   # from here on: a file that never had one
    assert look(old, whole(without_list[::-1]), 'mkv', {'title'}) == ''
    for number, kind in enumerate(kind for kind in kinds if kind not in (mkv.SEEK_HEAD, mkv.VOID)):
        less = without_list[:number] + without_list[number + 1:]
        assert look(old, whole(less), 'mkv', set(tags.FIELDS)), hex(kind)       # whatever was edited
    assert look(old, whole(without_list, back=b''), 'mkv', {'title'})           # the index to jump by is gone
    assert look(old, whole(without_list, middle=middle + middle), 'mkv', {'title'})
    wrong_list = ebml(b'\x11\x4d\x9b\x74', ebml(b'\x4d\xbb', ebml(b'\x53\xab', b'\x15\x49\xa9\x66') + ebml(b'\x53\xac', b'\x07')))
    assert look(old, whole([wrong_list, *without_list]), 'mkv', {'title'}) == 'build'


def test_tags_of_single_tracks_are_never_touched(files, tmp_path):
    """TITLE and PART_NUMBER also exist as tags of one track or chapter: those are not the file's own details."""
    from core.tags import matroska as mkv
    source = files[1]['webm']
    old = source.read_bytes()

    def tag(target):
        return ebml(b'\x73\x73', ebml(b'\x63\xc0', target) + ebml(b'\x67\xc8', ebml(b'\x45\xa3', b'TITLE') + ebml(b'\x44\x87', b'Mine')))
    single = tag(ebml(b'\x63\xc5', b'\x01'))
    with open(source, 'rb') as file:
        layout = mkv.Layout(file, len(old))
    parts = {part[0]: old[part[1]:part[3]] for part in layout.front}
    listed = layout.one(mkv.TAGS)
    front = parts[mkv.INFO] + parts[mkv.TRACKS] + ebml(b'\x12\x54\xc3\x67', old[listed[2]:listed[3]] + single)
    data = (old[:layout.at] + ebml(b'\x18\x53\x80\x67', front + ebml(b'\xec', bytes(layout.first - layout.start - len(front) - 9))
                                   + old[layout.first:]))
    moved = tmp_path / 'moved.webm'
    moved.write_bytes(data)
    new = tags.write(moved, tmp_path / 'new.webm', {'title': 'New', 'episode': 3, 'show': 'Other'})
    assert single in new.read_bytes() and proof.prove(moved, new, {'title', 'episode', 'show'})
    assert look(data, new.read_bytes().replace(b'Mine', b'Yours'[:4]), 'webm', {'title', 'episode', 'show'}) == 'details'


def test_an_avi_may_change_only_in_its_empty_room(files, tmp_path):
    source = files[1]['avi']
    old = source.read_bytes()
    new = tags.write(source, tmp_path / 'new.avi', {'title': 'Longer than it was before'}).read_bytes()
    assert look(old, new, 'avi', {'title'}) == '' and look(old, new, 'avi', {'year'}) == 'details'
    index = new.rindex(b'idx1') + 20
    assert look(old, new[:index] + b'\1' + new[index + 1:], 'avi', {'title'}) == 'data'
    camera = swap(old, b'JUNK' + old[old.rindex(b'JUNK') + 4:old.rindex(b'JUNK') + 8] + b'\0\0\0\0',
                  b'JUNK' + old[old.rindex(b'JUNK') + 4:old.rindex(b'JUNK') + 8] + b'GPS!')
    assert look(camera, old, 'avi', {'title'})


# ----- the whole -----

def test_other_kinds_of_files_are_never_proven(files, tmp_path):
    stream = tmp_path / 'a.ts'
    ffmpeg('-i', files[1]['mov'], '-map', '0:v', '-map', '0:a', '-c', 'copy', stream)
    with pytest.raises(Unproven):
        proof.prove(stream, stream, {'title'})
    with pytest.raises(Unproven):
        proof.prove(files[1]['mov'], files[1]['mkv'], {'title'})


@pytest.mark.parametrize('blind', ['first', 'second'])
def test_both_looks_are_needed(files, tmp_path, monkeypatch, blind):
    """If one of them saw nothing at all, the other would still catch a wrong picture."""
    source = files[1]['mkv']
    data = bytearray(source.read_bytes())
    data[data.index(b'\x1f\x43\xb6\x75') + 3000] ^= 1
    wrong = tmp_path / 'wrong.mkv'
    wrong.write_bytes(data)
    if blind == 'first':
        monkeypatch.setitem(proof._LOOKS, 'mkv', lambda *args: [])
    else:
        monkeypatch.setattr(proof.seen, 'same', lambda *args, **options: None)
    with pytest.raises(Unproven):
        proof.prove(source, wrong, {'title'})


def test_a_file_that_ends_early_is_not_proven_even_against_itself(files, tmp_path):
    for kind in set(KINDS) - {'avi'}:           # (an AVI's list may be longer than the file: recordings that were interrupted)
        data = files[1][kind].read_bytes()
        cut = tmp_path / f'cut.{kind}'
        cut.write_bytes(data[:len(data) * 2 // 3])
        with pytest.raises(Unproven):
            proof.prove(cut, cut, {'title'})


def test_it_can_be_cancelled(files):
    token = CancelToken()
    token.cancel()
    with pytest.raises(Cancelled):
        proof.prove(files[1]['mkv'], files[1]['mkv'], {'title'}, cancel=token)


def test_hdr_is_really_in_the_test_files(files):
    assert HDR and media.read(files[1]['mkv']).video.hdr == 'pq' and media.read(files[1]['fast']).video.rotation in (90, 270)


# ----- what a deliberate attack found -----

def test_places_kept_outside_the_index_stop_the_proof_when_the_data_moves(files):
    """Boxes this app does not know may say where something stands in the file (still pictures of an AVIF, a dashcam's list)."""
    from core.tags import mp4
    head, index, *rest = boxes(files[1]['fast'].read_bytes())
    assert (head[0], index[0]) == (b'ftyp', b'moov')
    places = struct.pack('>IIII', 1, 0, 5000, 100) + b'\xff'

    def both(front=(), inside=(), detail=b''):
        found = [*((k, b + detail if k == b'udta' else b) for k, b in boxes(index[1])), *inside]
        before = rebox([*front, (b'moov', rebox(found))])
        return rebox([head]) + rebox([*front, (b'moov', mp4._moved_tables(rebox(found), 0, len(before) - len(index[1]) - 8))]) + rebox(rest)
    for old in (both(front=[(b'meta', places)]), both(front=[(b'uuid', bytes(16) + places)]), both(front=[(b'free', places)]),
                both(inside=[(b'free', places)]), both(detail=box(b'gps ', places))):
        assert moved_by_a_title(old) == 'build'
    for old in (both(), both(front=[(b'free', b'made by a program, version 1')]), both(front=[(b'uuid', bytes(16) + b'<xmp>text</xmp>')]),
                both(inside=[(b'free', b'words')]), both(detail=box(b'name', b'x'))):
        assert moved_by_a_title(old) == ''


def moved_by_a_title(old: bytes) -> str:
    """What the first look says when a long title pushes the stored data on."""
    from core.tags import mp4
    a = io.BytesIO(old)
    pieces = mp4.plan(a, len(old), {'title': 'A title so long that it cannot fit where the old one stood' * 3})
    new = b''.join(piece if isinstance(piece, bytes) else old[piece.start:piece.end] for piece in pieces)
    assert len(new) > len(old)
    return look(old, new, 'mp4', {'title'})


def mkv_with(source, tag_bytes=b'', files_bytes=b''):
    """This MKV with other tags and attached files, and without a list of contents."""
    from core.tags import matroska as mkv
    data = source.read_bytes()
    with open(source, 'rb') as file:
        layout = mkv.Layout(file, len(data))
        body = b''.join(data[p[1]:p[3]] for p in layout.front if p[0] in (mkv.INFO, mkv.TRACKS))
    body += ebml(b'\x12\x54\xc3\x67', tag_bytes) if tag_bytes else b''
    body += ebml(b'\x19\x41\xa4\x69', files_bytes) if files_bytes else b''
    room = layout.first - layout.start - len(body)
    return data[:layout.at] + ebml(b'\x18\x53\x80\x67', body + ebml(b'\xec', bytes(room - 9)) + data[layout.first:layout.last])


def simple(name: str, text: str, more: bytes = b'') -> bytes:
    return ebml(b'\x67\xc8', ebml(b'\x45\xa3', name.encode()) + ebml(b'\x44\x87', text.encode()) + more)


def tag(*inside: bytes, level: int = 50) -> bytes:
    return ebml(b'\x73\x73', ebml(b'\x63\xc0', ebml(b'\x68\xca', bytes([level]))) + b''.join(inside))


def test_what_hides_in_an_edited_mkv_tag_is_not_lost(files, tmp_path):
    base = files[1]['webm']
    hidden_part = ebml(b'\x67\xc8', ebml(b'\x45\xa3', b'PRIVATE') + ebml(b'\x44\x85', b'secret'))
    cases = {'nested': tag(simple('DATE', '2001', hidden_part)), 'binary': tag(simple('DATE', '2001', ebml(b'\x44\x85', b'secret'))),
             'two': tag(simple('DATE', '2001')) + tag(simple('DATE', '2002'))}
    plain = mkv_with(base, tag(simple('ARTIST', 'me')))
    for name, inside in cases.items():
        old = mkv_with(base, inside + tag(simple('ARTIST', 'me')))
        path = tmp_path / f'{name}.webm'
        path.write_bytes(old)
        with pytest.raises(tags.Unusual):
            tags.write(path, tmp_path / 'no.webm', {'year': '2020'})
        assert not (tmp_path / 'no.webm').exists() and look(old, plain, 'webm', {'year'}) == 'details'
        new = tags.write(path, tmp_path / f'{name} title.webm', {'title': 'x'})     # another detail can still be edited
        assert proof.prove(path, new, {'title'})
    fine = tmp_path / 'language.webm'
    fine.write_bytes(mkv_with(base, tag(simple('DATE_RELEASED', '2001', ebml(b'\x44\x7a', b'eng')))))
    assert proof.prove(fine, tags.write(fine, tmp_path / 'fine.webm', {'year': '2020'}), {'year'})


def test_pictures_attached_to_an_mkv_that_are_not_its_cover_stay(files, tmp_path):
    folder, made = files
    red, blue = picture(folder), picture(folder, 'other.png', 'blue')

    def attached(name, cover, number):
        return ebml(b'\x61\xa7', ebml(b'\x46\x6e', name.encode()) + ebml(b'\x46\x60', b'image/jpeg') + ebml(b'\x46\x5c', cover.data)
                    + ebml(b'\x46\xae', bytes([number])))
    photos = attached('holiday.jpg', red, 1) + attached('map.jpg', red, 2)
    old = tmp_path / 'photos.mkv'
    old.write_bytes(mkv_with(made['mkv'], files_bytes=photos))
    assert tags.read(old).cover is None
    new = tags.write(old, tmp_path / 'new.mkv', {'cover': blue})
    assert proof.prove(old, new, {'cover'}) and tags.read(new).cover == blue
    assert b'holiday.jpg' in new.read_bytes() and b'map.jpg' in new.read_bytes()
    back = tags.write(new, tmp_path / 'back.mkv', {'cover': None})
    assert proof.prove(new, back, {'cover'}) and tags.read(back).cover is None and b'holiday.jpg' in back.read_bytes()
    assert look(old.read_bytes(), mkv_with(made['mkv'], files_bytes=attached('map.jpg', red, 2)), 'mkv', {'cover'}) == 'attachments'


def test_a_checksum_over_a_whole_mkv_is_refused(files, tmp_path):
    data = mkv_with(files[1]['webm'])
    at = data.index(b'\x18\x53\x80\x67')
    odd = tmp_path / 'odd.webm'
    odd.write_bytes(data[:at] + ebml(b'\x18\x53\x80\x67', ebml(b'\xbf', b'abcd') + data[at + 12:]))
    with pytest.raises(tags.Unusual):
        tags.write(odd, tmp_path / 'no.webm', {'title': 'x'})
    assert look(odd.read_bytes(), odd.read_bytes(), 'webm', {'title'}) == 'build'


def test_an_avi_is_asked_only_for_what_it_can_hold(files, tmp_path):
    source = files[1]['avi']
    new = tags.write(source, tmp_path / 'new.avi', {'title': 'x', 'show': None})
    assert proof.prove(source, new, {'title', 'show'})


def test_a_file_that_leads_the_reading_astray_is_only_refused(tmp_path, files):
    deep = b''
    for _ in range(3000):
        deep = box(b'mdia', deep)
    odd = tmp_path / 'deep.mp4'
    for index in (box(b'moov', box(b'trak', deep)), box(b'moov', box(b'trak', box(b'mdia', box(b'minf', box(b'stbl', box(b'stco'))))))):
        odd.write_bytes(box(b'ftyp', b'isom' + bytes(4)) + index + box(b'mdat', bytes(50)))
        with pytest.raises((tags.Unusual, Unproven)):
            proof.prove(odd, tags.write(odd, tmp_path / 'no.mp4', {'title': 'x'}), {'title'})


def test_places_of_64_bits_as_in_files_over_4_gb(files, tmp_path):
    """The table such files keep their places in ("co64"), with a new title that moves all the data."""
    from core.tags import mp4
    old = files[1]['fast'].read_bytes()
    head, index, *rest = [part for part in boxes(old) if part[0] != b'free']

    def wide(data, by):
        out = b''
        for kind, body in boxes(data):
            if kind in (b'trak', b'mdia', b'minf', b'stbl'):
                body = wide(body, by)
            elif kind == b'stco':
                count = struct.unpack_from('>I', body, 4)[0]
                kind, body = b'co64', body[:8] + b''.join(struct.pack('>Q', place + by) for place in struct.unpack_from(f'>{count}I', body, 8))
            out += box(kind, body)
        return out
    first = old.index(b'mdat') - 4
    by = len(rebox([head])) + len(wide(index[1], 0)) + 8 - first
    big = tmp_path / 'big.mp4'
    big.write_bytes(rebox([head, (b'moov', wide(index[1], by)), *rest]))
    assert media.stream_hashes(big) == media.stream_hashes(files[1]['fast'])
    new = tags.write(big, tmp_path / 'new.mp4', {'title': 'A title that needs room ' * 40})
    assert b'co64' in new.read_bytes() and new.stat().st_size > big.stat().st_size and proof.prove(big, new, {'title'})
    data = bytearray(new.read_bytes())
    data[data.index(b'co64') + 19] ^= 1
    assert look(big.read_bytes(), bytes(data), 'mp4', {'title'})
