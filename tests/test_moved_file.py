"""A file that was moved after it was added: said in plain words, with its name and not its whole place."""
import pytest

from core import media, texts_es_mx
from core.errors import MediaError


def test_a_moved_file_is_said_plainly(tmp_path):
    with pytest.raises(MediaError) as gone:
        media.probe(tmp_path / 'gone.mp4')
    assert str(gone.value) == 'gone.mp4 is no longer where it was. Was it moved, renamed or deleted?'
    spanish = texts_es_mx.MEDIA_NOT_A_FILE.format(path=tmp_path / 'gone.mp4')
    assert spanish.startswith('gone.mp4 ') and str(tmp_path) not in spanish
