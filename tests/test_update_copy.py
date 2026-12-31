"""New details in a copy this app saved before (core/tags/save.py, ``to_own``). The rule: only such a copy, only while it is exactly what the
app put there, and whatever goes wrong it is the whole old or the whole new version. The original keeps every byte."""
import os
import shutil
import sys

import pytest

from conftest import ROOT, snapshot
from core import hidden, media, safety, settings, tags
from core.errors import Cancelled, FileProblem, MultitoolError
from core.proc import CancelToken
from core.tags import save
from tests.tag_help import KINDS, changes_for, picture, rich

FIRST, THEN = {'title': 'First'}, {'year': '2021'}


@pytest.fixture(scope='module')
def made(tmp_path_factory):
    folder = tmp_path_factory.mktemp('update')
    return folder, rich(folder)


@pytest.fixture
def videos(made, tmp_path):
    folder = tmp_path / 'Videos'
    folder.mkdir()
    for path in made[1].values():
        shutil.copy2(path, folder)
    return folder


@pytest.fixture
def copied(videos, guard):
    """(the original, the app's copy with a title)."""
    source = videos / 'rich.mp4'
    return source, save.to_copy(source, FIRST, guard, 'Library').path


def in_library(guard) -> list[str]:
    return sorted(path.name for path in (guard.root / 'Library').iterdir())


@pytest.mark.parametrize('kind', KINDS)
def test_the_copy_keeps_its_earlier_details_and_gets_the_new_ones(videos, guard, tmp_path, kind):
    source, before = videos / f'rich.{kind}', snapshot(videos)
    copy = save.to_copy(source, FIRST, guard, 'Library').path
    more = changes_for(source, picture(tmp_path)) | {'title': 'Second'}
    shares = []
    saved = save.to_own(copy, more, guard, 'Library', moved=shares.append)
    assert saved.updated and saved.path == copy and in_library(guard) == [f'rich.{kind}']
    found = tags.read(copy)
    assert found.title == 'Second' and all(getattr(found, name) == value for name, value in more.items())
    assert shares == sorted(shares) and shares[-1] == 1.0 and snapshot(videos) == before
    assert list(media.stream_hashes(copy).values())[:2] == list(media.stream_hashes(source).values())[:2]
    assert guard.unchanged_since_recorded(copy) and save.own_copy(guard, copy)['source'] == str(source)
    assert save.to_own(copy, THEN, guard, 'Library').details.title == 'Second'          # and again


def test_only_a_copy_with_details_is_ever_replaced(videos, guard, copied):
    source, copy = copied
    before = snapshot(videos)
    with guard.workspace('Converted') as work:
        shutil.copy(source, work / 'new.mp4')
        converted = guard.finalize(work / 'new.mp4', guard.folder('Converted'), 'made.mp4', source=source, kind='convert')
    mine = guard.root / 'Library' / 'my own.mp4'
    shutil.copy(source, mine)                                   # the user's file, though it lies among the app's
    for path in (source, converted, mine):
        sha = safety.file_sha256(path)
        with pytest.raises(safety.ChangedMeanwhile):
            save.to_own(path, THEN, guard, 'Library')
        assert safety.file_sha256(path) == sha and save.own_copy(guard, path) is None
    assert snapshot(videos) == before


def test_a_copy_that_somebody_changed_is_left_alone(guard, copied):
    copy = copied[1]
    tags.write(copy, copy.with_name('x.mp4'), {'show': 'By another program'})
    os.replace(copy.with_name('x.mp4'), copy)
    theirs = copy.read_bytes()
    with pytest.raises(safety.ChangedMeanwhile, match='another program'):
        save.to_own(copy, THEN, guard, 'Library')
    assert copy.read_bytes() == theirs


@pytest.mark.parametrize('moment', ['write', '_read_back', 'wait_until_free'])
def test_a_copy_that_changes_while_it_is_worked_on_is_left_alone(guard, copied, monkeypatch, moment):
    copy, real = copied[1], getattr(save, moment)

    def meanwhile(*args, **options):
        found = real(*args, **options)
        with open(copy, 'ab') as file:
            file.write(b'\0' * 64)
        return found
    monkeypatch.setattr(save, moment, meanwhile)
    before = copy.read_bytes()
    with pytest.raises(MultitoolError):
        save.to_own(copy, THEN, guard, 'Library')
    assert copy.read_bytes().startswith(before) and len(copy.read_bytes()) > len(before)


@pytest.mark.parametrize('moment', range(6))
def test_a_full_drive_leaves_the_old_copy_or_the_whole_new_one(videos, guard, copied, monkeypatch, moment):
    copy, count, real, before = copied[1], [0], os.fsync, snapshot(videos)
    old = copy.read_bytes()

    def full(handle):
        count[0] += 1
        if count[0] == moment + 1:
            raise OSError(28, 'No space left on device', 'x')
        return real(handle)
    monkeypatch.setattr(os, 'fsync', full)
    try:
        save.to_own(copy, THEN, guard, 'Library')
    except FileProblem as error:
        assert 'full' in str(error) and copy.read_bytes() == old
    else:
        assert tags.read(copy).year == '2021' and tags.read(copy).title == 'First'
    monkeypatch.undo()
    assert snapshot(videos) == before and in_library(guard) == ['rich.mp4']


def test_too_little_room_is_said_before_any_work(guard, copied, monkeypatch):
    old = copied[1].read_bytes()
    monkeypatch.setattr(shutil, 'disk_usage', lambda _path: shutil._ntuple_diskusage(10**9, 10**9, 1000))
    with pytest.raises(FileProblem, match='GB'):
        save.to_own(copied[1], THEN, guard, 'Library')
    assert copied[1].read_bytes() == old


@pytest.mark.skipif(sys.platform != 'win32', reason='only Windows keeps a file that is open from being replaced')
def test_a_copy_that_is_open_elsewhere_is_said(guard, copied, monkeypatch):
    monkeypatch.setattr(save, '_PATIENCE_S', 0.1)
    copy = copied[1]
    old = copy.read_bytes()
    with open(copy, 'rb'):
        with pytest.raises(FileProblem, match='rich.mp4'):
            save.to_own(copy, THEN, guard, 'Library')
    assert copy.read_bytes() == old and in_library(guard) == ['rich.mp4']
    save.to_own(copy, THEN, guard, 'Library')
    assert tags.read(copy).year == '2021'


def test_a_copy_that_somebody_protected_is_left_alone(guard, copied):
    copy = copied[1]
    os.chmod(copy, 0o444)
    try:
        with pytest.raises(safety.ChangedMeanwhile):
            save.to_own(copy, THEN, guard, 'Library')
        assert tags.read(copy).year != '2021'
    finally:
        os.chmod(copy, 0o644)


def test_cancel_at_any_moment_leaves_a_whole_copy(videos, guard, copied):
    copy, before = copied[1], snapshot(videos)
    old, looks = copy.read_bytes(), [0]

    class Count(CancelToken):
        at = None

        @property
        def cancelled(self):
            looks[0] += 1
            return self.at is not None and looks[0] >= self.at

        def check(self):
            if self.cancelled:
                raise Cancelled()
    for at in (1, 2, 4, 7, 11, 16):
        looks[0], token = 0, Count()
        token.at = at
        with pytest.raises(Cancelled):
            save.to_own(copy, THEN, guard, 'Library', cancel=token)
        assert copy.read_bytes() == old
    assert snapshot(videos) == before and in_library(guard) == ['rich.mp4']


def test_the_date_of_the_original_stays_when_that_is_wanted(videos, guard):
    settings.current().set(settings.KEEP_DATE, True)
    source = videos / 'rich.mp4'
    os.utime(source, (1_500_000_000, 1_500_000_000))
    copy = save.to_copy(source, FIRST, guard, 'Library').path
    save.to_own(copy, THEN, guard, 'Library')
    assert os.stat(copy).st_mtime == 1_500_000_000


def test_a_second_name_of_the_original_is_not_written_through(videos, guard, copied):
    """A program that looks for doubles can make the copy and another file one and the same."""
    source, copy = copied
    same = source.with_name('same.mp4')
    shutil.copy(copy, same)
    copy.unlink()
    try:
        os.link(same, copy)
    except OSError:
        pytest.skip('this drive has no hard links')
    before = snapshot(videos)
    save.to_own(copy, THEN, guard, 'Library')
    assert snapshot(videos) == before and tags.read(copy).year == '2021'


CRASH = '''
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[4])
from core import safety, proof
from core.tags import save
out, copy, point = sys.argv[1:4]

def after(where, name):
    real = getattr(where, name)
    def wrapped(*args, **options):
        real(*args, **options)
        os._exit(9)
    setattr(where, name, wrapped)

if point == 'half written':
    from core.tags import pieces
    pieces.os.fsync = lambda handle: os._exit(9)
elif point == 'replaced':                   # in its place, but not on the list yet
    safety.OutputGuard._remember = lambda *args, **options: os._exit(9)
else:
    after(*{'written': (save, 'write'), 'proven': (proof, 'prove'), 'read back': (save, '_read_back'), 'done': (safety.OutputGuard, 'replace_own')}[point])
save.to_own(Path(copy), {'year': '2021'}, safety.OutputGuard(out), 'Library')
'''


@pytest.mark.parametrize('point', ['half written', 'written', 'proven', 'read back', 'replaced', 'done'])
def test_a_crash_at_any_step_leaves_one_whole_copy(videos, guard, copied, point):
    source, copy = copied
    before, old = snapshot(videos), copy.read_bytes()
    ended = hidden.run([sys.executable, '-c', CRASH, str(guard.root), str(copy), point, str(ROOT)], capture_output=True, timeout=120, cwd=ROOT)
    assert ended.returncode == 9, ended.stderr.decode('utf-8', 'replace')
    assert snapshot(videos) == before
    if point in ('replaced', 'done'):
        assert (tags.read(copy).title, tags.read(copy).year) == ('First', '2021')
    else:
        assert copy.read_bytes() == old
    anew = safety.OutputGuard(guard.root)
    if point == 'replaced':                 # the list knows the old one: it counts as changed, so nothing replaces it
        with pytest.raises(safety.ChangedMeanwhile):
            save.to_own(copy, {'show': 'Coast'}, anew, 'Library')
    else:
        save.to_own(copy, {'show': 'Coast'}, anew, 'Library')
        assert tags.read(copy).show == 'Coast'


def test_a_copy_goes_into_its_folders_and_names_the_users_own_file_as_its_source(videos, guard, copied):
    source, copy = copied
    second = save.to_copy(copy, THEN, guard, 'Library', into=('Coast', 'Season 1'), made_from=source)
    assert second.path == guard.root / 'Library' / 'Coast' / 'Season 1' / 'rich.mp4'
    assert save.own_copy(guard, second.path)['source'] == str(source) and tags.read(second.path).title == 'First'
