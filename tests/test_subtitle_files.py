"""The subtitle files that belong to a video."""
from pathlib import Path

import pytest

from core.subtitles import cues, files


def test_files_beside_a_video_with_its_own_name_first(tmp_path):
    for name in ('Film.mp4', 'film.en.srt', 'Film.srt', 'film.es-MX.vtt', 'film.txt', 'films.srt', 'other.srt', 'film.part 2.mp4', 'film.part 2.srt'):
        (tmp_path / name).write_text('x')
    assert [path.name for path in files.beside(tmp_path / 'Film.mp4')] == ['Film.srt', 'film.en.srt', 'film.es-MX.vtt']
    assert [path.name for path in files.beside(tmp_path / 'film.part 2.mp4')] == ['film.part 2.srt']
    assert files.beside(tmp_path / 'nowhere' / 'a.mp4') == []


@pytest.mark.parametrize('name, language', [('film.srt', ''), ('film.en.srt', 'en'), ('film.eng.srt', 'en'), ('film.English.srt', 'en'),
                                            ('film.es-MX.srt', 'es'), ('film.spa.forced.srt', 'es'), ('film.1080p.srt', ''), ('a.pol.ass', 'pl')])
def test_the_language_in_a_name(name, language):
    assert files.language_of(Path(name)) == language


def test_a_file_is_read_whatever_its_letters(tmp_path):
    file = tmp_path / 'film.srt'
    file.write_bytes('1\n00:00:01,000 --> 00:00:02,500\n¿Qué pasó, señor?\n'.encode('cp1252'))
    [cue] = cues.read(file).cues
    assert (cue.start, cue.end, cue.text) == (1.0, 2.5, '¿Qué pasó, señor?')
