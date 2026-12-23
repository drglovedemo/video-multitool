"""Details in files (core/tags): what is written is what is read, by this app and by ffprobe, in every kind of file."""
import struct
from pathlib import Path

import pytest

from conftest import ffmpeg, make_clip
from core import media, tags
from tests.tag_help import KINDS, LONG, box, boxes, changes_for, ebml, in_moov, picture, rebox, rich, with_pictures


@pytest.fixture(scope='module')
def files(tmp_path_factory):
    folder = tmp_path_factory.mktemp('tags')
    return folder, rich(folder)


@pytest.mark.parametrize('kind', [*KINDS, 'fast'])
def test_all_details_are_read_back_and_can_be_taken_out_again(files, tmp_path, kind):
    folder, made = files
    source = made[kind]
    before = source.read_bytes()
    old = tags.read(source)
    assert old.title == ('Old title' if kind != 'fast' else 'Old title') and old.year == '2001-05-06'
    changes = tags.checked(changes_for(source, picture(folder, 'other.png', 'blue')))
    new = tags.write(source, tmp_path / f'new{source.suffix}', changes)
    found = tags.read(new)
    assert {name: getattr(found, name) for name in changes} == changes
    seen = tags.from_clip(media.read(new))
    assert seen.title == LONG['title'] and seen.year == '2024'
    if 'show' in changes:
        assert seen.show == 'A Show' and seen.season == 0 and seen.episode == (300 & 255 if kind in ('mp4', 'fast') else 300)
    assert dict(media.read(new).tags).items() >= {k: v for k, v in media.read(source).tags.items()
                                                  if k.lower() in ('genre', 'comment', 'encoder')}.items()
    gone = tags.write(new, tmp_path / f'gone{source.suffix}', dict.fromkeys(changes))
    assert tags.read(gone) == tags.Details() and source.read_bytes() == before


@pytest.mark.parametrize('kind', [*KINDS, 'fast'])
def test_one_edit_leaves_the_other_details(files, tmp_path, kind):
    source, new = files[1][kind], tmp_path / f'new{files[1][kind].suffix}'
    tags.write(source, new, {'year': '1999'})
    old = tags.read(source)
    assert tags.read(new) == old.with_changes({'year': '1999'}) and old.title


def test_many_edits_in_a_row_do_not_pile_up(files, tmp_path):
    for kind in KINDS:
        source, sizes = files[1][kind], []
        for number in range(6):
            new = tags.write(source, tmp_path / f'{number}{source.suffix}', {'title': f'Title {number}' * (1 + number % 3)})
            sizes.append(new.stat().st_size)
            source = new
        assert tags.read(source).title == 'Title 5' * 3 and max(sizes) - min(sizes) < 200


def test_what_each_kind_of_file_can_hold(files, tmp_path):
    made = files[1]
    assert tags.stores(made['mp4']) == tags.stores(made['mkv']) == set(tags.FIELDS)
    assert tags.stores(made['webm']) == set(tags.FIELDS) - {'cover'}
    assert tags.stores(made['mov']) == tags.stores(made['avi']) == {'title', 'year'}
    stream = tmp_path / 'a.ts'
    ffmpeg('-i', made['mov'], '-map', '0:v', '-map', '0:a', '-c', 'copy', stream)
    assert tags.stores(stream) == set()
    with pytest.raises(tags.CannotHold, match='MP4 or MKV'):
        tags.write(stream, tmp_path / 'b.ts', {'title': 'x'})
    with pytest.raises(tags.CannotHold, match='show, season'):
        tags.write(made['mov'], tmp_path / 'b.mov', {'title': 'x', 'show': 'y', 'season': 1})
    assert not (tmp_path / 'b.ts').exists() and not (tmp_path / 'b.mov').exists()
    renamed = tmp_path / 'really a mov.mp4'
    renamed.write_bytes(made['mov'].read_bytes())
    assert tags.family(renamed) == 'mov'                # by what is in it, not by its name


def test_values_are_checked_before_anything_is_written():
    assert tags.checked({'title': '  a \n b\t', 'year': ' 1999 ', 'season': '07', 'episode': 0, 'show': ' '}) == {
        'title': 'a b', 'year': '1999', 'season': 7, 'episode': 0, 'show': None}
    for wrong in ({'year': '99'}, {'year': '20x4'}, {'season': '-1'}, {'episode': '1.5'}, {'season': '10000'}, {'year': '٢٠٢٤'}):
        with pytest.raises(tags.BadDetail) as told:
            tags.checked(wrong)
        assert told.value.field == next(iter(wrong))


def test_only_real_pictures_become_covers(tmp_path, monkeypatch):
    fake = tmp_path / 'cover.jpg'
    fake.write_bytes(b'\xff\xd8\xff\xe0 nothing else')
    with pytest.raises(tags.BadDetail):
        tags.read_cover(fake)
    assert picture(tmp_path, 'real.png').size == (60, 90) and picture(tmp_path, 'real.jpg').size == (60, 90)
    from core.tags import model
    monkeypatch.setattr(model, 'MOST_COVER', 50)
    with pytest.raises(tags.BadDetail, match='too big'):
        tags.read_cover(tmp_path / 'real.png')


def test_a_file_in_fragments_is_not_changed_in_place(files, tmp_path):
    source = tmp_path / 'fragments.mp4'
    ffmpeg('-i', files[1]['mov'], '-map', '0:v', '-c', 'copy', '-movflags', 'frag_keyframe+empty_moov', source)
    with pytest.raises(tags.Unusual):
        tags.write(source, tmp_path / 'new.mp4', {'title': 'x' * 50})
    assert not (tmp_path / 'new.mp4').exists()


def test_places_that_no_longer_fit_their_table_are_refused(files, tmp_path):
    """A file of nearly 4 GB: moving its picture would need bigger numbers than its table has."""
    from core.tags import mp4
    table = rebox([(b'trak', box(b'mdia', box(b'minf', box(b'stbl', box(b'stco', struct.pack('>III', 0, 1, 2**32 - 50))))))])
    assert mp4._moved_tables(table, 0, 49) != table
    with pytest.raises(tags.Unusual):
        mp4._moved_tables(table, 0, 50)


def test_phones_keep_a_title_with_a_name_of_its_own(files, tmp_path):
    """iPhones and QuickTime: "moov/meta" with named keys. A title there is changed there too."""
    def item(number, text):
        return box(struct.pack('>I', number), box(b'data', struct.pack('>II', 1, 0) + text))
    keys = b''.join(box(b'mdta', name) for name in (b'com.apple.quicktime.make', b'com.apple.quicktime.title'))
    named = rebox([(b'hdlr', bytes(8) + b'mdta' + bytes(13)), (b'keys', struct.pack('>II', 0, 2) + keys),
                   (b'ilst', item(1, b'A phone') + item(2, b'Named title'))])
    source, new = tmp_path / 'phone.mov', tmp_path / 'new.mov'
    source.write_bytes(in_moov(files[1]['mov'].read_bytes(), lambda parts: [*[p for p in parts if p[0] != b'udta'], (b'meta', named)]))
    assert tags.read(source).title == 'Named title'
    tags.write(source, new, {'title': 'Mine'})
    told = media.read(new).tags
    assert tags.read(new).title == 'Mine' and told['com.apple.quicktime.title'] == told['title'] == 'Mine'
    assert told['com.apple.quicktime.make'] == 'A phone'


def test_old_letters_are_read_as_they_were_written(files, tmp_path):
    source = tmp_path / 'mac.mov'
    text = 'Año'.encode('mac_roman')
    source.write_bytes(in_moov(files[1]['mov'].read_bytes(), lambda parts: [
        *[p for p in parts if p[0] != b'udta'], (b'udta', box(b'\xa9nam', struct.pack('>HH', len(text), 0) + text) + bytes(4))]))
    assert tags.read(source).title == 'Año'
    assert tags.read(tags.write(source, tmp_path / 'new.mov', {'year': '2000'})) == tags.Details(title='Año', year='2000')


def test_the_cover_of_an_mkv_is_replaced_and_other_attached_files_stay(files, tmp_path):
    folder, made = files
    source, new = made['mkv'], tmp_path / 'new.mkv'
    old, other = picture(folder), picture(folder, 'other.png', 'blue')
    assert tags.read(source).cover == old
    tags.write(source, new, {'cover': other})
    clip = media.read(new)
    attached = [Path(s['tags'].get('filename')).name for s in clip.info['streams'] if s['codec_type'] == 'attachment' or s['index'] in clip.covers]
    assert tags.read(new).cover == other and sorted(attached) == ['cover.png', 'letters.ttf']


@pytest.mark.parametrize('kind, covers', [('mkv', ['cover.jpg', 'cover_land.jpg', 'small_cover.jpg']), ('mp4', ['cover.jpg', 'wide.jpg'])])
def test_all_cover_pictures_go_together_and_are_counted_before(files, tmp_path, kind, covers):
    """One left behind would still show the old picture. What is counted is what goes: nobody is surprised."""
    others = ['holiday.jpg'] if kind == 'mkv' else []
    for name, colour in zip([*covers, *others], ('red', 'green', 'yellow', 'white')):
        picture(tmp_path, name, colour)
    source = with_pictures(files[1][kind], tmp_path / f'covers.{kind}', *(tmp_path / name for name in [*covers, *others]))
    before, count = source.read_bytes(), len(media.read(source).covers)
    assert count == len(covers) + len(others) and tags.cover_pictures(media.read(source)) == len(covers)
    blue = picture(tmp_path, 'other.png', 'blue')
    new = tags.write(source, tmp_path / f'new.{kind}', {'cover': blue})
    assert tags.read(new).cover == blue and tags.cover_pictures(media.read(new)) == 1
    assert len(media.read(new).covers) == count - len(covers) + 1
    out = tags.write(source, tmp_path / f'out.{kind}', {'cover': None})
    assert tags.cover_pictures(media.read(out)) == 0 and len(media.read(out).covers) == len(others)
    title = tags.write(source, tmp_path / f'title.{kind}', {'title': 'Only the title'})
    assert tags.cover_pictures(media.read(title)) == len(covers) and source.read_bytes() == before


def test_a_file_without_a_place_for_a_cover_counts_none(files):
    assert [tags.cover_pictures(media.read(files[1][kind])) for kind in ('mov', 'webm', 'avi')] == [0, 0, 0]
    assert tags.cover_pictures(media.read(files[1]['mkv'])) == 1


def test_an_mkv_without_free_room_is_refused_and_with_it_moves_nothing(files, tmp_path):
    source = files[1]['mkv'].read_bytes()
    start = source.index(b'\x1f\x43\xb6\x75')
    new = tags.write(files[1]['mkv'], tmp_path / 'new.mkv', {'title': 'T' * 900, 'show': 'S' * 900}).read_bytes()
    assert new.index(b'\x1f\x43\xb6\x75') == start and tags.read(tmp_path / 'new.mkv').title == 'T' * 900
    # the shortest file there can be: no list of contents, no empty room
    data = files[1]['webm'].read_bytes()
    from core.tags import matroska
    with open(files[1]['webm'], 'rb') as file:
        layout = matroska.Layout(file, len(data))
        parts = {part[0]: data[part[1]:part[3]] for part in layout.front}
        rest = data[layout.first:layout.last]
        head = data[:layout.at]
    tight = tmp_path / 'tight.webm'
    tight.write_bytes(head + ebml(b'\x18\x53\x80\x67', parts[matroska.INFO] + parts[matroska.TRACKS] + rest))
    assert media.read(tight).video is not None
    with pytest.raises(tags.Unusual):
        tags.write(tight, tmp_path / 'x.webm', {'title': 'Longer than it was before'})


def test_an_avi_without_room_is_refused(tmp_path):
    source = make_clip(tmp_path / 'a.avi')
    data = bytearray(source.read_bytes())
    at = data.rindex(b'JUNK', 0, data.index(b'movi'))
    data[at + 8:at + 12] = b'GPS!'                      # that room is not empty: some cameras keep things in it
    source.write_bytes(data)
    with pytest.raises(tags.Unusual):
        tags.write(source, tmp_path / 'new.avi', {'title': 'A long title that needs room of its own'})


@pytest.mark.parametrize('kind', KINDS)
def test_damaged_files_are_a_plain_refusal(files, tmp_path, kind):
    data = files[1][kind].read_bytes()
    broken = tmp_path / f'broken.{kind}'
    for length in (0, 3, 12, 40, 200, len(data) // 2, len(data) - 1):
        broken.write_bytes(data[:length])
        for work in (lambda: tags.read(broken), lambda: tags.write(broken, tmp_path / f'x{length}.{kind}', {'title': 'x'})):
            try:
                work()
            except tags.MultitoolError:
                pass
            (tmp_path / f'x{length}.{kind}').unlink(missing_ok=True)


def test_boxes_help_is_right(files):
    data = files[1]['mov'].read_bytes()
    assert rebox(boxes(data)) == data


def test_a_file_that_is_there_is_never_written_over_or_removed(files, tmp_path):
    """Not even when somebody asks to write a file onto itself."""
    source = tmp_path / 'only copy.mp4'
    source.write_bytes(files[1]['mp4'].read_bytes())
    before = source.read_bytes()
    for target in (source, tmp_path / 'other.mp4'):
        target.touch()
        there = target.read_bytes()
        with pytest.raises(FileExistsError):
            tags.write(source, target, {'title': 'x'})
        assert target.read_bytes() == there
    assert source.read_bytes() == before


def test_a_number_without_end_is_no_number():
    with pytest.raises(tags.BadDetail):
        tags.checked({'season': '9' * 5000})
