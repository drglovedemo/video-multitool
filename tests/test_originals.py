"""Changing the user's own files on request: OutputGuard.copy_original_in / replace_original / publish_beside.

The rule these tests hold: whatever goes wrong, the original is either unchanged or its old version is safe (in the
Recycle Bin, or in the output folder's Originals backup), and no hidden half-file is left next to it."""
import json
import os
import stat
import sys
import time
from contextlib import ExitStack
from pathlib import Path

import pytest

from core import safety
from core.errors import Cancelled, FileProblem, UnsafePath
from core.safety import OutputGuard


class Bin:
    """A stand-in Recycle Bin: moves the file into a folder and says where (or refuses / deletes, as told)."""

    def __init__(self, folder, mode='ok'):
        self.folder, self.mode, self.calls = folder, mode, []
        folder.mkdir(exist_ok=True)

    def __call__(self, path):
        self.calls.append(path)
        if self.mode == 'refuse':
            return None
        if self.mode == 'raise':
            raise RuntimeError('no')
        if self.mode == 'delete':           # a drive whose "Recycle Bin" deletes for good
            os.remove(path)
            return None
        where = self.folder / f'{len(self.calls)}-{path.name}'
        os.replace(path, where)
        return where


@pytest.fixture
def setup(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    videos = tmp_path / 'Videos'
    videos.mkdir()
    video = videos / 'video.mkv'
    video.write_bytes(b'old version')
    return guard, video, Bin(tmp_path / 'Bin')


def edit(guard, video, new=b'new version'):
    """What a tool does: copy in, change the copy, hand it back."""
    workspace_cm = ExitStack()                      # the caller's ``with`` closes the workspace
    workspace = workspace_cm.enter_context(guard.workspace('Convert'))
    temp, stamp = guard.copy_original_in(video, workspace)
    assert temp.read_bytes() == video.read_bytes()
    temp.write_bytes(new)
    return workspace_cm, temp, stamp


def leftovers(folder):
    return sorted(p.name for p in folder.iterdir() if p.name.startswith(safety.WORKSPACE_PREFIX))


def test_the_new_version_takes_the_originals_place_and_the_old_one_goes_to_the_bin(setup):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    with cm:
        done = guard.replace_original(temp, stamp, kind='convert', trash=bin_)
    assert video.read_bytes() == b'new version'
    assert done.in_recycle_bin and done.old_version.read_bytes() == b'old version'
    assert done.path == safety.resolve(video)
    assert leftovers(video.parent) == [] and sorted(p.name for p in video.parent.iterdir()) == ['video.mkv']
    [entry] = guard.changes()
    assert entry['kind'] == 'convert' and entry['path'] == str(safety.resolve(video)) and entry['in_recycle_bin'] is True
    assert entry['sha256_before'] == stamp.sha256 and entry['sha256_after'] == safety.file_sha256(video)
    assert not (guard.root / safety.ORIGINALS).exists() or not any((guard.root / safety.ORIGINALS).iterdir())


def test_an_original_changed_by_another_program_is_not_replaced(setup):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    video.write_bytes(b'someone else edited this')
    with cm, pytest.raises(FileProblem, match='changed by another program'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert video.read_bytes() == b'someone else edited this' and bin_.calls == [] and leftovers(video.parent) == []


def test_a_change_that_keeps_size_and_time_is_still_caught(setup):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    video.write_bytes(b'OLD VERSION')                # same length
    os.utime(video, ns=(stamp.mtime_ns, stamp.mtime_ns))
    with cm, pytest.raises(FileProblem, match='changed by another program'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert video.read_bytes() == b'OLD VERSION' and bin_.calls == []


@pytest.mark.parametrize('mode', ['refuse', 'raise'])
def test_when_the_bin_refuses_nothing_changes(setup, mode):
    guard, video, bin_ = setup
    bin_.mode = mode
    cm, temp, stamp = edit(guard, video)
    with cm, pytest.raises(FileProblem, match='Recycle Bin'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert video.read_bytes() == b'old version' and leftovers(video.parent) == [] and guard.changes() == []


def test_when_the_bin_deletes_for_good_the_old_version_is_kept_in_the_output_folder(setup):
    guard, video, bin_ = setup
    bin_.mode = 'delete'
    cm, temp, stamp = edit(guard, video)
    with cm:
        done = guard.replace_original(temp, stamp, trash=bin_)
    assert video.read_bytes() == b'new version'
    assert not done.in_recycle_bin
    assert done.old_version.parent == guard.root / safety.ORIGINALS and done.old_version.read_bytes() == b'old version'
    assert guard.is_own(done.old_version)
    assert guard.changes()[0]['in_recycle_bin'] is False


def test_when_the_last_rename_fails_the_old_version_is_put_back(setup, monkeypatch):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    real = safety._move_into_place

    def failing(src, dst):
        if os.path.basename(str(src)).startswith(safety.WORKSPACE_PREFIX) and str(dst) == str(safety.resolve(video)):
            raise PermissionError(13, 'denied', str(dst))
        return real(src, dst)

    monkeypatch.setattr(safety, '_move_into_place', failing)
    with cm, pytest.raises(FileProblem, match='old version was put back'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert video.read_bytes() == b'old version' and leftovers(video.parent) == [] and guard.changes() == []


def test_put_back_uses_the_backup_copy_when_the_bin_copy_is_gone(setup, monkeypatch, tmp_path):
    guard, video, bin_ = setup
    bin_.mode = 'delete'
    cm, temp, stamp = edit(guard, video)
    real = safety._move_into_place

    def failing(src, dst):
        if Path(src).parent == video.parent:        # only the swap fails, not the app's own list
            raise PermissionError(13, 'denied', str(dst))
        return real(src, dst)

    monkeypatch.setattr(safety, '_move_into_place', failing)
    with cm, pytest.raises(FileProblem, match='old version was put back'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert video.read_bytes() == b'old version' and leftovers(video.parent) == []
    assert guard.changes() == [] and not any((guard.root / safety.ORIGINALS).glob('*.mkv'))


def test_a_read_only_original_is_not_touched(setup):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    os.chmod(video, stat.S_IREAD)
    try:
        with cm, pytest.raises(FileProblem, match='read-only'):
            guard.replace_original(temp, stamp, trash=bin_)
        assert video.read_bytes() == b'old version' and bin_.calls == []
    finally:
        os.chmod(video, stat.S_IREAD | stat.S_IWRITE)


def test_cancel_before_the_swap_leaves_the_original(setup):
    guard, video, bin_ = setup

    class Token:
        cancelled = False
    token = Token()
    cm, temp, stamp = edit(guard, video)
    token.cancelled = True
    with cm, pytest.raises(Cancelled):
        guard.replace_original(temp, stamp, trash=bin_, cancel=token)
    assert video.read_bytes() == b'old version' and bin_.calls == [] and leftovers(video.parent) == []


def test_the_edited_copy_must_come_from_the_output_folder(setup, tmp_path):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    outside = tmp_path / 'outside.mkv'
    outside.write_bytes(b'x')
    with cm, pytest.raises(UnsafePath):
        guard.replace_original(outside, stamp, trash=bin_)
    assert video.read_bytes() == b'old version'


def test_the_apps_own_lists_and_temp_folders_are_never_originals(setup):
    guard, video, bin_ = setup
    guard.folder('Convert')
    (guard.root / safety.MANIFEST).write_text('{}', 'utf-8')
    with guard.workspace('Convert') as workspace:
        inner = workspace / 'x.mkv'
        inner.write_bytes(b'x')
        for bad in (guard.root / safety.MANIFEST, inner):
            with pytest.raises(UnsafePath):
                guard.copy_original_in(bad, workspace)
    with guard.workspace('Convert') as workspace, pytest.raises(FileProblem, match='no longer there'):
        guard.copy_original_in(video.parent / 'missing.mkv', workspace)


def test_publish_beside_puts_a_new_file_next_to_the_original_and_never_replaces(setup):
    guard, video, _ = setup
    (video.parent / 'video.mp4').write_bytes(b'already here')
    with guard.workspace('Convert') as workspace:
        temp = workspace / 'video.mp4'
        temp.write_bytes(b'converted')
        first = guard.publish_beside(temp, video, 'video.mp4', kind='convert')
        second = guard.publish_beside(temp, video, 'video.mp4', kind='convert')
    assert first.name == 'video (1).mp4' and second.name == 'video (2).mp4'
    assert first.read_bytes() == b'converted' and (video.parent / 'video.mp4').read_bytes() == b'already here'
    assert video.read_bytes() == b'old version'
    assert sorted(e['path'] for e in guard.changes()) == sorted([str(first), str(second)])
    assert not guard.is_own(first)                  # outside the output folder: not in the manifest


def test_publish_beside_inside_the_output_folder_is_listed_as_the_apps(setup):
    guard, _, _ = setup
    folder = guard.folder('Convert')
    source = folder / 'a.webm'
    source.write_bytes(b'wav')
    with guard.workspace('Convert') as workspace:
        temp = workspace / 'a.mp4'
        temp.write_bytes(b'mp3')
        target = guard.publish_beside(temp, source, 'a.mp4', kind='convert')
    assert target == folder / 'a.mp4' and guard.is_own(target)


def test_the_change_list_skips_damaged_lines(setup):
    guard, _, _ = setup
    guard.root.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps({'time': '2026-01-01T00:00:00', 'path': 'a'}), 'not json', '[1, 2]',
             json.dumps({'time': '2026-02-01T00:00:00', 'path': 'b'})]
    (guard.root / safety.CHANGES_LOG).write_bytes(('\n'.join(lines) + '\n').encode('utf-8'))
    assert [e['path'] for e in guard.changes()] == ['b', 'a']
    assert OutputGuard(guard.root / 'empty').changes() == []


def test_copy_in_refuses_a_file_that_changes_while_it_is_copied(setup, monkeypatch):
    guard, video, _ = setup
    real = safety.shutil.copystat

    def another_program_writes(src, dst, **kwargs):     # runs right after the bytes were read
        real(src, dst, **kwargs)
        video.write_bytes(b'changed meanwhile, longer')

    monkeypatch.setattr(safety.shutil, 'copystat', another_program_writes)
    with guard.workspace('Convert') as workspace, pytest.raises(FileProblem, match='changed by another program'):
        guard.copy_original_in(video, workspace)


@pytest.mark.skipif(not os.environ.get('CI'), reason="uses the real Recycle Bin: only on GitHub's test computers")
def test_the_real_recycle_bin(setup):
    guard, video, _ = setup
    cm, temp, stamp = edit(guard, video)
    with cm:
        done = guard.replace_original(temp, stamp, kind='convert')
    assert video.read_bytes() == b'new version'
    assert done.old_version.read_bytes() == b'old version'      # in the bin, or (no bin on this computer) in the backup
    if sys.platform == 'win32':
        assert done.in_recycle_bin                  # Windows' Recycle Bin can be read back: the backup copy is removed
        assert not any((guard.root / safety.ORIGINALS).glob('*.mkv'))


def test_when_even_the_put_back_fails_the_backup_stays_and_the_message_says_where(setup, monkeypatch):
    guard, video, bin_ = setup
    bin_.mode = 'delete'                            # no Recycle Bin copy to put back
    cm, temp, stamp = edit(guard, video)
    real = safety._move_into_place
    monkeypatch.setattr(safety, '_move_into_place', lambda src, dst: (_ for _ in ()).throw(PermissionError(13, 'denied'))
                        if Path(src).parent == video.parent else real(src, dst))
    monkeypatch.setattr(safety, '_restore_copy', lambda *a: (_ for _ in ()).throw(PermissionError(13, 'denied')))
    with cm, pytest.raises(FileProblem, match='old version is safe at') as caught:
        guard.replace_original(temp, stamp, trash=bin_)
    [backup] = list((guard.root / safety.ORIGINALS).glob('*.mkv'))
    assert str(backup) in str(caught.value) and backup.read_bytes() == b'old version' and guard.is_own(backup)
    [entry] = guard.changes()                       # the unfinished change is listed, with where things are
    assert entry['step'] == 'started' and entry['backup'] == str(backup)
    # the new version stays too, so every start tells the user until the video is back
    [lost] = guard.lost_originals()
    assert leftovers(video.parent) == [Path(lost['new_version']).name] and lost['backup'] == str(backup)
    video.write_bytes(backup.read_bytes())
    assert guard.lost_originals() == []


def test_cancel_while_the_new_version_is_checked_leaves_no_hidden_file(setup, monkeypatch):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    real = safety.file_sha256

    def cancelling(path, cancel=None):
        if os.path.basename(str(path)).startswith(safety.WORKSPACE_PREFIX) and Path(path).parent == video.parent:
            raise Cancelled()
        return real(path, cancel)

    monkeypatch.setattr(safety, 'file_sha256', cancelling)
    with cm, pytest.raises(Cancelled):
        guard.replace_original(temp, stamp, trash=bin_)
    assert video.read_bytes() == b'old version' and leftovers(video.parent) == [] and bin_.calls == []
    assert not any((guard.root / safety.ORIGINALS).glob('*.mkv'))


def test_a_change_just_before_the_swap_is_caught(setup, monkeypatch):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    real = OutputGuard._stage_beside

    def then_someone_saves(self, *args):
        staged = real(self, *args)
        video.write_bytes(b'another save finished first')
        os.utime(video, ns=(stamp.mtime_ns + 10**9, stamp.mtime_ns + 10**9))
        return staged

    monkeypatch.setattr(OutputGuard, '_stage_beside', then_someone_saves)
    with cm, pytest.raises(FileProblem, match='changed by another program'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert video.read_bytes() == b'another save finished first' and bin_.calls == [] and leftovers(video.parent) == []
    assert guard.changes() == [] and not any((guard.root / safety.ORIGINALS).glob('*.mkv'))


def test_two_originals_with_one_name_can_share_a_workspace(setup, tmp_path):
    guard, video, _ = setup
    other = tmp_path / 'Other'
    other.mkdir()
    twin = other / 'video.mkv'
    twin.write_bytes(b'twin')
    with guard.workspace('Convert') as workspace:
        first, _ = guard.copy_original_in(video, workspace)
        second, stamp = guard.copy_original_in(twin, workspace)
    assert (first.name, second.name) == ('video.mkv', 'video (1).mkv') and stamp.path == safety.resolve(twin)


def test_a_file_that_appears_at_the_name_mid_swap_is_never_replaced(setup, monkeypatch):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    real = safety._move_into_place

    def sync_client_first(src, dst):        # e.g. OneDrive puts a file there just before the rename
        Path(dst).write_bytes(b'from the sync client')
        return real(src, dst)

    monkeypatch.setattr(safety, '_move_into_place', sync_client_first)
    with cm, pytest.raises(FileProblem, match='Another program put a new file') as caught:
        guard.replace_original(temp, stamp, trash=bin_)
    assert video.read_bytes() == b'from the sync client' and leftovers(video.parent) == []
    [backup] = list((guard.root / safety.ORIGINALS).glob('*.mkv'))
    assert backup.read_bytes() == b'old version' and str(backup) in str(caught.value)


def test_move_into_place_never_replaces(tmp_path):
    staged, target = tmp_path / 'staged', tmp_path / 'target'
    staged.write_bytes(b'new')
    target.write_bytes(b'someone else')
    with pytest.raises(FileExistsError):
        safety._move_into_place(staged, target)
    assert target.read_bytes() == b'someone else' and staged.exists()
    target.unlink()
    safety._move_into_place(staged, target)
    assert target.read_bytes() == b'new' and not staged.exists()


def test_an_earlier_unfinished_change_stays_listed_after_a_later_save_of_the_same_file(setup):
    guard, video, bin_ = setup
    guard.root.mkdir(parents=True, exist_ok=True)
    crashed = {'id': 'abc', 'time': '2026-01-01T00:00:00', 'step': 'started', 'path': str(safety.resolve(video))}
    (guard.root / safety.CHANGES_LOG).write_bytes((json.dumps(crashed) + '\n').encode())
    cm, temp, stamp = edit(guard, video)
    with cm:
        guard.replace_original(temp, stamp, trash=bin_)
    assert [e.get('step') for e in guard.changes()] == ['done', 'started']


# ---------- somebody else changes the file at the last moment ----------

def test_a_change_while_the_change_list_is_busy_is_caught(setup, monkeypatch):
    """Another copy of the app holds the list for a moment, and saves this very video meanwhile."""
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    real = OutputGuard._log_change

    def slow(self, entry):
        real(self, entry)
        if entry.get('step') == 'started':
            video.write_bytes(b'saved by the other copy')
    monkeypatch.setattr(OutputGuard, '_log_change', slow)
    with cm, pytest.raises(FileProblem, match='changed by another program'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert video.read_bytes() == b'saved by the other copy' and bin_.calls == [] and leftovers(video.parent) == []
    assert guard.changes() == [] and guard.lost_originals() == []


@pytest.mark.parametrize('can_go_back', [True, False])
def test_a_version_nobody_checked_comes_back_out_of_the_bin(setup, monkeypatch, can_go_back):
    """The other program saves after the last look, just before the file goes to the bin."""
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)

    def trash(path):
        path.write_bytes(b'saved by another program')
        if not can_go_back:
            monkeypatch.setattr(safety, '_move_into_place', lambda *a: (_ for _ in ()).throw(PermissionError(13, 'denied')))
        return bin_(path)
    with cm, pytest.raises(FileProblem, match='changed by another program' if can_go_back else 'old version is safe at') as caught:
        guard.replace_original(temp, stamp, trash=trash)
    if can_go_back:
        assert video.read_bytes() == b'saved by another program' and leftovers(video.parent) == []
        assert guard.changes() == [] and not any((guard.root / safety.ORIGINALS).glob('*.mkv'))
    else:
        where = bin_.folder / '1-video.mkv'
        assert where.read_bytes() == b'saved by another program' and str(where) in str(caught.value)
        assert len(guard.lost_originals()) == 1


def saved_unseen(bin_, stamp, content=b'OLD VERSION'):
    """Another program saves after the last look, with the same size and the same date ("keep the file's date")."""
    def trash(path):
        path.write_bytes(content)
        os.utime(path, ns=(stamp.mtime_ns, stamp.mtime_ns))
        return bin_(path)
    return trash


def test_a_version_with_the_same_size_and_date_comes_back_out_of_the_bin(setup):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    with cm, pytest.raises(FileProblem, match='changed by another program'):
        guard.replace_original(temp, stamp, trash=saved_unseen(bin_, stamp))
    assert video.read_bytes() == b'OLD VERSION' and leftovers(video.parent) == [] and not any(bin_.folder.iterdir())
    assert guard.changes() == [] and guard.lost_originals() == [] and not any((guard.root / safety.ORIGINALS).glob('*.mkv'))


@pytest.mark.parametrize('trouble', ['in use', 'saved again', 'bin refuses'])
def test_when_that_version_cannot_come_back_nothing_is_lost_and_it_is_said(setup, monkeypatch, trouble):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    real, moves = safety._move_into_place, []

    def move(source, target):
        moves.append(Path(source))
        if trouble == 'in use' and len(moves) == 2 or trouble == 'bin refuses' and len(moves) == 3:
            raise PermissionError(13, 'denied')
        if trouble == 'saved again' and len(moves) == 2:
            Path(source).write_bytes(b'and somebody saved once more')
        real(source, target)
    monkeypatch.setattr(safety, '_move_into_place', move)
    where = bin_.folder / '1-video.mkv'
    with cm, pytest.raises(FileProblem, match='old version is safe at') as caught:
        guard.replace_original(temp, stamp, trash=saved_unseen(bin_, stamp))
    assert str(where) in str(caught.value) and where.read_bytes() == b'OLD VERSION' and leftovers(video.parent) == []
    assert video.read_bytes() == (b'and somebody saved once more' if trouble == 'saved again' else b'new version')
    assert [path.read_bytes() for path in (guard.root / safety.ORIGINALS).glob('*.mkv')] == [b'old version']


def test_when_nothing_can_go_back_into_the_place_all_versions_are_there_and_the_next_start_says_so(setup, monkeypatch):
    """Also what a crash in the middle of swapping back would leave."""
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    real, moves = safety._move_into_place, []

    def move(source, target):
        moves.append(source)
        if len(moves) > 2:
            raise PermissionError(13, 'denied')
        real(source, target)
    monkeypatch.setattr(safety, '_move_into_place', move)
    with cm, pytest.raises(FileProblem, match='old version is safe at'):
        guard.replace_original(temp, stamp, trash=saved_unseen(bin_, stamp))
    [lost] = guard.lost_originals()
    assert not video.exists() and Path(lost['new_version']).read_bytes() == b'new version'
    assert Path(lost['backup']).read_bytes() == b'old version' and (bin_.folder / '1-video.mkv').read_bytes() == b'OLD VERSION'


def test_the_file_in_the_bin_is_read_only_after_the_new_version_is_in_place(setup, monkeypatch):
    """Reading a large file takes long, and until then the video would have no file in its folder."""
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    real, there = safety.file_sha256, []

    def reading(path, *args):
        if Path(path).parent == bin_.folder:
            there.append(video.exists() and video.read_bytes())
        return real(path, *args)
    monkeypatch.setattr(safety, 'file_sha256', reading)
    with cm:
        assert guard.replace_original(temp, stamp, trash=bin_).in_recycle_bin
    assert there == [b'new version']


@pytest.mark.parametrize('error, says', [(PermissionError(13, 'denied'), 'read-only'), (OSError(28, 'full'), 'full')])
def test_when_the_folder_takes_no_new_files_the_message_names_the_video(setup, monkeypatch, error, says):
    guard, video, bin_ = setup
    cm, temp, stamp = edit(guard, video)
    real = OutputGuard._exclusive_copy

    def copy(origin, target, cancel):
        if Path(target).parent == video.parent:
            error.filename = str(target)
            raise error
        real(origin, target, cancel)
    monkeypatch.setattr(OutputGuard, '_exclusive_copy', staticmethod(copy))
    with cm, pytest.raises(FileProblem) as caught:
        guard.replace_original(temp, stamp, trash=bin_)
    assert 'video.mkv' in str(caught.value)
    assert says in str(caught.value) and safety.WORKSPACE_PREFIX not in str(caught.value)
    assert video.read_bytes() == b'old version' and bin_.calls == [] and leftovers(video.parent) == []


def test_two_copies_of_the_app_take_turns(setup):
    guard, video, bin_ = setup
    other = OutputGuard(guard.root)                 # as in a second copy of the app
    cm, temp, stamp = edit(guard, video)
    with cm, other._swap_turn(), pytest.MonkeyPatch.context() as patch:
        patch.setattr(safety, 'SWAP_WAIT', 0.2)
        locked = []
        patch.setattr(safety, '_lock_file', lambda handle, real=safety._lock_file: locked.append(1) or real(handle))
        guard.replace_original(temp, stamp, trash=bin_)     # the other one hangs: on without it, the checks still hold
    assert len(locked) > 2 and video.read_bytes() == b'new version'


def own_file(guard, contents=b'v1'):
    with guard.workspace('Convert') as work:
        (work / 'x').write_bytes(contents)
        return guard.finalize(work / 'x', guard.folder('Convert'), 'own.mp4')


@pytest.mark.parametrize('listed', [False, True])
def test_the_apps_own_file_is_not_replaced_when_somebody_changed_it_meanwhile(tmp_path, listed):
    guard = OutputGuard(tmp_path / 'Out')
    own = own_file(guard)
    with guard.workspace('Convert') as work:
        temp, stamp = guard.copy_original_in(own, work)
        temp.write_bytes(b'v2')
        own.write_bytes(b'corrected elsewhere')
        if listed:                                  # by a second copy of the app, which also changed the list
            OutputGuard(guard.root).record(own)
        with pytest.raises(FileProblem, match='changed by another program'):
            guard.replace_own(temp, own, loaded=stamp.sha256)
        if not listed:
            with pytest.raises(FileProblem):
                guard.replace_own(temp, own)
    assert own.read_bytes() == b'corrected elsewhere'


def test_a_renamed_file_keeps_a_change_made_at_that_moment(tmp_path, monkeypatch):
    guard = OutputGuard(tmp_path / 'Out')
    own = own_file(guard)
    monkeypatch.setattr(safety.os, 'link', lambda *a: (_ for _ in ()).throw(OSError(1, 'no hard links')))
    real = OutputGuard._publish_unique

    def then_changed(self, *args):
        target = real(self, *args)
        own.write_bytes(b'corrected elsewhere')
        return target
    monkeypatch.setattr(OutputGuard, '_publish_unique', then_changed)
    guard.rename_own(own, 'new.mp4')
    assert own.read_bytes() == b'corrected elsewhere'


# ---------- a power cut ----------

def test_the_contents_are_on_the_drive_before_they_take_a_name(tmp_path, monkeypatch):
    guard = OutputGuard(tmp_path / 'Out')
    steps = []
    monkeypatch.setattr(safety, '_to_disk', lambda handle, real=safety._to_disk: steps.append(Path(handle.name).name) or real(handle))
    for name in ('replace', 'link'):
        monkeypatch.setattr(safety.os, name, lambda a, b, name=name, real=getattr(os, name): steps.append(name) or real(a, b))
    own = own_file(guard)
    assert steps[:2] == ['x', 'link']
    with guard.workspace('Convert') as work:
        (work / 'y').write_bytes(b'v2')
        os.chmod(work / 'y', stat.S_IREAD)          # copied from a read-only video
        steps.clear()
        try:
            guard.replace_own(work / 'y', own)
        finally:
            os.chmod(own, stat.S_IREAD | stat.S_IWRITE)
    assert steps[:2] == ['y', 'replace'] and own.read_bytes() == b'v2'


# ---------- a new file beside an original on another drive ----------
@pytest.fixture
def other_drive(setup, monkeypatch):
    """The video's folder is on another drive: no file gets there by a second name or a rename."""
    guard, video, _ = setup
    link, rename = os.link, os.rename

    def only_within(real):
        def act(source, target):
            if Path(source).parent != Path(target).parent:
                raise OSError(18, 'another drive')
            return real(source, target)
        return act
    monkeypatch.setattr(safety.os, 'link', only_within(link))
    monkeypatch.setattr(safety.os, 'rename', only_within(rename))
    return guard, video


def beside(guard, video, cancel=None):
    with guard.workspace('Convert') as workspace:
        (workspace / 'x').write_bytes(b'converted')
        return guard.publish_beside(workspace / 'x', video, 'video.mp4', kind='convert', cancel=cancel)


def test_on_another_drive_the_name_appears_only_when_the_file_is_whole(other_drive, monkeypatch):
    guard, video = other_drive
    (video.parent / 'video.mp4').write_bytes(b'already here')
    real, copied = OutputGuard._exclusive_copy, []

    def watched(temp, target, cancel):
        copied.append(Path(target).name)
        return real(temp, target, cancel)
    monkeypatch.setattr(OutputGuard, '_exclusive_copy', staticmethod(watched))
    made = beside(guard, video)
    assert made.name == 'video (1).mp4' and made.read_bytes() == b'converted'
    assert len(copied) == 1 and copied[0].startswith(safety.WORKSPACE_PREFIX)
    assert sorted(p.name for p in video.parent.iterdir()) == ['video (1).mp4', 'video.mkv', 'video.mp4']
    assert (video.parent / 'video.mp4').read_bytes() == b'already here' and video.read_bytes() == b'old version'
    assert [entry['path'] for entry in guard.changes()] == [str(made)]


@pytest.mark.parametrize('trouble', ['full', 'cancelled', 'damaged'])
def test_on_another_drive_nothing_is_left_when_the_copy_fails(other_drive, monkeypatch, trouble):
    guard, video = other_drive
    real = OutputGuard._exclusive_copy

    def copy(temp, target, cancel):
        real(temp, target, None)
        if trouble == 'damaged':
            Path(target).write_bytes(b'converteX')
            return
        Path(target).unlink()
        raise Cancelled() if trouble == 'cancelled' else OSError(28, 'full')
    monkeypatch.setattr(OutputGuard, '_exclusive_copy', staticmethod(copy))
    with pytest.raises(Cancelled if trouble == 'cancelled' else FileProblem):
        beside(guard, video)
    assert [p.name for p in video.parent.iterdir()] == ['video.mkv'] and video.read_bytes() == b'old version'
    assert guard.changes() == []


def test_a_hidden_copy_left_by_a_crash_on_another_drive_is_swept(other_drive, monkeypatch):
    guard, video = other_drive

    class PowerCut(BaseException):
        pass

    def cut(staged):
        raise PowerCut()
    monkeypatch.setattr(safety, '_remove_staged', cut)
    with pytest.raises(PowerCut):
        beside(guard, video)
    monkeypatch.undo()
    assert len(list(video.parent.glob(f'{safety.WORKSPACE_PREFIX}*'))) == 1
    guard.sweep_workspaces(max_age=0, now=time.time() + 5)
    assert sorted(p.name for p in video.parent.iterdir()) == ['video.mkv', 'video.mp4']
    assert video.read_bytes() == b'old version'


def test_a_read_only_original_gets_its_neighbour_and_stays_read_only(other_drive):
    guard, video = other_drive
    os.chmod(video, stat.S_IREAD)
    try:
        made = beside(guard, video)
        assert os.access(made, os.W_OK) and not os.access(video, os.W_OK)
        assert not list(video.parent.glob(f'{safety.WORKSPACE_PREFIX}*'))
    finally:
        os.chmod(video, stat.S_IREAD | stat.S_IWRITE)


def test_whether_a_folder_takes_files_is_known_before_the_work(setup, monkeypatch):
    guard, video, _ = setup
    guard.check_beside(video)
    assert [p.name for p in video.parent.iterdir()] == ['video.mkv']
    real = open

    def refuse(path, mode='r', *a, **k):
        if 'x' in mode:
            raise PermissionError(13, 'no', str(path))
        return real(path, mode, *a, **k)
    monkeypatch.setattr(safety, 'open', refuse, raising=False)
    with pytest.raises(FileProblem):
        guard.check_beside(video)


def test_room_is_looked_at_on_the_drive_it_is_needed_on(setup, monkeypatch):
    guard, video, _ = setup
    asked = []
    monkeypatch.setattr(safety.shutil, 'disk_usage', lambda place: asked.append(Path(place)) or
                        type('Usage', (), {'free': 10 if Path(place) == video.parent else 10**12})())
    guard.check_room(1000)
    with pytest.raises(FileProblem):
        guard.check_room(1000, video.parent)
    assert asked[-1] == video.parent != asked[0]
