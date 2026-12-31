"""What names of videos say (core/tidynames.py). All names are made up or say only what kind of name it is."""
from datetime import date

import pytest

from core.tidynames import Said, clean_title, is_file_name, plain, read_name

NEXT = date.today().year + 1


@pytest.mark.parametrize('name, said', [
    ('Coast.S01E02.1080p.WEB', Said('', '', 'Coast', 1, 2)),
    ('Coast.S01E02.The.Tides.1080p.WEB-DL.x264-GRP', Said('The Tides', '', 'Coast', 1, 2)),
    ('Coast.S01E02.WEB', Said('', '', 'Coast', 1, 2)),
    ('Coast.S01E02.Part 2.1080p.WEB', Said('Part 2', '', 'Coast', 1, 2)), ('Mr. Smith S01E02', Said('', '', 'Mr. Smith', 1, 2)),
    ('coast_s1e2_the_tides', Said('the tides', '', 'coast', 1, 2)),
    ('Coast - S01E02 - The Tides', Said('The Tides', '', 'Coast', 1, 2)),
    ('Coast - 1x02 - The Tides', Said('The Tides', '', 'Coast', 1, 2)),
    ('Coast.S01E02E03.HDTV', Said('', '', 'Coast', 1, 2)),
    ('Coast (2005) S01E02', Said('', '', 'Coast (2005)', 1, 2)),
    ('Coast S01E05 The Web', Said('The Web', '', 'Coast', 1, 5)),               # a word of the title, not where it is from
    ('S01E02', Said('', '', '', 1, 2)),
    ('S.E.A.S01E01.720p', Said('', '', 'S.E.A.', 1, 1)),
    ('La costa Temporada 1 Capítulo 3 - El faro', Said('El faro', '', 'La costa', 1, 3)),
    ('[Group] Coast - 05 (1080p) [ABCD1234]', Said('', '', 'Coast', None, 5)),
    ('Coast Episode 4 The Lighthouse', Said('The Lighthouse', '', 'Coast', None, 4, sure=False)),
    ('Abs 3x10 workout', Said('workout', '', 'Abs', 3, 10, sure=False)),
    ('The Long Way Home (2019)', Said('The Long Way Home', '2019')),
    ('The.Long.Way.Home.2019.1080p.BluRay.x264', Said('The Long Way Home', '2019')),
    ('The Long Way Home [2019] 720p', Said('The Long Way Home', '2019')),
    ('The Long Way Home (2019) - Part 2', Said('The Long Way Home - Part 2', '2019')),
    ('2001 Ways Home (1968)', Said('2001 Ways Home', '1968')),
    ('1917.2019.1080p', Said('1917', '2019')),
    ('2012', Said('2012')),
    (f'Home {NEXT + 20}', Said(f'Home {NEXT + 20}')),                           # no film of that year yet
    ('Holiday 2019', Said('Holiday', '2019', sure=False)),
    ('2019 trip to the sea', Said('2019 trip to the sea')),
    ('2026-02-17 party', Said()),
    ('VID_20260217_213044', Said()),
    ('Harbour at night', Said('Harbour at night')),
    ('Beach day (4K Remaster)', Said('Beach day (4K Remaster)')),
    ('Beach day (Official Video) [HD]', Said('Beach day')),
    ('1080p', Said()), ('', Said())])
def test_a_name_says_what_it_says(name, said):
    assert read_name(name) == said


@pytest.mark.parametrize('title, clean', [
    ('Tides (Official Video) [HD]', 'Tides'), ('Tides (Lyrics)', 'Tides'), ('Tides [1080p]', 'Tides'), ('Tides.1080p.WEB-DL.x264-GRP', 'Tides'),
    ('Tides (Live)', 'Tides (Live)'), ('Tides (Official Remix)', 'Tides (Official Remix)'), ('Music', 'Music'), ('Tides  and   storms', 'Tides and storms'),
    ('MAD WEB', 'MAD'), ("Charlotte's web", "Charlotte's web"), ('1080p', '1080p'), ('Tides 5.1', 'Tides 5.1'), ('What？', 'What?')])
def test_a_title_loses_only_what_describes_the_file(title, clean):
    assert clean_title(title) == clean and clean_title(clean) == clean


def test_the_name_of_a_download_is_told_from_a_title():
    assert is_file_name('Coast.S01E02.1080p.WEB') and is_file_name('Home 2019 x264-GRP')
    assert not is_file_name('Coast') and not is_file_name('Episode 4') and not is_file_name('Home (2019)')


def test_names_are_compared_without_accents_and_signs():
    assert plain('Canción: Uno!') == plain('cancion uno') == 'cancionuno'


def test_odd_names_end_in_a_moment():
    """No pattern may take for ever, whatever a file is called."""
    for odd in ('(' * 3000, '.' * 3000, 'a.' * 1500, 'S01E' * 800, '[' * 1500 + ']' * 1500, '1x' * 1500, ' - ' * 1000, '🌊' * 1000, '2019 ' * 600):
        read_name(odd), clean_title(odd)
