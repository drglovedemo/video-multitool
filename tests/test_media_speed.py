"""Finding files in folders and reading them with few program starts."""
import os
import sys

import pytest

from conftest import ffmpeg, make_clip
from core import media


def test_stated_length_from_the_first_probe_matches_its_own_run(sources, tmp_path):
    raw = tmp_path / 'raw.aac'
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=3', '-c:a', 'aac', '-f', 'adts', raw)
    for path in (*sorted(sources.iterdir()), raw):
        probed = media.probe_source(path)
        assert probed.info == media.probe(path, chapters=True), path.name
        assert probed.stated_length(0) == media.stated_length(path, 0), path.name
    assert probed.length_guessed and probed.stated_length(0) is None        # raw AAC: only guessed from the bitrate


def test_a_probe_is_current_only_while_the_file_is_unchanged(tmp_path):
    path = make_clip(tmp_path / 'a.mp4', seconds=1)
    probed, clip = media.probe_source(path), media.read(path)
    assert probed.current(path) and clip.current()
    os.utime(path, ns=(probed.signature[1] + 5_000_000_000,) * 2)
    assert not probed.current(path) and not clip.current()
    path.unlink()
    assert not probed.current(path) and not clip.current()


def test_folder_files_matches_resolving_every_file(tmp_path):
    for rel in ('B/2.mp4', 'a/1.MP4', 'a/sub/3.mkv', 'a/._hidden.mp4', 'a/notes.txt', 'C d/é 4.webm'):
        (tmp_path / 'Clips' / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / 'Clips' / rel).write_bytes(b'x')
    folder, found = media.folder_files(tmp_path / 'Clips', media.VIDEO)
    expected = sorted((p for p in (tmp_path / 'Clips').rglob('*') if p.is_file() and not p.name.startswith('._')
                       and p.suffix.lower() in media.VIDEO), key=lambda p: str(p).casefold())
    assert folder == (tmp_path / 'Clips').resolve()
    assert found == [p.resolve() for p in expected]
    # The same file through a folder and by name counts once.
    files, _ = media.collect([tmp_path / 'Clips', tmp_path / 'Clips' / 'a' / '1.MP4'])
    assert len(files) == 4


def test_a_linked_file_is_resolved_to_its_target(tmp_path):
    (tmp_path / 'Clips').mkdir()
    target = tmp_path / 'real.mp4'
    target.write_bytes(b'x')
    try:
        os.symlink(target, tmp_path / 'Clips' / 'link.mp4')
    except (OSError, NotImplementedError):
        pytest.skip('this account may not make links' if sys.platform == 'win32' else 'no links here')
    files, _ = media.collect([tmp_path / 'Clips', target])
    assert files == [target.resolve()]          # found once, under its real path


@pytest.mark.skipif(sys.platform != 'win32', reason='junctions are a Windows thing')
def test_a_junction_is_followed_to_its_real_folder(tmp_path):
    """Files reached through a junction get their real path, so adding both counts each file once."""
    import subprocess
    real = tmp_path / 'Real'
    real.mkdir()
    (real / 'x.mp4').write_bytes(b'x')
    (tmp_path / 'Top').mkdir()
    (tmp_path / 'Top' / 'y.mp4').write_bytes(b'x')

    def junction(link, target):
        return subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(target)], capture_output=True,
                              creationflags=subprocess.CREATE_NO_WINDOW).returncode == 0
    if not junction(tmp_path / 'Top' / 'J', real):
        pytest.skip('could not make a junction here')
    assert junction(real / 'Back', tmp_path / 'Top')
    files, _ = media.collect([tmp_path / 'Top', real])
    assert sorted(files) == sorted([(real / 'x.mp4').resolve(), (tmp_path / 'Top' / 'y.mp4').resolve()])
