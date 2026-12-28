"""Build whisper.cpp's two programs for Apple silicon Macs, from its pinned source. "Write from speech" on the Subtitles page uses
them; on Windows the project's own ready-made programs are fetched instead (tools/subtitles/engine.py), but it offers none for Macs.

    python packager/whisper_mac.py        (on a Mac with Xcode's command line tools and CMake; GitHub's Macs have both)

The programs and whisper.cpp's licence (MIT) go to ``tools/subtitles/mac`` (not in git). The packaged app takes them from there
(``binaries``, ``licence``). They use the processor only and nothing but macOS's own libraries.
"""
from __future__ import annotations

import hashlib
import importlib
import platform
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import hidden, system  # noqa: E402
from packager import recipe  # noqa: E402

try:
    engine = importlib.import_module('tools.subtitles.engine')
except ModuleNotFoundError as error:
    if error.name not in ('tools.subtitles', 'tools.subtitles.engine'):
        raise
    engine = None           # the page was deleted: nothing to build, and the app is packed without these programs

VERSION = engine.VERSION if engine else ''
SOURCE = f'https://github.com/ggml-org/whisper.cpp/archive/refs/tags/{VERSION}.tar.gz'
SOURCE_SIZE = 10064959
SOURCE_SHA256 = '7ab15dc88022d2425ad94dcffd8abbf1b6d7018089b4e48d6b40780738e0b445'
PROGRAMS = (engine.WHISPER, engine.DETECTOR) if engine else ()
PLACE = engine.MAC_PROGRAMS if engine else recipe.ROOT / 'tools' / 'subtitles' / 'mac'
LICENCE = 'WHISPER-CPP-LICENSE.txt'
WORK = recipe.BUILD / 'whisper'
OPTIONS = {
    'CMAKE_BUILD_TYPE': 'Release', 'CMAKE_OSX_ARCHITECTURES': 'arm64', 'CMAKE_OSX_DEPLOYMENT_TARGET': recipe.MAC_MINIMUM,
    'BUILD_SHARED_LIBS': 'OFF',                         # two files that stand alone
    'GGML_NATIVE': 'OFF', 'GGML_CPU_ARM_ARCH': 'armv8.2-a+dotprod+fp16',        # what every M1 and later has, not just this Mac
    'GGML_METAL': 'OFF', 'GGML_OPENMP': 'OFF',
    'WHISPER_BUILD_TESTS': 'OFF', 'WHISPER_BUILD_SERVER': 'OFF', 'WHISPER_SDL2': 'OFF', 'WHISPER_CURL': 'OFF'}


def binaries() -> list[tuple[str, str]]:
    """PyInstaller ``binaries`` entries. A Mac download without them could not write from speech, so the build stops."""
    if sys.platform != 'darwin' or engine is None:
        return []
    missing = [name for name in PROGRAMS if not (PLACE / name).is_file()]
    if missing:
        raise RuntimeError(f'{", ".join(missing)} not built yet: run python packager/whisper_mac.py first.')
    return [(str(PLACE / name), PLACE.relative_to(recipe.ROOT).as_posix()) for name in PROGRAMS]


def licence() -> list[tuple[str, str]]:
    """PyInstaller ``datas`` entry for whisper.cpp's licence, which must travel with its programs."""
    if sys.platform != 'darwin' or engine is None:
        return []
    if not (PLACE / LICENCE).is_file():
        raise recipe.LicenceMissing("whisper.cpp's licence text is missing: run python packager/whisper_mac.py first.")
    return [(str(PLACE / LICENCE), 'licenses/whisper.cpp')]


def built_problems(data: Path) -> list[str]:
    """What is missing in a finished Mac app (``data``: its ``Contents/Resources``). The programs have to start there too."""
    if engine is None:
        return []
    place = data / PLACE.relative_to(recipe.ROOT)
    found = [f'{name} (Write from speech)' for name in PROGRAMS if not (place / name).is_file()]
    for name in () if found else PROGRAMS:
        check(place / name)
    return found if (data / 'licenses' / 'whisper.cpp' / LICENCE).is_file() else [*found, LICENCE]


def fetch(target: Path) -> None:
    request = urllib.request.Request(SOURCE, headers={'User-Agent': 'packager'})
    with urllib.request.urlopen(request, timeout=60, context=system.ssl_context()) as answer:
        data = answer.read(SOURCE_SIZE + 1)
    if len(data) != SOURCE_SIZE or hashlib.sha256(data).hexdigest() != SOURCE_SHA256:
        raise SystemExit(f'{SOURCE} is not the expected file ({len(data)} bytes).')
    target.write_bytes(data)


def run(*args) -> str:
    print('>', ' '.join(map(str, args)), flush=True)
    done = hidden.run([str(arg) for arg in args], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if done.returncode:
        raise SystemExit(f'{args[0]} failed ({done.returncode}):\n{(done.stdout + done.stderr)[-4000:]}')
    return done.stdout + done.stderr


def check(program: Path) -> None:
    """It is for Apple silicon, starts, and needs nothing that only a developer's Mac has."""
    if run('lipo', '-archs', program).split() != ['arm64']:
        raise SystemExit(f'{program.name} is not an Apple silicon program.')
    needs = [line.split()[0] for line in run('otool', '-L', program).splitlines()[1:] if line.strip()]
    foreign = [name for name in needs if not name.startswith(('/usr/lib/', '/System/Library/'))]
    if foreign:
        raise SystemExit(f'{program.name} needs {", ".join(foreign)}, which other Macs do not have.')
    if 'usage' not in run(program, '--help'):
        raise SystemExit(f'{program.name} does not start.')


def main() -> int:
    if engine is None:
        print('There is no Subtitles page: nothing to build.')
        return 0
    if sys.platform != 'darwin' or platform.machine() != 'arm64':
        print('This builds the Mac programs: run it on an Apple silicon Mac.')
        return 1
    if WORK.exists():
        shutil.rmtree(WORK)                             # this script's own work folder
    WORK.mkdir(parents=True)
    fetch(WORK / 'source.tar.gz')
    with tarfile.open(WORK / 'source.tar.gz') as bundle:
        bundle.extractall(WORK / 'source', filter='data')
    source, made = next((WORK / 'source').iterdir()), WORK / 'made'
    run('cmake', '-S', source, '-B', made, *(f'-D{name}={value}' for name, value in OPTIONS.items()))
    run('cmake', '--build', made, '--config', 'Release', '--parallel', '--target', *PROGRAMS)
    PLACE.mkdir(parents=True, exist_ok=True)
    for name in PROGRAMS:
        run('strip', '-x', made / 'bin' / name)
        run('codesign', '--force', '--sign', '-', made / 'bin' / name)         # (strip undoes the linker's own signature)
        check(made / 'bin' / name)
        shutil.copy2(made / 'bin' / name, PLACE / name)
    shutil.copyfile(source / 'LICENSE', PLACE / LICENCE)
    print(f'whisper.cpp {VERSION}: ' + ', '.join(f'{name} {(PLACE / name).stat().st_size / 1e6:.1f} MB' for name in PROGRAMS))
    return 0


if __name__ == '__main__':
    sys.exit(main())
