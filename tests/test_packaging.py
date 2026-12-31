"""Locked versions, the one Python version, and the packaged app: everything that can be checked without
building it. A build checks itself (packager/build.py runs packager/check.py on it)."""
import re
import shutil
import sys
import threading
import zipfile
from importlib.util import find_spec
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

from app import autostart, checkup, fileassoc, launch, registry, shortcut, startcheck
from app.settings.advanced import texts as advanced_texts
from app.settings.page import SettingsPage
from app.window import MainWindow
from core import __version__, fonts, icons, identity, settings, system, theme
from packager import check, recipe, release
from tests.pages import using

ROOT = recipe.ROOT
PIN = (ROOT / '.python-version').read_text(encoding='utf-8').strip()


def requirement_lines(path: Path) -> list[str]:
    return [line.split('#')[0].strip() for line in path.read_text(encoding='utf-8').splitlines()
            if line.split('#')[0].strip()]


# ----- locked versions and the Python version -----
def test_every_needed_package_is_locked_at_a_version_that_fits():
    locked = {canonicalize_name(r.name): r for r in map(Requirement, requirement_lines(ROOT / 'requirements-lock.txt'))}
    for line in requirement_lines(ROOT / 'requirements.txt'):
        need = Requirement(line)
        pin = locked[canonicalize_name(need.name)]
        (exact,) = pin.specifier
        assert need.specifier.contains(Version(exact.version)), (need, pin)


def test_the_lock_pins_exact_versions_only():
    for line in requirement_lines(ROOT / 'requirements-lock.txt'):
        (exact,) = Requirement(line).specifier
        assert exact.operator == '==', line


def test_the_build_tools_add_pinned_versions_to_the_lock():
    lines = requirement_lines(ROOT / 'packager' / 'requirements-build.txt')
    assert lines[0] == '-r ../requirements-lock.txt'
    for line in lines[1:]:
        (exact,) = Requirement(line).specifier
        assert exact.operator == '==', line
    assert any(line.startswith('pyinstaller==') for line in lines)


def test_one_python_version_for_windows_and_the_mac():
    assert PIN.count('.') == 1 and all(part.isdigit() for part in PIN.split('.'))
    text = (ROOT / '.github' / 'workflows' / 'mac.yml').read_text(encoding='utf-8')
    assert "python-version-file: '.python-version'" in text and "python-version: '" not in text
    assert 'pip install -r packager/requirements-build.txt' in text         # the lock and the build tools
    assert f'Python {PIN}' in (ROOT / 'requirements-lock.txt').read_text(encoding='utf-8')
    assert f'Python {PIN}' in (ROOT / 'README.md').read_text(encoding='utf-8')


# ----- what goes into the build -----
def test_the_build_includes_every_part_of_the_app_but_no_tests():
    modules = recipe.app_modules()
    pages = [page.name for page in registry.discover()]
    assert pages
    for page in pages:
        assert {f'tools.{page}', f'tools.{page}.tool'} <= set(modules)
    assert {'app.launch', 'app.startcheck', 'app.update.releases', 'core.safety', 'core.texts_es_mx'} <= set(modules)
    assert not [m for m in modules if '.tests' in m or m.endswith('__main__')]


def test_the_build_includes_qts_player_and_its_ffmpeg_engine():
    """Nothing in the app's code names the engine: left out, the app would start and only fail to play."""
    entries = [(Path(source), folder) for source, folder in recipe.media_binaries()]
    names = ' '.join(source.name for source, _ in entries)
    for part in ('ffmpegmediaplugin', 'avcodec', 'avformat', 'avutil', 'swresample', 'swscale'):
        assert part in names
    assert all(source.is_file() for source, _ in entries)
    plugin = next(folder for source, folder in entries if 'ffmpegmediaplugin' in source.name)
    assert plugin == ('PySide6/plugins/multimedia' if sys.platform == 'win32' else 'PySide6/Qt/plugins/multimedia')
    spec = (ROOT / 'packager' / 'video_multitool.spec').read_text(encoding='utf-8')
    assert 'binaries=recipe.media_binaries()' in spec and '[*recipe.MEDIA_MODULES]' in spec
    assert 'PySide6.QtMultimedia' in recipe.MEDIA_MODULES and 'PySide6.QtMultimedia' in startcheck.LATER
    assert not [name for name in recipe.EXCLUDES if 'pyside' in name.lower() or 'multimedia' in name.lower()]


def test_the_start_check_loads_the_ffmpeg_engine(qapp, monkeypatch, tmp_path):
    assert startcheck.media_backend() == 1
    from PySide6.QtCore import QLibraryInfo
    monkeypatch.setattr(QLibraryInfo, 'path', lambda _which: str(tmp_path))     # a build without the plugin
    with pytest.raises(FileNotFoundError):
        startcheck.media_backend()


def test_the_windows_build_hands_files_over_before_pyinstallers_own_preparations():
    """Those load Qt, which a second copy that only passes a file on does not need."""
    [hook] = recipe.first_hooks(windows=True)
    assert Path(hook).is_file() and recipe.first_hooks(windows=False) == []
    found = [(name, 'x.py', 'PYSOURCE') for name in ('first_hand_over', 'pyi_rth_pyside6', 'pyi_rth_multiprocessing', 'run')]
    assert [name for name, *_ in recipe.needed_scripts(found, windows=True)] == ['first_hand_over', 'pyi_rth_pyside6', 'run']
    assert recipe.needed_scripts(found, windows=False) == found
    spec = (ROOT / 'packager' / 'video_multitool.spec').read_text('utf-8')
    assert 'runtime_hooks=recipe.first_hooks()' in spec and 'recipe.needed_scripts(a.scripts)' in spec


def test_the_app_starts_no_multiprocessing_workers():
    """Why ``recipe.NEEDLESS_HOOKS`` may leave PyInstaller's preparation for them out."""
    for package in recipe.PACKAGES:
        for path in (ROOT / package).rglob('*.py'):
            if 'tests' not in path.parts:
                text = path.read_text('utf-8')
                assert not any(words in text for words in ('import multiprocessing', 'from multiprocessing', 'ProcessPoolExecutor')), path


def test_the_version_comes_from_the_app():
    assert recipe.version() == __version__
    assert recipe.version_numbers('0.1.0') == (0, 1, 0, 0) and recipe.version_numbers('8.12.1') == (8, 12, 1, 0)
    text = recipe.windows_version_text()
    assert f"'FileVersion', '{__version__}'" in text and "'FileDescription', 'Video Multitool'" in text


def test_the_mac_app_offers_itself_for_video_files_under_its_own_name():
    plist = recipe.info_plist()
    assert plist['CFBundleShortVersionString'] == __version__
    assert plist['CFBundleDocumentTypes'] == fileassoc.document_types()
    assert plist['LSApplicationCategoryType'] == 'public.app-category.video'
    assert plist['LSMinimumSystemVersion'] == '14.0'
    assert recipe.BUNDLE_ID.startswith(identity.BUNDLE_ID)
    assert recipe.BUNDLE_ID != shortcut.BUNDLE_ID          # never taken for the source version's .app


# ----- publishing a release -----
def test_the_release_notes_come_from_the_changelog(monkeypatch, tmp_path):
    (tmp_path / 'CHANGELOG.md').write_text('# Changelog\n\n## v.0.2.0 — 2026-12-24\n\n- Newer.\n\n'
                                           '## v.0.1.0 — 2026-12-22\n\n- First.\n- Second.\n', 'utf-8')
    monkeypatch.setattr(release, 'ROOT', tmp_path)
    assert release.notes('0.2.0', {'0.1.0'}) == '- Newer.\n' and release.notes('0.1.0') == '- First.\n- Second.\n'
    with pytest.raises(SystemExit):
        release.notes('0.1')


def test_the_windows_zip_holds_the_apps_folder(tmp_path):
    folder = tmp_path / 'win'
    (folder / '_internal').mkdir(parents=True)
    with pytest.raises(SystemExit):
        release.zip_windows(folder, tmp_path / 'none.zip')
    (folder / 'Video Multitool.exe').write_bytes(b'x')
    (folder / '_internal' / 'part.dll').write_bytes(b'y')
    release.zip_windows(folder, tmp_path / 'app.zip')
    with zipfile.ZipFile(tmp_path / 'app.zip') as made:
        assert sorted(made.namelist()) == ['Video Multitool/Video Multitool.exe', 'Video Multitool/_internal/part.dll']


# ----- a packaged copy -----
EXE = Path(r'C:\Apps\Video Multitool\Video Multitool.exe')


@pytest.fixture
def packaged(monkeypatch):
    """Pretend to be a packaged Windows build (PyInstaller sets sys.frozen; sys.executable is the app's program)."""
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, 'executable', str(EXE))
    return EXE


def test_the_source_version_is_not_packaged():
    assert not launch.packaged()
    program, script = launch.program()
    assert script == ROOT / 'run.pyw' and 'python' in program.name.lower()
    assert launch.mac_bundle() is None


def test_a_new_logo_reaches_the_icon_file_of_a_copy_run_from_the_project_folder(qapp, monkeypatch, tmp_path):
    """Only a file that is there, only when the logo is another one, never in a packaged copy, and nothing is left beside it."""
    path, told = tmp_path / 'assets' / 'app.ico', []
    path.parent.mkdir()
    monkeypatch.setattr(system, 'IS_WINDOWS', True)
    monkeypatch.setattr(shortcut, 'icon_path', lambda: path)
    monkeypatch.setattr(fileassoc, 'notify_shell', lambda: told.append(1))
    assert not shortcut.refresh_icon() and not path.exists()                # no shortcut was ever made
    path.write_bytes(b'the old logo')
    assert shortcut.refresh_icon() and path.read_bytes()[:4] == b'\0\0\1\0' and told == [1]
    assert not shortcut.refresh_icon() and told == [1] and list(path.parent.iterdir()) == [path]
    path.write_bytes(b'the old logo')
    with monkeypatch.context() as full:
        full.setattr(theme, 'save_ico', lambda _path: False)
        with pytest.raises(OSError):
            shortcut.refresh_icon()
    assert path.read_bytes() == b'the old logo' and told == [1]
    monkeypatch.setattr(launch, 'packaged', lambda: True)
    assert not shortcut.refresh_icon() and path.read_bytes() == b'the old logo'


def test_start_with_windows_starts_the_packaged_program(packaged, fake_run_registry):
    autostart.turn_on()
    assert fake_run_registry.get(autostart.RUN_KEY, autostart.NAME) == rf'"{EXE}" --background'
    assert autostart.state() == 'on'
    fake_run_registry.values[(autostart.RUN_KEY, autostart.NAME)] = r'"C:\p\pythonw.exe" "C:\p\run.pyw" --background'
    assert autostart.state() == 'moved'                 # set up by the source version: turning it on again fixes it


def test_open_with_uses_the_packaged_program_and_its_icon(packaged, monkeypatch):
    monkeypatch.setattr(shortcut, 'write_icon', lambda: pytest.fail('a packaged copy has its icon built in'))
    program, script, icon = fileassoc.windows_paths()
    assert (program, script, icon) == (EXE, None, EXE)
    values = {(v.key, v.name): v.data for v in fileassoc.windows_values(program, script, icon)}
    prog = r'Software\Classes\VideoMultitool.VideoFile.1'
    assert values[(prog + r'\shell\open\command', '')] == rf'"{EXE}" "%1"'
    assert values[(prog + r'\DefaultIcon', '')] == f'{EXE},0'

    class Registry:
        command = None

        def get(self, key, name):
            return self.command
    registry = Registry()
    assert fileassoc.windows_state(registry) == 'off'
    registry.command = rf'"{EXE}" "%1"'
    assert fileassoc.windows_state(registry) == 'on'
    registry.command = r'"C:\p\pythonw.exe" "C:\p\run.pyw" "%1"'
    assert fileassoc.windows_state(registry) == 'moved'


def test_a_packaged_mac_app_registers_itself(monkeypatch):
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, 'executable', '/Applications/Video Multitool.app/Contents/MacOS/Video Multitool')
    monkeypatch.setattr(shortcut, 'create_mac', lambda folder: pytest.fail('a packaged app makes no second .app'))
    bundle = Path('/Applications/Video Multitool.app')
    assert launch.mac_bundle() == bundle
    ran = []
    import subprocess
    assert fileassoc.set_up_mac(run=lambda args, **k: ran.append(args) or
                                subprocess.CompletedProcess(args, 0, '', '')) == bundle
    assert ran == [fileassoc.lsregister_command(bundle)]
    monkeypatch.setattr(sys, 'executable', '/usr/local/bin/video-multitool')      # not inside an .app
    assert launch.mac_bundle() is None


def test_a_packaged_copy_checks_itself_in_the_place_of_the_tests(qtbot, packaged, monkeypatch):
    monkeypatch.setattr(fileassoc, 'windows_state', lambda *a, **k: 'off')   # never reads the real registry here
    window = MainWindow()
    qtbot.addWidget(window)
    page = window.findChild(SettingsPage)
    assert page.advanced.test_button.isEnabled() and page.advanced.test_suite.parentWidget().isHidden()
    assert page.advanced.test_button.text() == page.advanced.tests_row.title.text() == advanced_texts.CHECK_APP
    good = checkup.Result([checkup.Finding('All pages load')])
    monkeypatch.setattr(checkup, 'run', lambda job: good)
    page.advanced.test_button.click()
    qtbot.waitUntil(lambda: page.advanced.test_result.text() == advanced_texts.CHECK_ALL_GOOD, timeout=5000)
    assert page.advanced.test_button.isEnabled() and not page.advanced.test_details.isHidden()
    shown = page.advanced.show_test_details()
    assert '✓ All pages load' in shown.body.toPlainText()
    shown.close()


def test_a_build_without_the_library_for_large_pictures_says_so(monkeypatch):
    from core.playback import shrink
    assert startcheck.large_pictures() == 1
    monkeypatch.setattr(shrink, '_mine', threading.local())
    monkeypatch.setattr(shrink, 'libraries', lambda name: [])
    shrink._library.cache_clear()
    with pytest.raises(OSError):
        startcheck.large_pictures()
    shrink._library.cache_clear()


def test_the_start_check_misses_no_kind_of_picture(qapp, monkeypatch):
    assert startcheck.picture_kinds() >= 6
    monkeypatch.setattr(startcheck, 'PICTURE_KINDS', {'png', 'never'})          # a build without one of Qt's plugins
    with pytest.raises(ImportError, match='never'):
        startcheck.picture_kinds()


def test_the_start_check_misses_no_picture_of_the_bar(qapp, monkeypatch, tmp_path):
    """The filled ones mark the open page: without them the app shows another picture, or none, and no error."""
    whole = startcheck.icons()
    assert whole > 2 * len(startcheck.bar_icons()) >= 20
    copy = tmp_path / 'assets' / 'icons'
    shutil.copytree(launch.ROOT / 'assets' / 'icons', copy)
    monkeypatch.setattr(launch, 'ROOT', tmp_path)
    assert startcheck.icons() == whole
    (copy / 'fill' / 'gear.svg').unlink()
    with pytest.raises(FileNotFoundError, match='fill/gear.svg'):
        startcheck.icons()
    shutil.rmtree(copy / 'fill')
    with pytest.raises(FileNotFoundError, match='fill/toolbox.svg'):
        startcheck.icons()


def test_a_copy_with_fewer_fonts_than_the_source_is_noticed():
    fonts, icons = (sum(source.endswith(ending) for source, _ in recipe.asset_datas()) for ending in ('.ttf', '.svg'))
    whole = {'imported': recipe.app_modules(), 'version': recipe.version(), 'work': {'fonts': fonts, 'icons': icons}}
    assert check.problems(whole) == []
    assert len(check.problems({**whole, 'work': {'fonts': fonts - 7, 'icons': icons}})) == 1


def test_settings_stay_in_the_same_place_when_packaged(packaged, monkeypatch):
    monkeypatch.delenv(identity.ENV_CONFIG, raising=False)
    assert settings.config_path() == system.app_data_dir('Video Multitool') / 'settings.json'
    assert EXE.parent not in settings.config_path().parents


# ----- the start-up check (what each build runs) -----
def test_the_start_check_finds_every_part_of_the_app(app_look, qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    data = startcheck.report(window)
    assert check.problems(data) == []
    assert data['tools'] == sorted(page.spec.id for page in registry.discover()) and not data['packaged']


def test_the_start_check_notices_a_look_that_cannot_be_drawn(qtbot, app_look, monkeypatch):
    """An error while drawing, or a style sheet Qt cannot read, stops nothing in the app and would go unseen."""
    from app import navigator
    from core import theme
    window = MainWindow()
    qtbot.addWidget(window)
    assert startcheck.drawn(window) == len(window.tool_widgets) == len(registry.discover()) > 0
    with monkeypatch.context() as broken:
        broken.setattr(navigator, 'QPainter', lambda *_: 1 / 0)
        with pytest.raises(RuntimeError, match='ZeroDivisionError'):
            startcheck.drawn(window)
    with monkeypatch.context() as broken:
        broken.setattr(theme, 'current_qss', lambda: 'QPushButton {{ color: red')
        with pytest.raises(RuntimeError, match='Could not parse'):
            startcheck.drawn(window)
    assert startcheck.drawn(window)


def test_the_source_version_passes_the_start_check():
    data, seconds = check.run_once(check.command(None))
    assert check.problems(data) == [] and 0 < seconds < check.TIMEOUT_S
    assert data['styled'] and check.problems({**data, 'styled': False}) == ['the app opened without its look']


def test_the_licence_files_exist_and_go_into_the_packaged_app():
    """GPL: the licence text travels with every copy. LICENSE is GPL-3.0."""
    for name in recipe.LICENCE_FILES:
        assert (recipe.ROOT / name).is_file(), name
    text = (recipe.ROOT / 'LICENSE').read_text(encoding='utf-8')
    assert 'GNU GENERAL PUBLIC LICENSE' in text and 'Version 3, 29 June 2007' in text
    datas = recipe.licence_datas()
    shipped = {(Path(folder) / Path(source).name).as_posix() for source, folder in datas}
    assert {'LICENSE', 'THIRD-PARTY-NOTICES.md', 'licenses/LGPL-2.1.txt', 'licenses/LGPL-3.0.txt',
            'licenses/MESA-LLVM.txt'} == set(recipe.LICENCE_FILES) <= shipped
    assert 'GPL-3.0' in (recipe.ROOT / 'THIRD-PARTY-NOTICES.md').read_text(encoding='utf-8')
    assert 'datas=recipe.licence_datas()' in (recipe.ROOT / 'packager' / 'video_multitool.spec').read_text('utf-8')


@using('subtitles')
def test_a_pages_own_fonts_go_into_the_packaged_app_with_their_licence():
    shipped = {(Path(folder) / Path(source).name).as_posix() for source, folder in recipe.licence_datas()}
    assert {f'tools/subtitles/fonts/{name}' for name in ('NotoSans-Medium.ttf', 'NotoSans-OFL.txt')} <= shipped


def test_the_notices_name_the_source_of_what_is_shipped():
    """The GPL and the LGPL: who gets the app can get the source of exactly these versions. A new PySide6 can bring
    another FFmpeg: the number is read from its library."""
    lgpl = (ROOT / 'licenses' / 'LGPL-2.1.txt').read_text(encoding='utf-8')
    assert 'GNU LESSER GENERAL PUBLIC LICENSE' in lgpl and 'Version 2.1, February 1999' in lgpl and 'END OF TERMS AND CONDITIONS' in lgpl
    notices = (ROOT / 'THIRD-PARTY-NOTICES.md').read_text(encoding='utf-8')
    newer = (ROOT / 'licenses' / 'LGPL-3.0.txt').read_text(encoding='utf-8')
    assert 'GNU LESSER GENERAL PUBLIC LICENSE' in newer and 'Version 3, 29 June 2007' in newer
    assert 'licenses/LGPL-2.1.txt' in notices and 'licenses/LGPL-3.0.txt' in notices
    pins = {canonicalize_name(r.name): r for r in map(Requirement, requirement_lines(ROOT / 'requirements-lock.txt'))}
    (qt,) = pins['pyside6-essentials'].specifier
    assert f'qt-everywhere-src-{qt.version}.tar.xz' in notices and f'pyside-setup-everywhere-src-{qt.version}.tar.xz' in notices
    library = next(Path(source) for source, _ in recipe.media_binaries() if 'avutil' in Path(source).name)
    (ffmpeg,) = set(re.findall(rb'FFmpeg version (\d+(?:\.\d+)+)', library.read_bytes()))
    assert f'https://ffmpeg.org/releases/ffmpeg-{ffmpeg.decode()}.tar.xz' in notices
    drawing = Path(find_spec('PySide6').origin).with_name('opengl32sw.dll')
    if drawing.is_file():                                       # Windows; a new Qt can bring other versions
        inside, text = drawing.read_bytes(), (ROOT / 'licenses' / 'MESA-LLVM.txt').read_text(encoding='utf-8')
        for name in ('Mesa', 'LLVM'):
            (version,) = set(re.findall(rf'{name} (\d+(?:\.\d+)+)'.encode(), inside))
            assert f'{name} {version.decode()}' in text
    assert 'OpenSSL' in notices and 'licenses/MESA-LLVM.txt' in notices


def test_the_fonts_the_icons_and_their_licences_go_into_the_packaged_app():
    """In the same folders as in the project: the code looks for them there."""
    shipped = {f'{folder}/{Path(source).name}' for source, folder in recipe.licence_datas()}
    for path in [*fonts.FOLDER.glob('*.ttf'), *fonts.FOLDER.glob('*OFL.txt'), *icons.FOLDER.glob('*.svg'),
                 *icons.FOLDER.parent.glob('*.svg'), icons.FOLDER.parent / 'PHOSPHOR-LICENSE.txt']:
        assert path.relative_to(ROOT).as_posix() in shipped, path
    assert len(list(fonts.FOLDER.glob('*OFL.txt'))) == 2
    notices = (ROOT / 'THIRD-PARTY-NOTICES.md').read_text(encoding='utf-8')
    assert all(name in notices for name in (fonts.SANS, fonts.MONO, 'Phosphor'))


# ----- every shipped library's licence text -----
def test_every_library_the_app_needs_is_in_the_licence_list():
    """A library added to requirements.txt must get its licence text packaged (and a line in the notices)."""
    listed = {canonicalize_name(name) for name in recipe.LICENCE_LIBRARIES}
    needed = {canonicalize_name(Requirement(line).name) for line in requirement_lines(ROOT / 'requirements.txt')}
    needed -= {'pytest', 'pytest-qt'}                                  # tests only, not in the app
    assert needed <= listed, needed - listed
    assert {'pyside6-essentials', 'pyside6-addons', 'shiboken6', 'pyinstaller'} <= listed   # what they pull in
    notices = (ROOT / 'THIRD-PARTY-NOTICES.md').read_text(encoding='utf-8')
    assert all(word in notices for word in ('PySide6_Essentials', 'PySide6_Addons', 'PyInstaller', 'dist-info'))
    spec = (ROOT / 'packager' / 'video_multitool.spec').read_text(encoding='utf-8')
    assert 'recipe.library_licence_datas()' in spec
    assert 'built_licence_problems' in (ROOT / 'packager' / 'build.py').read_text(encoding='utf-8')


def test_the_recipe_collects_a_licence_text_for_every_installed_library():
    """PyInstaller itself is only in the build's own environment, so it is left out here; a build covers it."""
    names = tuple(name for name in recipe.LICENCE_LIBRARIES if name != 'pyinstaller')
    datas = recipe.library_licence_datas(names)
    for name in names:
        key = canonicalize_name(name).replace('-', '_')
        mine = [(Path(src), dest) for src, dest in datas
                if dest.split('/')[0].lower().replace('-', '_').startswith(key + '_')
                and dest.split('/')[0].endswith('.dist-info')]
        wanted = ('METADATA',) if name in recipe.QT_LIBRARIES else ('licen', 'copying')   # Qt: GPL text is LICENSE
        assert any(src.is_file() and (src.name.startswith('METADATA') if name in recipe.QT_LIBRARIES
                                      else src.name.lower().startswith(wanted) or 'licenses' in dest)
                   for src, dest in mine), f'{name}: no licence text collected'
    assert all(Path(src).is_file() for src, dest in datas)
    assert 'Python Software Foundation' in Path(datas[-1][0]).read_text(encoding='utf-8', errors='replace')
    assert datas[-1][1] == recipe.PYTHON_LICENCE_FOLDER


def test_the_recipe_refuses_a_library_without_a_licence_text(monkeypatch):
    """The build must stop, not ship a download without the text."""
    from importlib import metadata
    with pytest.raises(recipe.LicenceMissing, match='not installed'):
        recipe.library_licence_datas(('no-such-library-xyz',))

    class NoLicence:
        version = '1.0'
        files = [metadata.PackagePath('thing-1.0.dist-info/METADATA'), metadata.PackagePath('thing-1.0.dist-info/RECORD')]

        def locate_file(self, entry):
            return Path('nowhere') / entry
    monkeypatch.setattr(metadata, 'distribution', lambda name: NoLicence())
    with pytest.raises(recipe.LicenceMissing, match='no licence file'):
        recipe.library_licence_datas(('thing',))


def test_a_finished_build_is_checked_for_its_licence_files(tmp_path):
    """What ``packager/build.py`` runs on the built folder: the app's licence files, Python's, one per library."""
    folder = tmp_path / 'data'
    assert len(recipe.built_licence_problems(folder)) == len(recipe.LICENCE_FILES) + 1 + len(recipe.LICENCE_LIBRARIES)
    for name in recipe.LICENCE_FILES:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(b'x')
    (folder / recipe.PYTHON_LICENCE_FOLDER).mkdir(parents=True)
    (folder / recipe.PYTHON_LICENCE_FOLDER / 'LICENSE.txt').write_bytes(b'x')
    for name in recipe.LICENCE_LIBRARIES:
        info = folder / f'{name.lower()}-1.2.3.dist-info'
        (info / 'licenses').mkdir(parents=True)
        (info / 'licenses' / 'LICENSE').write_bytes(b'x')
        (info / 'METADATA').write_bytes(b'x')
    assert recipe.built_licence_problems(folder) == []
    licence = folder / 'pyinstaller-1.2.3.dist-info' / 'licenses' / 'LICENSE'
    licence.unlink()
    assert [m.split(' ')[0] for m in recipe.built_licence_problems(folder)] == ['pyinstaller']
    licence.write_bytes(b'x')
    # one part of PySide6 is not taken for the other
    shutil.rmtree(folder / 'pyside6_addons-1.2.3.dist-info')
    assert [m.split(' ')[0] for m in recipe.built_licence_problems(folder)] == ['PySide6_Addons']
    # Qt's packages may carry no licence file (the Mac wheels): the GPL text in LICENSE covers them
    (folder / 'pyside6_addons-1.2.3.dist-info').mkdir()
    (folder / 'pyside6_addons-1.2.3.dist-info' / 'METADATA').write_bytes(b'x')
    assert recipe.built_licence_problems(folder) == []
    # a part that was to be left out is in there after all
    (folder / 'setuptools').mkdir()
    (problem,) = recipe.built_licence_problems(folder)
    assert 'setuptools' in problem
