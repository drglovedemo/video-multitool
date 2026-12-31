"""Whoever has v.0.9.0 gets this version with v.0.9.0's own updater: its code is taken out of git and does its part here, in a folder of the
test's own. What it hands over (the release list, the start check, the files beside the settings) has to stay as it knows it."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest

from app.update import swap
from core import __version__, hidden, system
from tests.test_update import FAKE_APP, a_release, a_zip

ROOT = Path(__file__).resolve().parent.parent
OLD = 'v.0.9.0'

BY_THE_OLD_ONE = '''
import json, os, sys, time
from pathlib import Path
old, apps, listing, archive, repo, log = sys.argv[1:]
sys.path.insert(0, old)
from app.update import prepare, releases, swap
from core import __version__
from core.proc import CancelToken
assert __version__ == '0.9.0' and Path(prepare.__file__).is_relative_to(old)
copy = prepare.Copy(Path(apps) / prepare.NAME, Path(apps) / prepare.NAME / 'x')

class Source:
    def listing(self):
        return Path(listing).read_text('utf-8')

    def save(self, url, path, progress, cancel):
        import hashlib
        data = Path(archive).read_bytes()
        path.write_bytes(data)
        progress(len(data), len(data))
        return hashlib.sha256(data).hexdigest()

release = prepare.check(Source(), __version__)
assert release is not None
real = prepare.start_check
prepare.start_check = lambda command, *rest: real([sys.executable, str(Path(repo) / 'run.pyw')], *rest)      # the new version itself, from its source
ready = prepare.prepare(release, copy, web=Source(), cancel=CancelToken())
start = (sys.executable, str(copy.folder / 'fake_app.py'), log, repo)
plan = swap.Plan(pid=os.getpid(), install=copy.folder, new=ready.new, work=ready.work, old_version=__version__, new_version=release.version, start=start)
swap.start_helper(plan, prepare.child_env(copy.folder), close_s=30, move_s=5, start_s=60)
'''


@pytest.fixture(scope='module')
def old_version(tmp_path_factory):
    """v.0.9.0's own files."""
    folder = tmp_path_factory.mktemp('old')
    made = hidden.run(['git', 'archive', '--format=tar', '-o', str(folder / 'old.tar'), OLD, 'app', 'core', 'assets', 'tools'], cwd=ROOT, capture_output=True)
    if made.returncode:
        pytest.skip(f'{OLD} is not in this copy of the project')
    import tarfile
    with tarfile.open(folder / 'old.tar') as bundle:
        bundle.extractall(folder / 'code', filter='data')
    return folder / 'code'


@pytest.mark.skipif(not system.IS_WINDOWS, reason='the made-up app folder is a Windows one')
@pytest.mark.parametrize('crash', [False, True])
def test_the_updater_of_090_puts_this_version_in_place_or_the_old_one_back(old_version, tmp_path, crash):
    top = 'Video Multitool'
    apps, log = tmp_path / 'apps', tmp_path / 'started.txt'
    (apps / top).mkdir(parents=True)
    for name, text in (('version.txt', '0.9.0'), ('fake_app.py', FAKE_APP), ('Video Multitool.exe', 'old')):
        (apps / top / name).write_text(text)
    new = a_zip({f'{top}/version.txt': __version__.encode(), f'{top}/fake_app.py': FAKE_APP.encode(), f'{top}/Video Multitool.exe': b'new',
                 **({f'{top}/crash': b''} if crash else {})})
    (tmp_path / 'new.zip').write_bytes(new)
    (tmp_path / 'list.json').write_text(json.dumps([a_release(__version__, data=new)]), 'utf-8')
    config = swap.state_folder() / 'settings.json'
    done = hidden.run([sys.executable, '-c', BY_THE_OLD_ONE, str(old_version), str(apps), str(tmp_path / 'list.json'), str(tmp_path / 'new.zip'),
                       str(ROOT), str(log)], capture_output=True, timeout=170, cwd=tmp_path,
                      env={**os.environ, 'VIDEO_MULTITOOL_CONFIG': str(config), 'QT_QPA_PLATFORM': 'offscreen'})
    assert done.returncode == 0, done.stderr.decode('utf-8', 'replace')[-3000:]
    deadline = time.monotonic() + 100
    while (result := swap.take_result()) is None and time.monotonic() < deadline:
        time.sleep(0.2)
    assert result is not None and result.code == ('did-not-start' if crash else 'ok'), result
    assert (apps / top / 'version.txt').read_text() == ('0.9.0' if crash else __version__)
    assert result.message and (result.old_version, result.new_version) == ('0.9.0', __version__)
    time.sleep(1.5)                             # the stand-in that was started ends
    assert log.read_text().splitlines()[0] == f'started {__version__}'
