"""The Mac app's icon: a layered one, so that macOS gives it its own glass, light and dark, clear and tinted looks.

    python packager/mac_icon.py                  writes the design, assets/mac-icon/AppIcon.icon (any computer)
    python packager/mac_icon.py --compile        also makes Assets.car, AppIcon.icns and made.json (a Mac with Xcode 26 or newer)
    python packager/mac_icon.py --looks FOLDER   pictures of every look, as Apple's tools and macOS itself draw them (the same Mac)

The results are in git beside the design, so a normal build, also on a Mac without Xcode, only copies them (packager/video_multitool.spec,
app/shortcut.py). After a change here compile again: ``gh workflow run Mac --ref <branch> -f what=icon`` gives the files and the pictures.
Assets.car is for macOS 26 and newer, AppIcon.icns for older ones. The Windows icon and the logo in the app: core/theme.py.
"""
from __future__ import annotations

import hashlib
import json
import plistlib
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import hidden  # noqa: E402

FOLDER = Path(__file__).resolve().parent.parent / 'assets' / 'mac-icon'
SOURCE = FOLDER / 'AppIcon.icon'
MADE, PAPER = ('Assets.car', 'AppIcon.icns'), FOLDER / 'made.json'      # the paper says from which design they were made
OLDEST_MACOS = '14.0'
LOOKS, SIZES = ('Default', 'Dark', 'ClearLight', 'ClearDark', 'TintedLight', 'TintedDark'), (16, 32, 64, 128, 256, 512, 1024)

# The logo's four frames on Apple's canvas of 1024, a little wider apart than in the logo so that they stay four at 16 px. The system
# cuts the outer shape and adds edge light, shadow and glass, so none of these is drawn here.
SIDE, GAP, LINE, CORNER = 292, 88, 60, 58
NEAR = 512 - GAP // 2 - SIDE
FAR = 512 + GAP // 2
GROUND = ('#f8f8f8', '#c6c6c6'), ('#303030', '#0a0a0a')     # from top to bottom: light, dark
# light, dark, clear and tinted (macOS makes those from the brightness)
INK = '#161616', '#f2f2f2', '#ffffff'
GREY = '#747474', '#8c8c8c', '#8c8c8c'


def colour(text: str) -> str:
    return 'srgb:' + ','.join(f'{int(text[at:at + 2], 16) / 255:.5f}' for at in (1, 3, 5)) + ',1.00000'


def frame(x: int, y: int, inset: int = 0) -> str:
    """A square with round corners as a path; with ``inset`` the smaller one inside it."""
    side, corner = SIDE - 2 * inset, max(14, CORNER - inset)
    straight, x = side - 2 * corner, x + inset
    arc = f'a{corner} {corner} 0 0 1 '
    return (f'M{x + corner} {y + inset}h{straight}{arc}{corner} {corner}v{straight}{arc}{-corner} {corner}'
            f'h{-straight}{arc}{-corner} {-corner}v{-straight}{arc}{corner} {-corner}z')


# From front to back: the frame being worked on, the two that are done, the one still to come. Name: path, colours, shadow, see-through.
LAYERS = {'now': (frame(NEAR, FAR) + frame(NEAR, FAR, LINE), INK, 1.0, 0.2),
          'done': (frame(NEAR, NEAR) + frame(FAR, NEAR), INK, 0.5, 0.2),
          'next': (frame(FAR, FAR), GREY, 0.3, 0.3)}


def files() -> dict[str, str]:
    """The Icon Composer document: file name → text."""
    def ground(pair):
        return {'linear-gradient': [colour(one) for one in pair], 'orientation': {'start': {'x': 0.5, 'y': 0}, 'stop': {'x': 0.5, 'y': 1}}}

    def group(name, colours, shadow, clear):
        fills = [{'value': {'solid': colour(colours[0])}}, {'appearance': 'dark', 'value': {'solid': colour(colours[1])}},
                 {'appearance': 'tinted', 'value': {'solid': colour(colours[2])}}]
        return {'layers': [{'name': name, 'image-name': f'{name}.svg', 'glass': True, 'fill-specializations': fills}],
                'lighting': 'individual', 'specular': True, 'shadow': {'kind': 'neutral', 'opacity': shadow},
                'translucency': {'enabled': True, 'value': clear}}
    document = {'fill-specializations': [{'value': ground(GROUND[0])}, {'appearance': 'dark', 'value': ground(GROUND[1])}],
                'groups': [group(name, *rest) for name, (_path, *rest) in LAYERS.items()],
                'supported-platforms': {'squares': ['macOS']}}
    drawings = {f'Assets/{name}.svg': '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">'
                f'<path fill="#ffffff" fill-rule="evenodd" d="{path}"/></svg>\n' for name, (path, *_rest) in LAYERS.items()}
    return {'icon.json': json.dumps(document, indent=2) + '\n', **drawings}


def write() -> None:
    for name, text in files().items():
        path = SOURCE / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())


def paper() -> dict[str, str]:
    """Checksums of the design as it is in this file and of the ready-made files as they lie there."""
    design = json.dumps(files(), sort_keys=True).encode()
    return {'design': hashlib.sha256(design).hexdigest(),
            **{name: hashlib.sha256((FOLDER / name).read_bytes()).hexdigest() for name in MADE}}


# ---------- on a Mac with Xcode ----------

def run(*args) -> str:
    done = hidden.run([str(arg) for arg in args], capture_output=True, text=True)
    if done.returncode:
        sys.exit(f'{args[0]} failed:\n{done.stdout}\n{done.stderr}')
    return done.stdout


def draw(look: str, side: int, picture: Path) -> None:
    """One look, drawn by the program inside Apple's Icon Composer."""
    tools = Path(run('xcode-select', '-p').strip()).parent
    run(tools / 'Applications' / 'Icon Composer.app' / 'Contents' / 'Executables' / 'ictool', SOURCE, '--export-image', '--output-file', picture,
        '--platform', 'macOS', '--rendition', look, '--width', side, '--height', side, '--scale', 1)


def compile_() -> None:
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        said = run('xcrun', 'actool', SOURCE, '--app-icon', 'AppIcon', '--platform', 'macosx', '--target-device', 'mac',
                   '--minimum-deployment-target', OLDEST_MACOS, '--compile', folder, '--output-partial-info-plist', folder / 'part.plist')
        for name in MADE:
            if not (folder / name).is_file():
                sys.exit(f'actool made no {name}:\n{said}')
            (FOLDER / name).write_bytes((folder / name).read_bytes())
        large_sizes(folder)
    PAPER.write_bytes((json.dumps(paper(), indent=2) + '\n').encode())


def large_sizes(folder: Path) -> None:
    """actool's .icns ends at 256 px and has no 64: older macOS would blow up or shrink another one. Icon Composer draws the rest."""
    icons = folder / 'AppIcon.iconset'
    run('iconutil', '-c', 'iconset', FOLDER / 'AppIcon.icns', '-o', icons)
    for name, canvas in (('icon_32x32', 32), ('icon_32x32@2x', 64), ('icon_256x256', 256), ('icon_256x256@2x', 512), ('icon_512x512', 512),
                         ('icon_512x512@2x', 1024)):
        picture = icons / f'{name}.png'
        draw('Default', round(canvas * 824 / 1024), picture)        # Apple's grid: the shape is 824 of 1024
        run('sips', '--padToHeightWidth', canvas, canvas, picture)
    run('iconutil', '-c', 'icns', icons, '-o', FOLDER / 'AppIcon.icns')


def looks(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for look in LOOKS:
        for side in SIZES:
            draw(look, side, folder / f'{look}-{side}.png')
    run('iconutil', '-c', 'iconset', FOLDER / 'AppIcon.icns', '-o', folder / 'older.iconset')
    with tempfile.TemporaryDirectory() as temp:         # an app with nothing but this icon, to ask macOS itself
        contents = Path(temp) / 'Icon.app' / 'Contents'
        (contents / 'Resources').mkdir(parents=True)
        (contents / 'MacOS').mkdir()
        (contents / 'MacOS' / 'Icon').write_bytes(b'#!/bin/sh\n')
        (contents / 'MacOS' / 'Icon').chmod(0o755)
        for name in MADE:
            (contents / 'Resources' / name).write_bytes((FOLDER / name).read_bytes())
        (contents / 'Info.plist').write_bytes(plistlib.dumps({
            'CFBundleName': 'Icon', 'CFBundleIdentifier': 'local.icon.look', 'CFBundleExecutable': 'Icon', 'CFBundlePackageType': 'APPL',
            'CFBundleIconFile': 'AppIcon', 'CFBundleIconName': 'AppIcon'}))
        run('swift', Path(__file__).with_name('icon_picture.swift'), contents.parent, folder)


if __name__ == '__main__':
    write()
    if '--compile' in sys.argv:
        compile_()
    if '--looks' in sys.argv:
        looks(Path(sys.argv[sys.argv.index('--looks') + 1]))
    print(f'Written: {FOLDER}')
