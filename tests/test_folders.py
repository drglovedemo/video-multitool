"""Files found in folders: their order, and names that only look alike."""
from conftest import two_look_alikes
from core import folders, media


def test_numbers_in_names_are_sorted_as_numbers():
    names = ['Clip 10.mp4', 'clip 2.mp4', 'Clip 1.mp4', 'b.mp4', '3.mp4']
    assert sorted(names, key=folders.natural_key) == ['3.mp4', 'b.mp4', 'Clip 1.mp4', 'clip 2.mp4', 'Clip 10.mp4']


def test_a_name_comes_before_the_same_name_with_a_number():
    names = ['holiday2.mp4', 'holiday.mp4', 'Holiday.mkv', 'holiday10.mp4']
    assert sorted(names, key=folders.natural_key) == ['Holiday.mkv', 'holiday.mp4', 'holiday2.mp4', 'holiday10.mp4']


def test_names_that_only_look_alike_are_two_files(tmp_path):
    two_look_alikes(tmp_path, b'x')
    assert len(media.collect([tmp_path])[0]) == 2
    assert len(media.collect([tmp_path, tmp_path / 'Masse.mp4', tmp_path])[0]) == 2       # still each one only once
    if (tmp_path / 'MASSE.mp4').exists():                       # Windows, most Macs: the same file in other capitals
        assert len(media.collect([tmp_path / 'MASSE.mp4', tmp_path / 'Masse.mp4'])[0]) == 1


def test_a_listed_file_is_found_by_its_place_not_by_letters_that_look_alike(tmp_path):
    two_look_alikes(tmp_path, b'x')
    listed = media.Places([(tmp_path / 'Masse.mp4', 'first')])
    assert listed.get(tmp_path / 'Masse.mp4') == 'first' and tmp_path / 'Masse.mp4' in listed
    assert listed.get(tmp_path / 'Maße.mp4') is None and tmp_path / 'Maße.mp4' not in listed
    listed.add(tmp_path / 'Maße.mp4', 'second')
    assert (listed.get(tmp_path / 'Maße.mp4'), listed.get(tmp_path / 'Masse.mp4')) == ('second', 'first')
    if (tmp_path / 'MASSE.mp4').exists():               # a drive that does not tell capitals apart
        assert listed.get(tmp_path / 'MASSE.mp4') == 'first'
    assert media.Places([(tmp_path / 'gone.mp4', 1)]).get(tmp_path / 'gone.mp4') == 1
