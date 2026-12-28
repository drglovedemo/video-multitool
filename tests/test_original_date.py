"""New files get the date of the file they were made from: only when the user wants it, and never where the date is private."""
import os
import time

import pytest

from core import safety, settings
from core.errors import MultitoolError, UnsafePath
from core.safety import OutputGuard

JUNE = 1_750_000_000


@pytest.fixture
def make(tmp_path):
    source = tmp_path / 'holiday.mov'
    source.write_bytes(b'the original')
    os.utime(source, (JUNE, JUNE))
    guard = OutputGuard(tmp_path / 'out')

    def made(**options):
        with guard.workspace('Converted') as work:
            (work / 'new.mp4').write_bytes(b'new')
            path = guard.finalize(work / 'new.mp4', guard.folder('Converted'), 'holiday.mp4', **{'source': source, **options})
        assert source.stat().st_mtime == JUNE and source.read_bytes() == b'the original'
        assert guard.is_own(path) and guard.unchanged_since_recorded(path)
        return path.stat().st_mtime
    return made


def test_it_is_off_unless_switched_on(make):
    assert settings.DEFAULTS[settings.KEEP_DATE] is False
    assert abs(make() - time.time()) < 60


def test_switched_on_the_new_file_has_the_originals_date(make):
    settings.current().set(settings.KEEP_DATE, True)
    assert make(kind='convert') == JUNE


def test_a_file_saved_beside_the_original_has_it_too(tmp_path):
    source, guard = tmp_path / 'videos' / 'holiday.mov', OutputGuard(tmp_path / 'out')
    source.parent.mkdir()
    source.write_bytes(b'the original')
    os.utime(source, (JUNE, JUNE))
    settings.current().set(settings.KEEP_DATE, True)
    with guard.workspace('Converted') as work:
        (work / 'new.mp4').write_bytes(b'new')
        made = guard.publish_beside(work / 'new.mp4', source, 'holiday.mp4', kind='convert')
    assert made.parent == source.parent and made.stat().st_mtime == JUNE


@pytest.mark.parametrize('options', [{'kind': 'private_info'}, {'kind': 'original-backup'}, {'source': None},
                                     {'source': 'Z:/gone/holiday.mov'}])
def test_where_there_is_no_date_to_give_it_is_todays(make, options):
    settings.current().set(settings.KEEP_DATE, True)
    assert abs(make(**options) - time.time()) < 60


def test_private_info_asks_for_that_by_its_kind():
    """The page says ``kind='private_info'``: a new name there would bring the date back."""
    from pathlib import Path
    logic = Path(__file__).parents[1] / 'tools' / 'private_info' / 'logic.py'
    if logic.is_file():
        assert "kind='private_info'" in logic.read_text('utf-8')


def test_a_mistake_inside_the_app_is_said_in_plain_words(tmp_path):
    """The folder and the reason are for Details and the log."""
    from core import texts
    guard = OutputGuard(tmp_path / 'out')
    with pytest.raises(UnsafePath) as problem:
        guard.check(tmp_path / 'elsewhere.mp4')
    assert str(problem.value) == texts.UNEXPECTED and 'elsewhere.mp4' in problem.value.details
    guard._unsaved_damage = True
    with pytest.raises(MultitoolError) as problem:
        guard._check_damage()
    assert str(problem.value) == texts.LIST_DAMAGED.format(name=safety.MANIFEST)
