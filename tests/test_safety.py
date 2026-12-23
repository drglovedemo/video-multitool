import os
import sys
import threading
from pathlib import Path

import pytest

from core import hidden, safety, texts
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


def no_links(monkeypatch):
    """A drive without hard links, as exFAT and some network drives are."""
    monkeypatch.setattr(safety.os, 'link', lambda *a: (_ for _ in ()).throw(OSError(1, 'no hard links')))


def test_on_a_drive_without_hard_links_nobody_sees_half_a_file(tmp_path, monkeypatch):
    no_links(monkeypatch)
    monkeypatch.setattr(OutputGuard, '_exclusive_copy', lambda *a: pytest.fail('written slowly under its real name'))
    guard = OutputGuard(tmp_path / 'Out')
    folder, made = guard.folder('Convert'), []
    for content in (b'one', b'two'):
        with guard.workspace('Convert') as work:
            (work / 'x').write_bytes(content)
            made.append(guard.finalize(work / 'x', folder, 'video.mp4'))
    assert [path.name for path in made] == ['video.mp4', 'video (1).mp4']
    assert [path.read_bytes() for path in made] == [b'one', b'two']
    renamed = guard.rename_own(made[0], 'other.mp4')
    assert renamed.read_bytes() == b'one' and not made[0].exists() and guard.is_own(renamed) and not guard.is_own(made[0])


def rights(path):
    shown = hidden.run(['icacls', str(path)], capture_output=True, text=True)
    return shown.stdout.replace(str(path), '').split()


@pytest.mark.skipif(os.name != 'nt', reason='Windows only: rights that come with the folder')
def test_a_result_has_the_rights_of_its_folder(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    beside = guard.folder('Convert') / 'normal.txt'
    beside.write_bytes(b'x')
    with guard.workspace('Convert') as work:
        (work / 'x').write_bytes(b'x')
        made = guard.finalize(work / 'x', guard.folder('Convert'), 'video.mp4')

    assert rights(made) == rights(beside)


@pytest.mark.skipif(os.name != 'nt', reason='Windows only: rights that come with the folder')
def test_a_new_file_beside_an_original_has_the_rights_of_that_folder(tmp_path):
    guard, shared = OutputGuard(tmp_path / 'Out'), tmp_path / 'shared'
    shared.mkdir()
    hidden.run(['icacls', str(shared), '/grant', '*S-1-1-0:(OI)(CI)R'], capture_output=True, check=True)     # everyone may read
    video = shared / 'video.mp4'
    video.write_bytes(b'original')
    before = rights(video)
    with guard.workspace('Convert') as work:
        (work / 'x').write_bytes(b'new')
        made = guard.publish_beside(work / 'x', video, 'video.mp4')
    assert made.parent == shared and made.read_bytes() == b'new' and video.read_bytes() == b'original'
    assert rights(made) == before == rights(video)


@pytest.mark.skipif(os.name != 'nt', reason='Windows only: whole paths have 259 characters at most')
def test_a_long_name_gives_way_to_a_deep_folder(tmp_path):
    guard = OutputGuard(tmp_path / ('deep ' * 8).strip())
    with guard.workspace('Convert') as work:
        (work / 'x').write_bytes(b'x')
        made = guard.finalize(work / 'x', guard.folder('Convert'), 'n' * 190 + '.mp4')
    assert len(str(made)) <= 253 and made.suffix == '.mp4' and made.exists()


def test_the_output_folder_is_never_inside_the_app(tmp_path, monkeypatch):
    app = tmp_path / 'Video Multitool'
    app.mkdir()
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, 'executable', str(app / 'Video Multitool.exe'))
    for inside in (app, app / 'Converted'):
        assert safety.check_output_folder(str(inside)) == (None, texts.FOLDER_IN_THE_APP)
    assert safety.check_output_folder(str(tmp_path / 'Video Multitool results'))[0] is not None


def test_the_window_learns_the_output_folder_without_asking_the_drive(isolated_settings, monkeypatch):
    monkeypatch.setattr(safety, 'resolve', lambda path: pytest.fail('a network drive that is off takes 20 seconds here'))
    isolated_settings.set('output_root', '//nas/videos')
    assert safety.output_folder() == Path('//nas/videos')


def test_the_window_opens_while_the_output_folders_drive_is_away(qtbot, isolated_settings, monkeypatch):
    from app.window import MainWindow
    asked = []
    real = safety.resolve
    monkeypatch.setattr(safety, 'resolve', lambda path: asked.append(threading.current_thread()) or real(path))
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.show_tool('settings')
    assert threading.main_thread() not in asked
