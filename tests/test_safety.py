import os
from pathlib import Path

import pytest

from core.errors import UnsafePath
from core.safety import OutputGuard, safe_filename


def test_safe_filename_keeps_valid_names():
    assert safe_filename('20_-_Patience_(feat._Playboi_Carti).mkv') == '20_-_Patience_(feat._Playboi_Carti).mkv'
    assert safe_filename('00602478302534_010_USUM72504292.mkv') == '00602478302534_010_USUM72504292.mkv'
    assert safe_filename('música 日本語.mov') == 'música 日本語.mov'


def test_safe_filename_fixes_invalid_names():
    assert safe_filename('a/b:c?.mp4') == 'a_b_c_.mp4'
    assert safe_filename('..') == 'file'
    assert safe_filename('CON.mp4') == '_CON.mp4'
    assert safe_filename('trailing. ') == 'trailing'


def test_rejects_paths_outside_root(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    for bad in (tmp_path / 'elsewhere.txt', tmp_path / 'Out' / '..' / 'x.txt', tmp_path / 'Out'):
        with pytest.raises(UnsafePath):
            guard.check(bad)
    assert guard.contains(tmp_path / 'Out' / 'Convert' / 'x.mp4')
    with pytest.raises(UnsafePath):
        guard.finalize(tmp_path / 'outside.tmp', guard.folder('Convert'), 'x.mp4')


def test_folder_names_cannot_escape(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    folder = guard.folder('..')
    assert folder.resolve().is_relative_to(guard.root)
    assert guard.folder('Downloads', 'Play/list:1').name == 'Play_list_1'


def test_finalize_never_overwrites_and_records(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    folder = guard.folder('Convert')
    outputs = []
    for content in (b'one', b'two', b'three'):
        with guard.workspace('Convert') as work:
            temp = work / 'x'
            temp.write_bytes(content)
            outputs.append(guard.finalize(temp, folder, 'video.mp4', source='C:/videos/video.mp4', kind='test'))
    assert [p.name for p in outputs] == ['video.mp4', 'video (1).mp4', 'video (2).mp4']
    assert [p.read_bytes() for p in outputs] == [b'one', b'two', b'three']
    assert all(guard.is_own(p) for p in outputs)
    assert len(guard.entries()) == 3
    # temporary workspaces are gone
    assert not [p for p in folder.iterdir() if p.name.startswith('.videomultitool-')]


def test_replace_own_only_for_own_files(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    folder = guard.folder('Convert')
    foreign = folder / 'foreign.mp4'
    foreign.write_bytes(b'not ours')
    with guard.workspace('Convert') as work:
        temp = work / 't'
        temp.write_bytes(b'new')
        with pytest.raises(UnsafePath):
            guard.replace_own(temp, foreign)
    assert foreign.read_bytes() == b'not ours'
    with guard.workspace('Convert') as work:
        temp = work / 't'
        temp.write_bytes(b'v1')
        own = guard.finalize(temp, folder, 'own.mp4')
    with guard.workspace('Convert') as work:
        temp = work / 't'
        temp.write_bytes(b'v2')
        assert guard.replace_own(temp, own) == own
    assert own.read_bytes() == b'v2'


def test_copy_in_reads_source_only(tmp_path):
    source = tmp_path / 'src.bin'
    source.write_bytes(b'data')
    before = os.stat(source).st_mtime_ns
    guard = OutputGuard(tmp_path / 'Out')
    with guard.workspace('Convert') as work:
        copy = guard.copy_in(source, work)
        assert copy.read_bytes() == b'data'
        with pytest.raises(UnsafePath):
            guard.copy_in(source, tmp_path)
    assert source.read_bytes() == b'data' and os.stat(source).st_mtime_ns == before


def test_rename_own(guard, tmp_path):
    folder = guard.folder('Artwork')
    with guard.workspace('Artwork') as temp:
        (temp / 'a.png').write_bytes(b'one')
        first = guard.finalize(temp / 'a.png', folder, 'Track.png')
        (temp / 'b.png').write_bytes(b'two')
        guard.finalize(temp / 'b.png', folder, 'Set.png')
    renamed = guard.rename_own(first, 'Set.png')
    assert renamed.name == 'Set (1).png' and renamed.read_bytes() == b'one'   # never replaces
    assert not first.exists() and guard.is_own(renamed) and not guard.is_own(first)
    stranger = folder / 'mine.png'
    stranger.write_bytes(b'user file')
    with pytest.raises(UnsafePath):
        guard.rename_own(stranger, 'x.png')
    assert stranger.exists()


@pytest.mark.skipif(os.name != 'nt', reason='Windows long-path form')
def test_long_path_form_is_still_inside(tmp_path, monkeypatch):
    """resolve() can return the long-path form while a folder is busy; the guard must not refuse it."""
    from core import safety
    guard = OutputGuard(tmp_path / 'Out')
    folder = guard.folder('Convert')
    real = Path.resolve

    def long_form(self, strict=False):
        return Path(safety.LONG_PREFIX + str(real(self, strict)))

    monkeypatch.setattr(Path, 'resolve', long_form)
    assert guard.check(folder / 'x.mp4') == folder / 'x.mp4'
    assert guard.contains(folder / 'x.mp4')
    with pytest.raises(UnsafePath):
        guard.check(tmp_path / 'elsewhere.mp4')
    assert str(safety.resolve(r'C:\x')).startswith('C:')


@pytest.mark.skipif(os.name != 'nt', reason='Windows long-path form')
def test_unc_long_path_form(monkeypatch):
    from core import safety
    monkeypatch.setattr(Path, 'resolve', lambda self, strict=False: Path(safety.LONG_PREFIX + 'UNC\\server\\share\\a'))
    assert str(safety.resolve('x')) == '\\\\server\\share\\a'
