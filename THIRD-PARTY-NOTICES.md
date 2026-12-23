# Third-party notices

Video Multitool is free software under the **GNU General Public License, version 3 or (at your option) any later
version** (see `LICENSE`). Its source code is public at https://github.com/drglovedemo/video-multitool; anyone who
receives the packaged app can get the matching source there (each release is tagged `v.<version>`).

The packaged app (the zip on GitHub's Releases page) contains these programs and libraries. Each keeps its own licence.

| Part | Used for | Licence |
|---|---|---|
| Python | runs the app | Python Software Foundation License |
| PySide6 / Qt 6 (`PySide6_Essentials`, `PySide6_Addons`, `shiboken6`) | the windows, and playing videos | used under GPL-3.0 (offered by Qt as LGPL-3.0, GPL-2.0 or GPL-3.0) |
| FFmpeg libraries, as shipped inside Qt Multimedia | playing videos | LGPL-2.1-or-later (text in `licenses/LGPL-2.1.txt`) |
| Spline Sans, Spline Sans Mono (fonts, in `assets/fonts`) | every word and figure of the app | SIL Open Font License 1.1 (texts beside the fonts) |
| Phosphor Icons, weight regular (in `assets/icons/regular`) | every icon | MIT License (Copyright (c) 2023 Phosphor Icons; text in `assets/icons/PHOSPHOR-LICENSE.txt`) |
| PyInstaller (build tool, its small start-up program is in the app) | makes the packaged app | GPL-2.0-or-later with an exception that allows any licence for the app |

Exact versions: `requirements-lock.txt`. Each library's own licence text is in its `*.dist-info` folder inside the
app (Windows: `_internal`; Mac: `Contents/Resources`): `PySide6_Essentials`, `PySide6_Addons`, `shiboken6` and
`pyinstaller`. Python's own licence is `licenses/python/LICENSE.txt` in the same place. The Qt packages carry at most
Qt's commercial-licence placeholder: Qt is used here under the GPL-3.0, whose text is `LICENSE`. The build stops if any
of these texts is missing (`packager/recipe.py`, `packager/build.py`).

**Source code of the libraries in the app.** Used unchanged, as their makers publish them:

- Qt 6.12.1: https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz
- PySide6 and shiboken6 6.12.1:
  https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz
- FFmpeg 9.0.2, the version inside Qt Multimedia: https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz

FFmpeg's libraries are separate files in the app's `PySide6` folder, so they can be replaced with your own build of the same version.

**Not part of the app.** The programs `ffmpeg` and `ffprobe` are not in the zip. On first start the app downloads them from
their publishers into its own folder (`docs/packaging.md`); they stay under their own licence (GPL-3.0-or-later for those
builds).
