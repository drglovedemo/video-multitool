# PyInstaller recipe for the packaged app. Run it through packager/build.py (it makes the icons and the version
# file first); what goes in is decided in packager/recipe.py. One folder, not one file: a one-file build unpacks itself
# on every start, which would undo the fast start-up.
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
sys.path.insert(0, str(ROOT))
from packager import recipe, whisper_mac  # noqa: E402

IS_MAC = sys.platform == 'darwin'

a = Analysis([str(ROOT / 'run.pyw')], pathex=[str(ROOT)],
             hiddenimports=recipe.app_modules() + [*recipe.MEDIA_MODULES], binaries=recipe.media_binaries() + whisper_mac.binaries(),
             datas=recipe.licence_datas() + recipe.library_licence_datas() + whisper_mac.licence() + recipe.mac_icon_datas(),   # + each library's licence text
             excludes=recipe.EXCLUDES, noarchive=False,
             runtime_hooks=recipe.first_hooks())        # before PyInstaller's own, which load Qt
a.scripts = recipe.needed_scripts(a.scripts)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=recipe.NAME, console=False, upx=False,
          icon=str(recipe.MAC_ICON / 'AppIcon.icns' if IS_MAC else recipe.ICONS / 'app.ico'),
          version=None if IS_MAC else str(recipe.BUILD / 'version.txt'),
          argv_emulation=False)   # Mac: Finder's "open these files" events must reach Qt (app/single.py)
coll = COLLECT(exe, a.binaries, a.datas, name=recipe.NAME, upx=False)
if IS_MAC:
    app = BUNDLE(coll, name=f'{recipe.NAME}.app', icon=str(recipe.MAC_ICON / 'AppIcon.icns'),
                 bundle_identifier=recipe.BUNDLE_ID, version=recipe.version(), info_plist=recipe.info_plist())
