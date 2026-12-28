"""Where each program is downloaded from: the one place to change when a publisher moves a file. No Qt.

Official publishers only, over https, and every file is checked against the SHA-256 checksum its publisher publishes
for that exact version. A "latest" address is first followed one step to the exact version it leads to (the installer's
``pin``), and the checksum is read for that version, so a release published mid-install cannot mix versions.

- Windows: Gyan's "full" release build (linked from ffmpeg.org) from Gyan's own GitHub releases, checked against the
  SHA-256 GitHub lists for that file. "Full", because only that one has the fast AV1 encoder (SVT-AV1); it is offered as
  a zip only on GitHub. If GitHub cannot be reached, gyan.dev's "essentials" zip is used (``mirror``, its ``.sha256``):
  the same version without SVT-AV1. An update later brings the full build.
- Mac with Apple silicon: Martin Riedl's build server. ffmpeg.org's Mac link (evermeet.cx) has
  Intel builds only, and its author does not plan Apple silicon ones. Riedl's programs are signed with his Apple
  Developer ID, and the installer also checks that signature (team ``RIEDL_TEAM``), so a changed file on his server
  would be refused even with a matching checksum. More: docs/packaging.md, "ffmpeg".

Other systems (an Intel Mac, Linux) get no downloads: the setup window says how to install the program by hand.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from core import system

from . import texts

# Install groups: ffmpeg and ffprobe always come together from one publisher.
UNITS = {'ffmpeg': ('ffmpeg', 'ffprobe')}

# How each program is started to prove it runs: its version option, and how the first line of the answer starts.
VERSION_CHECK = {'ffmpeg': ('-version', r'ffmpeg version '), 'ffprobe': ('-version', r'ffprobe version ')}

# Homebrew's package names, for the by-hand instructions on a Mac without Apple silicon.
HOMEBREW = {'ffmpeg': 'ffmpeg'}

GYAN = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'
GYAN_GITHUB = 'https://api.github.com/repos/GyanD/codexffmpeg/releases/latest'      # Gyan's own copies on GitHub
GITHUB_DIGEST = 'github-digest'
RIEDL = 'https://ffmpeg.martin-riedl.de/redirect/latest/macos/arm64/release/{file}'
RIEDL_TEAM = 'KU3N25YGLU'           # Martin Riedl's Apple Developer team (in his programs' signatures)


@dataclass(frozen=True)
class Download:
    url: str                        # https; a "latest" address is pinned to the exact version first
    checksum: str                   # the ending of the checksum file beside the pinned address ('.sha256');
                                    # GITHUB_DIGEST = the SHA-256 GitHub lists for the release file (with ``asset``)
    files: tuple                    # (program, file name inside the zip)
    team: str = ''                  # Mac: the Apple Developer team that must have signed each program ('' = none)
    asset: str = ''                 # with a GitHub API release address: the release file whose name matches this


@dataclass(frozen=True)
class Recipe:
    unit: str
    publisher: str                  # shown in the setup window and in messages
    downloads: tuple
    size: int                       # about how much is downloaded (bytes), said before it is
    mirror: tuple = ()              # a build from another official place, used only when the first cannot be
    mirror_publisher: str = ''      # reached (never after a wrong checksum)


WINDOWS = {
    'ffmpeg': Recipe('ffmpeg', "Gyan's GitHub releases", (
        Download(GYAN_GITHUB, GITHUB_DIGEST, (('ffmpeg', 'ffmpeg.exe'), ('ffprobe', 'ffprobe.exe')),
                 asset=r'ffmpeg-[0-9.]+-full_build\.zip'),),
        size=265_000_000,
        mirror=(Download(GYAN, '.sha256', (('ffmpeg', 'ffmpeg.exe'), ('ffprobe', 'ffprobe.exe'))),),
        mirror_publisher='gyan.dev'),
}

MAC_APPLE_SILICON = {
    'ffmpeg': Recipe('ffmpeg', 'ffmpeg.martin-riedl.de', (
        Download(RIEDL.format(file='ffmpeg.zip'), '.sha256', (('ffmpeg', 'ffmpeg'),), RIEDL_TEAM),
        Download(RIEDL.format(file='ffprobe.zip'), '.sha256', (('ffprobe', 'ffprobe'),), RIEDL_TEAM)), size=57_000_000),
}


def _recipes() -> dict:
    if system.IS_WINDOWS:
        return WINDOWS          # also on Windows for ARM, which runs these x64 programs
    if system.IS_MAC and os.uname().machine == 'arm64':
        return MAC_APPLE_SILICON
    return {}


def recipe(unit: str) -> Recipe | None:
    """How to install a group on this computer, or None when the app has no download for it here."""
    return _recipes().get(unit)


def shown(publisher: str) -> str:
    """A publisher as the user reads it, in the language in use; a web address stays as it is."""
    return texts.PUBLISHERS.get(publisher, publisher)


def unit_of(program: str) -> str:
    """The install group a program belongs to ('ffprobe' → 'ffmpeg')."""
    return next(unit for unit, names in UNITS.items() if program in names)


def manual(unit: str) -> str:
    """How to install a group by hand, where the app has no download for it."""
    if system.IS_MAC:
        return texts.MANUAL_MAC.format(package=HOMEBREW[unit])
    return texts.MANUAL_OTHER
