"""Saving details into a copy or into the original, and putting the old version back (core/tags/save.py). The rule: whatever goes
wrong, at any moment, the original is byte for byte what it was, or the new version is whole and the old one is kept."""
import os
import shutil
import stat
import sys
from pathlib import Path

import pytest

from conftest import ROOT, ffmpeg, make_clip, snapshot
from core import hidden, media, proof, safety, tags
from core.errors import Cancelled, FileProblem
from core.proc import CancelToken
from core.tags import save
from tests.tag_help import KINDS, changes_for, picture, rich
from tests.test_originals import Bin

NEW = {'title': 'New title', 'year': '2020'}
AS_SHIPPED = save.TO_ORIGINALS


@pytest.fixture(autouse=True)
def switched_on(monkeypatch):
    monkeypatch.setattr(save, 'TO_ORIGINALS', True)


@pytest.fixture(scope='module')
def made(tmp_path_factory):
    folder = tmp_path_factory.mktemp('save')
    return folder, rich(folder)


@pytest.fixture
def videos(made, tmp_path):
    folder = tmp_path / 'Videos'
    folder.mkdir()
    for path in made[1].values():
        shutil.copy2(path, folder)
    return folder


@pytest.fixture
def bin_(tmp_path):
    return Bin(tmp_path / 'Bin')


def work_left(guard) -> list[str]:
    return [str(path) for path in guard.root.rglob('.videomultitool-*') if path.is_dir()]


def untouched(videos, before, guard):
    """The folder is as it was, with nothing beside the videos, and no temporary folder is left."""
    assert snapshot(videos) == before and not work_left(guard)


def test_originals_are_out_of_reach_until_the_proof_is_reviewed(videos, guard, bin_, monkeypatch):
    """Change this test together with the switch, and only after that review."""
    before = snapshot(videos)
    assert AS_SHIPPED is False
    monkeypatch.setattr(save, 'TO_ORIGINALS', AS_SHIPPED)
    with pytest.raises(FileProblem, match='cannot change originals yet'):
        save.to_original(videos / 'rich.mkv', NEW, guard, 'Library', trash=bin_)
    assert snapshot(videos) == before and not bin_.calls and guard.changes() == []


# ----- a copy -----

@pytest.mark.parametrize('kind', KINDS)
def test_a_copy_has_the_details_and_the_original_is_only_read(videos, guard, made, kind):
    source, before = videos / f'rich.{kind}', snapshot(videos)
    changes = changes_for(source, picture(made[0], 'other.png', 'blue'))
    told = []
    saved = save.to_copy(source, changes, guard, 'Library', moved=told.append)
    assert saved.path.parent == guard.root / 'Library' and saved.path.name == source.name and not saved.rebuilt
    assert tags.read(saved.path) == saved.details and saved.details.title == changes['title']
    assert told == sorted(told) and told[-1] == 1.0 and guard.is_own(saved.path)
    again = save.to_copy(source, {'title': 'x'}, guard, 'Library')
    assert again.path.name == f'rich (1).{kind}'
    untouched(videos, before, guard)


@pytest.mark.parametrize('name, options, source', [
    ('fragments.mp4', ['-movflags', 'frag_keyframe+empty_moov'], 'rich.mov'),
    ('live.webm', ['-live', '1', '-f', 'webm'], 'rich.webm')])
def test_a_file_built_in_an_unusual_way_gets_a_copy_put_together_anew(videos, guard, bin_, tmp_path, name, options, source):
    odd = tmp_path / 'Odd' / name
    odd.parent.mkdir()
    ffmpeg('-i', videos / source, '-map', '0:v', '-map', '0:a', '-c', 'copy', *options, odd)
    before = snapshot(odd.parent)
    with pytest.raises(proof.Unproven, match='Save a copy'):
        save.to_original(odd, NEW, guard, 'Library', trash=bin_)
    assert not bin_.calls
    saved = save.to_copy(odd, NEW, guard, 'Library')
    assert saved.rebuilt and saved.details.title == 'New title'
    assert list(media.stream_hashes(saved.path).values()) == list(media.stream_hashes(odd).values())
    untouched(odd.parent, before, guard)


@pytest.mark.parametrize('kind', KINDS)
def test_the_longest_title_there_can_be_fits_into_a_copy_of_every_kind(guard, tmp_path, kind):
    """MKV and AVI have little empty room for details: put together anew they get more. And that says how far it is."""
    source, title, shares = make_clip(tmp_path / f'plain.{kind}'), '🌊' * 1000, []
    saved = save.to_copy(source, tags.checked({'title': title}), guard, 'Library', moved=shares.append)
    assert tags.read(saved.path).title == title == media.read(saved.path).tags.get('title', title)
    assert saved.rebuilt == (kind in ('mkv', 'webm', 'avi')) and shares == sorted(shares) and shares[-1] == 1.0


@pytest.mark.parametrize('kind, codec', [('mkv', ['-c:v', 'libx264', '-preset', 'ultrafast']),
                                         ('webm', ['-c:v', 'libvpx', '-deadline', 'realtime', '-cpu-used', '8'])])
@pytest.mark.parametrize('hours, key_every', [(3, 2), (3, 1)])          # 1: every picture is a key frame
def test_a_long_recording_written_live_gets_a_copy(guard, tmp_path, kind, codec, hours, key_every):
    """It has to be put together anew, and its index alone is far larger than the empty room at the front of a file."""
    source = tmp_path / f'long.{kind}'
    ffmpeg('-f', 'lavfi', '-i', f'color=gray:s=64x36:r=1:d={hours * 3600}', *codec, '-g', key_every, '-live', '1', source)
    for title in ('Trip', '\U0001F30A' * 1000):
        saved = save.to_copy(source, tags.checked({'title': title}), guard, 'Library')
        assert saved.rebuilt and tags.read(saved.path).title == title
        assert abs(media.read(saved.path).seconds - hours * 3600) < 2


def test_a_kind_of_file_without_details_says_what_to_do(videos, guard, tmp_path):
    stream = tmp_path / 'a.ts'
    ffmpeg('-i', videos / 'rich.mov', '-map', '0:v', '-c', 'copy', stream)
    for way in (save.to_copy, save.to_original):
        with pytest.raises(tags.CannotHold, match='Convert it to MP4 or MKV'):
            way(stream, NEW, guard, 'Library')
    assert 'Convert it' in save.why_not(stream)


# ----- the original -----

@pytest.mark.parametrize('kind', [*KINDS, 'fast'])
def test_the_original_gets_the_details_and_the_old_version_comes_back(videos, guard, bin_, made, kind):
    source = videos / made[1][kind].name
    old, before = source.read_bytes(), snapshot(videos)
    old_time, hashes = os.stat(source).st_mtime_ns, media.stream_hashes(source)
    told = []
    saved = save.to_original(source, changes_for(source), guard, 'Library', trash=bin_, moved=told.append)
    assert saved.path == safety.resolve(source) and tags.read(source).title == saved.details.title
    assert media.stream_hashes(source) == hashes and told == sorted(told) and told[-1] == 1.0
    assert saved.replaced.in_recycle_bin and saved.replaced.old_version.read_bytes() == old
    assert not work_left(guard) and sorted(snapshot(videos)) == sorted(before)
    change = save.change_of(guard, source)
    save.put_back(change, guard, trash=bin_)
    assert source.read_bytes() == old and os.stat(source).st_mtime_ns == old_time
    assert snapshot(videos) == before and save.change_of(guard, source) is None


def test_names_with_odd_characters_and_a_very_long_one(videos, guard, bin_):
    for name in ("Ñandú – 100% [x264] 'a' & b, #1 你好 🎬.mp4", 'x' * 120 + '.mp4', '  two  spaces .mp4', '-dash.mp4', '%d.mp4'):
        source = videos / name
        shutil.copy(videos / 'rich.mp4', source)
        old = source.read_bytes()
        save.to_original(source, NEW, guard, 'Library', trash=bin_)
        assert tags.read(source).title == 'New title'
        save.put_back(save.change_of(guard, source), guard, trash=bin_)
        assert source.read_bytes() == old
        assert save.to_copy(source, NEW, guard, 'Library').path.name == safety.safe_filename(name)


def test_an_old_version_that_never_reached_the_bin_is_kept_and_comes_back(videos, guard, tmp_path):
    source = videos / 'rich.mkv'
    old = source.read_bytes()
    saved = save.to_original(source, NEW, guard, 'Library', trash=Bin(tmp_path / 'gone', 'delete'))
    assert not saved.replaced.in_recycle_bin and saved.replaced.old_version.read_bytes() == old
    kept = saved.replaced.old_version
    save.put_back(save.change_of(guard, source), guard, trash=Bin(tmp_path / 'gone', 'delete'))
    assert source.read_bytes() == old and not kept.exists()        # the spare copy is no longer needed


def test_a_file_the_app_made_stays_on_its_list(videos, guard, bin_):
    copy = save.to_copy(videos / 'rich.mp4', NEW, guard, 'Library').path
    save.to_original(copy, {'title': 'Again'}, guard, 'Library', trash=bin_)
    assert guard.is_own(copy) and guard.unchanged_since_recorded(copy)


# ----- refusals: nothing may change -----

def test_what_the_proof_does_not_accept_is_never_saved(videos, guard, bin_, monkeypatch):
    """The writer makes a mistake: one byte of the picture. Neither a copy nor the original gets it."""
    real = tags.write

    def wrong(source, target, changes, **options):
        real(source, target, changes, **options)
        data = bytearray(Path(target).read_bytes())
        data[len(data) // 2] ^= 1
        Path(target).write_bytes(data)
    monkeypatch.setattr(save, 'write', wrong)
    before = snapshot(videos)
    for kind in KINDS:
        with pytest.raises(proof.Unproven):
            save.to_original(videos / f'rich.{kind}', NEW, guard, 'Library', trash=bin_)
    with pytest.raises(media.MediaError, match='not kept'):
        save.to_copy(videos / 'rich.mp4', NEW, guard, 'Library')
    assert not bin_.calls and not list((guard.root / 'Library').iterdir())
    untouched(videos, before, guard)


def test_details_that_cannot_be_read_back_are_not_saved(videos, guard, bin_, monkeypatch):
    real, before = tags.write, snapshot(videos)
    monkeypatch.setattr(save, 'write', lambda a, b, changes, **o: real(a, b, {**changes, 'title': 'Something else'}, **o))
    with pytest.raises(save.NotAsAsked):
        save.to_original(videos / 'rich.mp4', NEW, guard, 'Library', trash=bin_)
    assert not bin_.calls
    untouched(videos, before, guard)


def test_only_the_proven_bytes_may_take_the_place(videos, guard, bin_, monkeypatch):
    """Something changes the finished file between the proof and the swap."""
    real, before = proof.prove, snapshot(videos)

    def then_changed(old, new, *args, **options):
        found = real(old, new, *args, **options)
        monkeypatch.setattr(save, '_read_back', lambda path, *rest: path.write_bytes(path.read_bytes() + b'x') and None)
        return found
    monkeypatch.setattr(proof, 'prove', then_changed)
    with pytest.raises(FileProblem):
        save.to_original(videos / 'rich.mp4', NEW, guard, 'Library', trash=bin_)
    assert not bin_.calls
    untouched(videos, before, guard)


def test_an_original_that_changes_while_it_is_worked_on_is_left_alone(videos, guard, bin_, monkeypatch):
    source, real = videos / 'rich.mp4', proof.prove

    def meanwhile(*args, **options):
        found = real(*args, **options)
        source.write_bytes(source.read_bytes() + bytes(8))
        return found
    monkeypatch.setattr(proof, 'prove', meanwhile)
    with pytest.raises(FileProblem, match='changed by another program'):
        save.to_original(source, NEW, guard, 'Library', trash=bin_)
    assert not bin_.calls and tags.read(source).title == 'Old title' and not work_left(guard)


def test_a_read_only_original_is_refused_before_any_work(videos, guard, bin_, monkeypatch):
    source, before = videos / 'rich.mp4', snapshot(videos)
    monkeypatch.setattr(save, '_make', lambda *a: pytest.fail('worked on it'))
    os.chmod(source, stat.S_IREAD)
    try:
        assert 'read-only' in save.why_not(source)
        with pytest.raises(FileProblem, match='read-only'):
            save.to_original(source, NEW, guard, 'Library', trash=bin_)
    finally:
        os.chmod(source, stat.S_IREAD | stat.S_IWRITE)
    assert not bin_.calls
    untouched(videos, before, guard)


@pytest.mark.skipif(os.name != 'nt', reason='only Windows keeps other programs away from an open file')
def test_an_original_that_is_open_elsewhere_is_refused(videos, guard, tmp_path):
    source, before = videos / 'rich.mp4', snapshot(videos)
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                   wintypes.DWORD, wintypes.HANDLE]
    held = kernel.CreateFileW(str(source), 0x80000000, 1, None, 3, 0, None)     # read; others may read; not write or delete
    try:
        assert 'open in another program' in save.why_not(source)
        with pytest.raises(FileProblem, match='open in another program'):
            save.to_original(source, NEW, guard, 'Library', trash=Bin(tmp_path / 'B'))
    finally:
        kernel.CloseHandle(wintypes.HANDLE(held))
    with open(source, 'rb'):                            # a player: others may even write, but nobody can move the file
        with pytest.raises(FileProblem, match='Recycle Bin'):
            save.to_original(source, NEW, guard, 'Library')
    untouched(videos, before, guard)


@pytest.mark.parametrize('mode', ['refuse', 'raise'])
def test_when_the_bin_refuses_nothing_changes(videos, guard, tmp_path, mode):
    before = snapshot(videos)
    with pytest.raises(FileProblem):
        save.to_original(videos / 'rich.mkv', NEW, guard, 'Library', trash=Bin(tmp_path / 'B', mode))
    assert not list((guard.root / safety.ORIGINALS).iterdir())
    untouched(videos, before, guard)


def test_too_little_room_is_said_before_any_work(videos, guard, bin_, monkeypatch):
    before = snapshot(videos)
    monkeypatch.setattr(save.shutil, 'disk_usage', lambda place: shutil._ntuple_diskusage(10**9, 10**9, 60_000_000))
    monkeypatch.setattr(save.os, 'stat', lambda path, real=os.stat, **o: _Big(real(path, **o)) if str(path).endswith('.mp4') else real(path, **o))
    with pytest.raises(FileProblem, match='free space'):
        save.to_original(videos / 'rich.mp4', NEW, guard, 'Library', trash=bin_)
    monkeypatch.undo()
    assert not bin_.calls
    untouched(videos, before, guard)


class _Big:
    """A file that says it has 5 GB."""

    def __init__(self, real):
        self._real, self.st_size = real, 5_000_000_000

    def __getattr__(self, name):
        return getattr(self._real, name)


@pytest.mark.parametrize('moment', range(12))
def test_a_full_drive_at_any_moment_leaves_the_original(videos, guard, bin_, monkeypatch, moment):
    """The n-th time something is written for good, the drive is full."""
    before, count, real = snapshot(videos), [0], os.fsync

    def full(handle):
        count[0] += 1
        if count[0] == moment + 1:
            raise OSError(28, 'No space left on device', 'x')
        return real(handle)
    monkeypatch.setattr(os, 'fsync', full)
    source = videos / 'rich.mp4'
    try:
        saved = save.to_original(source, NEW, guard, 'Library', trash=bin_)
    except FileProblem as error:
        assert 'full' in str(error)
        assert not bin_.calls or source.read_bytes()
        monkeypatch.undo()
        untouched(videos, before, guard)
    except OSError:
        pytest.fail('not in plain words')
    else:                                               # after the swap a list that cannot be written is no failure
        assert tags.read(source).title == 'New title'
        assert safety.file_sha256(saved.replaced.old_version) == before['rich.mp4']


def test_cancel_at_any_moment_leaves_the_original_or_a_finished_save(videos, guard, bin_):
    source, before = videos / 'rich.mp4', snapshot(videos)
    for share in (0.0, 0.05, 0.1, 0.3, 0.4, 0.6, 0.65, 0.7, 0.8, 0.9):
        token = CancelToken()
        with pytest.raises(Cancelled):
            save.to_original(source, NEW, guard, 'Library', trash=bin_, cancel=token,
                             moved=lambda now, limit=share: now >= limit and token.cancel())
        assert not bin_.calls
        untouched(videos, before, guard)


# ----- crashes: the program ends without any clean-up -----

CRASH = '''
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[4])
from core import safety, proof, media, tags
from core.tags import save
out, video, point = sys.argv[1:4]
video = Path(video)

def stop(*args, **options):
    os._exit(9)

def after(where, name):
    real = getattr(where, name)
    def wrapped(*args, **options):
        found = real(*args, **options)
        stop()
        return found
    setattr(where, name, wrapped)

def trash(path):
    where = path.parent.parent / ('bin-' + path.name)
    os.replace(path, where)
    if point == 'in the bin':
        stop()
    return where

Guard = safety.OutputGuard
spots = {'stamped': (Guard, 'stamp_original'), 'written': (save, 'write'), 'proven': (proof, 'prove'),
         'read back': (save, '_read_back'), 'backup made': (Guard, '_publish_backup'), 'beside it': (Guard, '_stage_beside'),
         'in its place': (safety, '_move_into_place'), 'backup dropped': (Guard, '_drop_backup'), 'done': (Guard, 'replace_original')}
if point == 'half written':
    from core.tags import pieces
    real = pieces.os.fsync
    pieces.os.fsync = stop
elif point in spots:
    after(*spots[point])
save.TO_ORIGINALS = True
save.to_original(video, {'title': 'New title', 'year': '2020'}, Guard(out), 'Library', trash=trash)
'''


@pytest.mark.parametrize('point', ['stamped', 'half written', 'written', 'proven', 'read back', 'backup made', 'beside it', 'in the bin',
                                   'in its place', 'backup dropped', 'done'])
def test_a_crash_at_any_step_leaves_one_good_file(videos, tmp_path, point):
    source = videos / 'rich.mkv'
    old, new = source.read_bytes(), tags.write(source, tmp_path / 'expected.mkv', tags.checked(NEW)).read_bytes()
    ended = hidden.run([sys.executable, '-c', CRASH, str(tmp_path / 'Out'), str(source), point, str(ROOT)], capture_output=True,
                       timeout=120, cwd=ROOT)
    assert ended.returncode == 9, ended.stderr.decode('utf-8', 'replace')
    guard = safety.OutputGuard(tmp_path / 'Out')
    kept = [source, videos.parent / 'bin-rich.mkv', *(guard.root / safety.ORIGINALS).glob('*.mkv')]
    whole = [path.read_bytes() for path in kept if path.exists()]
    assert old in whole                                                     # the old version is always somewhere, whole
    if point == 'in the bin':                                               # the one moment without a file in its place
        assert not source.exists()
        [lost] = guard.lost_originals()                                     # the next start tells the user, and where both are
        assert Path(lost['new_version']).read_bytes() == new and Path(lost['backup']).read_bytes() == old
    else:
        assert source.read_bytes() == (new if point in ('in its place', 'backup dropped', 'done') else old)
    import time
    guard.sweep_workspaces(now=time.time() + 2 * safety.STALE_AFTER)        # a day later: nothing of the app's is left about
    assert not work_left(guard)
    if source.exists():
        assert not [path for path in videos.iterdir() if path.name.startswith('.')]
        if point == 'backup dropped':       # it stopped before it could note where in the bin the old version went
            assert save.change_of(guard, source) is None
        elif source.read_bytes() == new:
            save.put_back(save.change_of(guard, source), guard, trash=Bin(tmp_path / 'Bin2'))
            assert source.read_bytes() == old


# ----- the way back, refused -----

def test_an_old_version_is_not_put_over_a_newer_change(videos, guard, bin_):
    source = videos / 'rich.mp4'
    save.to_original(source, NEW, guard, 'Library', trash=bin_)
    change = save.change_of(guard, source)
    source.write_bytes(source.read_bytes() + bytes(8))
    now = source.read_bytes()
    with pytest.raises(FileProblem, match='changed again'):
        save.put_back(change, guard, trash=bin_)
    assert source.read_bytes() == now


def test_an_emptied_bin_or_a_changed_old_version_is_said(videos, guard, bin_):
    source = videos / 'rich.mp4'
    saved = save.to_original(source, NEW, guard, 'Library', trash=bin_)
    change, now = save.change_of(guard, source), source.read_bytes()
    saved.replaced.old_version.write_bytes(b'something else')
    with pytest.raises(FileProblem, match='not there any more'):
        save.put_back(change, guard, trash=bin_)
    saved.replaced.old_version.unlink()
    assert save.change_of(guard, source) is None
    with pytest.raises(FileProblem, match='not there any more'):
        save.put_back(change, guard, trash=bin_)
    assert source.read_bytes() == now


@pytest.mark.skipif(os.name != 'nt', reason='only Windows keeps an open file from being moved')
def test_a_file_that_is_open_for_a_moment_is_waited_for(videos, guard, bin_, monkeypatch):
    """A virus scanner, or a picture of the file being made elsewhere in the app."""
    source, looks = videos / 'rich.mp4', []
    reader = open(source, 'rb')
    real = save._held_open

    def look(path):
        looks.append(real(path))
        if len(looks) == 3:
            reader.close()
        return looks[-1]
    monkeypatch.setattr(save, '_held_open', look)
    saved = save.to_original(source, NEW, guard, 'Library', trash=bin_)
    assert looks[:3] == [True] * 3 and not looks[-1] and tags.read(saved.path).title == 'New title'
