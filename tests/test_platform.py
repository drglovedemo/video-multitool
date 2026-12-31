"""The parts that differ between Windows and Mac: settings folder, program folders, Finder, cancel, icons, launcher."""
import os
import plistlib
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from core import icons, proc, system, widgets

posix_only = pytest.mark.skipif(os.name == 'nt', reason='process groups are for Mac/Linux')


def test_mac_settings_folder(monkeypatch):
    monkeypatch.setattr(system, 'IS_MAC', True)
    assert system.app_data_dir('Video Multitool') == Path.home() / 'Library' / 'Application Support' / 'Video Multitool'


def test_windows_settings_folder(monkeypatch):
    monkeypatch.setattr(system, 'IS_MAC', False)
    monkeypatch.setenv('APPDATA', 'X:/Roaming')
    assert system.app_data_dir('Video Multitool') == Path('X:/Roaming') / 'Video Multitool'


def test_program_folders_added_to_path_on_mac(monkeypatch, tmp_path):
    folder = tmp_path / 'brewbin'
    folder.mkdir()
    monkeypatch.setattr(system, 'IS_MAC', True)
    monkeypatch.setattr(system, 'MAC_PROGRAM_DIRS', (str(folder), str(tmp_path / 'missing')))
    monkeypatch.setenv('PATH', '/usr/bin')
    system.add_program_dirs()
    system.add_program_dirs()                       # twice: no duplicates
    parts = os.environ['PATH'].split(os.pathsep)
    assert str(folder) in parts and parts.count(str(folder)) == 1
    assert str(tmp_path / 'missing') not in parts   # only folders that exist


def test_path_untouched_off_mac(monkeypatch, tmp_path):
    monkeypatch.setattr(system, 'IS_MAC', False)
    monkeypatch.setenv('PATH', '/usr/bin')
    system.add_program_dirs()
    assert os.environ['PATH'] == '/usr/bin'


def test_show_in_finder(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(system, 'IS_MAC', True)
    monkeypatch.setattr(subprocess, 'Popen', lambda args, *a, **k: calls.append(args))
    video = tmp_path / 'video.mp4'
    video.write_bytes(b'x')
    assert widgets.show_file(video) and widgets.open_folder(tmp_path) and widgets.show_file(tmp_path)
    assert calls == [['open', '-R', str(video)], ['open', str(tmp_path)], ['open', str(tmp_path)]]


def test_show_in_explorer(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(system, 'IS_MAC', False)
    monkeypatch.setattr(system, 'IS_WINDOWS', True)
    monkeypatch.setattr(subprocess, 'Popen', lambda args, *a, **k: calls.append(args))
    monkeypatch.setattr(widgets.os, 'startfile', lambda path: calls.append(['startfile', path]), raising=False)
    video = tmp_path / 'video.mp4'
    video.write_bytes(b'x')
    assert widgets.show_file(video) and widgets.open_folder(tmp_path)
    assert calls == [['explorer', '/select,', str(video)], ['startfile', str(tmp_path)]]


def test_icons_are_drawn(qapp):
    for key in ('video', 'settings', 'close', 'folder_open', 'refresh', 'install', 'warning', 'error'):
        pixmap = icons.line_icon(key, '#ffffff')
        assert pixmap is not None and not pixmap.isNull()
        assert any(pixmap.toImage().pixelColor(x, y).alpha() for x in range(36) for y in range(36))   # not blank
    assert icons.line_icon('nothing', '#ffffff') is None


@posix_only
def test_cancel_stops_the_whole_process_tree(tmp_path):
    """Cancelling must also stop what the program started (a script starts ffmpeg)."""
    marker = tmp_path / 'child.pid'
    script = f"sleep 60 & echo $! > '{marker}'; wait"
    token = proc.CancelToken()
    threading.Timer(1.0, token.cancel).start()
    with pytest.raises(proc.Cancelled):
        proc.stream(['sh', '-c', script], cancel=token)
    child = int(marker.read_text())
    for _ in range(40):
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    os.kill(child, 9)
    pytest.fail('the program started by the cancelled program was still running')


def test_launcher_script_quotes_paths():
    from app import shortcut
    script = shortcut.launcher_script("/a b/it's/python")
    assert script.startswith('#!/bin/sh\n')
    exec_line = next(line for line in script.splitlines() if line.startswith('exec '))
    words = shlex.split(exec_line)                  # what the shell will really see
    assert words[1] == "/a b/it's/python" and words[2].endswith('run.pyw') and words[3] == '$@'
    assert words[4:6] == ['>>', str(shortcut.LOG_FILE)]


def test_mac_app_is_built(qapp, tmp_path):
    from app import shortcut
    bundle = shortcut.create_mac(tmp_path)
    for name in ('AppIcon.icns', 'Assets.car'):
        assert (bundle / 'Contents' / 'Resources' / name).read_bytes() == (shortcut.MAC_ICON / name).read_bytes()
    launcher = bundle / 'Contents' / 'MacOS' / 'VideoMultitool'
    assert os.access(launcher, os.X_OK)
    plist = plistlib.loads((bundle / 'Contents' / 'Info.plist').read_bytes())
    assert plist['CFBundleIconFile'] == plist['CFBundleIconName'] == 'AppIcon'
    assert b'<string>Video Multitool</string>' in (bundle / 'Contents' / 'Info.plist').read_bytes()


def test_only_its_own_mac_starter_is_replaced(qapp, tmp_path, monkeypatch, capsys):
    """The downloaded app has the same name: putting a starter beside it must not delete it."""
    from app import shortcut
    from packager import recipe
    monkeypatch.setattr(shortcut, 'ROOT', tmp_path)
    monkeypatch.setattr(shortcut.sys, 'platform', 'darwin')
    assert shortcut.main([]) == 0 and shortcut.main([]) == 0            # its own one: made again
    plist = tmp_path / 'Video Multitool.app' / 'Contents' / 'Info.plist'
    for other in (plist.read_bytes().replace(shortcut.BUNDLE_ID.encode(), recipe.BUNDLE_ID.encode()), b'damaged'):
        plist.write_bytes(other)
        capsys.readouterr()
        assert shortcut.main([]) == 1 and 'left as it is' in capsys.readouterr().out
        assert plist.read_bytes() == other


def test_mac_hidden_copies_are_not_videos(tmp_path):
    from core import media
    (tmp_path / 'a.mp4').write_bytes(b'x')
    (tmp_path / '._a.mp4').write_bytes(b'x')          # the invisible copy Macs leave on some drives
    assert [p.name for p in media.collect([tmp_path])[0]] == ['a.mp4']


def test_https_context_always_has_certificates_and_checks_them():
    """python.org Python on a Mac has no certificates of its own: without this every download fails."""
    import ssl
    from core import system
    context = system.ssl_context()
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    if system.IS_MAC:
        assert context.cert_store_stats()['x509_ca'] > 0
