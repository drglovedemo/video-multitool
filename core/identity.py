"""Every name this app goes by, in one place: shown names, ids the system keeps, file and folder names, addresses.

Other apps built on the same base may run beside this one, so nothing here may be shared with them. Code uses these
constants; ``tests/test_identity.py`` fails when another app's name turns up anywhere.
"""
from __future__ import annotations

APP_NAME = 'Video Multitool'            # window title, menus, settings folder, shortcut, packaged program
APP_ID = 'VideoMultitool'               # registry keys, socket name, taskbar id, launcher
SLUG = 'video-multitool'                # bundle ids, addresses
FILE_NAME = 'Video-Multitool'           # downloads: Video-Multitool-0.1.0-windows.zip
REPOSITORY = f'drglovedemo/{SLUG}'      # releases come from here
BUNDLE_ID = f'local.{SLUG}'             # Mac: the source version's launcher; the packaged app adds ".packaged"

# Hidden files and temporary folders in the output folder. Another app's hidden folders start with ``.multitool-``;
# folder scans skip both (``HIDDEN_PREFIXES``), clean-up only ever touches this app's own.
PREFIX = '.videomultitool-'
HIDDEN_PREFIXES = (PREFIX, '.multitool-')

# Environment names (tests, the packaged app's self-check). ``conftest.py`` sets the first two for every test.
ENV_CONFIG = 'VIDEO_MULTITOOL_CONFIG'           # another settings.json
ENV_MOTION = 'VIDEO_MULTITOOL_MOTION'           # 'off' or 'on'
ENV_INSTANCE = 'VIDEO_MULTITOOL_INSTANCE'       # another name for the single-copy socket
ENV_CHECK = 'VIDEO_MULTITOOL_CHECK'             # start, write a report to this file, end
ENV_UPDATE_SOURCE = 'VIDEO_MULTITOOL_UPDATE_SOURCE'     # a folder with test releases instead of GitHub
ENV_TRIAL = 'VIDEO_MULTITOOL_TRIAL'                 # a folder that stands in for this account's Programs, Start menu, registry and Recycle Bin
