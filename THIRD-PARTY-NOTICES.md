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
| Mesa 11.2.2 with LLVM 3.6.2, as shipped with Qt (`opengl32sw.dll`; Windows app only) | drawing on a computer without a graphics driver | MIT; LLVM: University of Illinois/NCSA (texts in `licenses/MESA-LLVM.txt`) |
| OpenSSL 3 | secure downloads | Apache-2.0 (Copyright (c) The OpenSSL Project Authors; the licence text is in the `zxing_cpp-*.dist-info` folder) |
| Spline Sans, Spline Sans Mono (fonts, in `assets/fonts`) | every word and figure of the app | SIL Open Font License 1.1 (texts beside the fonts) |
| Noto Sans, seven fonts for different scripts (in `tools/subtitles/fonts`) | the letters of subtitles that are burned into a video | SIL Open Font License 1.1 (text beside the fonts) |
| Phosphor Icons, weights regular and fill (in `assets/icons/regular` and `assets/icons/fill`) | every icon but ten: `qr-code`, `image`, `eye-slash`, `palette`, `calculator`, `monitor`, `terminal`, `circle-half`, `crosshair` and `play-next` were drawn for this app in the same style | MIT License (Copyright (c) 2023 Phosphor Icons; text in `assets/icons/PHOSPHOR-LICENSE.txt`) |
| PyInstaller (build tool, its small start-up program is in the app) | makes the packaged app | GPL-2.0-or-later with an exception that allows any licence for the app |
| segno | draws QR codes | BSD-3-Clause (Copyright (c) 2016-2025 Lars Heuer) |
| zxing-cpp | reads every QR code back before it is saved | Apache-2.0; the parts compiled into it are listed below |
| Pillow | pictures: the QR code logo, the colour palette, the image converter | MIT-CMU; the libraries inside it are listed below |
| pillow-heif | reading and writing HEIC photos | BSD-3-Clause; its ready-built package is GPL-2.0-or-later as a whole, see below |
| whisper.cpp v1.9.6 (`whisper-cli`, `whisper-vad-speech-segments`; Mac app only) | "Write from speech" on the Subtitles page | MIT (Copyright (c) 2023-2026 The ggml authors); text in `licenses/whisper.cpp/WHISPER-CPP-LICENSE.txt` |

Exact versions: `requirements-lock.txt`. Each library's own licence text is in its `*.dist-info` folder inside the
app (Windows: `_internal`; Mac: `Contents/Resources`): `PySide6_Essentials`, `PySide6_Addons`, `shiboken6`,
`pyinstaller`, `segno`, `zxing_cpp`, `pillow` and `pillow_heif`. Python's own licence is `licenses/python/LICENSE.txt` in the same place. The Qt packages carry at most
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

"Write from speech", or the row "Subtitles from speech (Whisper)" in the setup window, fetches these after the person agrees, from their publishers, into the app's own folder, where the app can remove them again:

- on Windows, the programs of whisper.cpp v1.9.6, its official build b5907 (MIT, Copyright (c) 2023-2026 The ggml authors), with copies of the
  Microsoft Visual C++ runtime files that Qt for Python already brings;
- the Whisper models Small and Large v3 Turbo in whisper.cpp's format (MIT, Copyright (c) 2022 OpenAI);
- the silence detector Silero VAD v6.2.0 in the same format (MIT, Copyright (c) 2020-present Silero Team).

## Inside the QR code libraries

Some of what is compiled into these libraries is not named in their own licence texts, so it is named here.

**Inside Pillow.** Its licence file has the texts for brotli, FreeType, HarfBuzz, Little CMS, libavif, libjpeg-turbo,
libpng, libtiff, libwebp, OpenJPEG, xz and zlib-ng. This software is based in part on the work of the Independent JPEG
Group. Portions of this software are copyright (c) The FreeType Project (www.freetype.org). All rights reserved. It also
holds raqm (MIT; Copyright (c) 2015 Information Technology Authority, Copyright (c) 2016-2025 Khaled Hosny).

**Inside zxing-cpp.**

| Part | Licence | Copyright |
|---|---|---|
| libzint | BSD-3-Clause | (c) 2008-2026 Robin Stuart |
| libzueci | BSD-3-Clause | (c) 2022 gitlost |
| the UTF-8 decoder inside libzueci | MIT | (c) 2008-2009 Bjoern Hoehrmann |
| nanobind | BSD-3-Clause | (c) 2022 Wenzel Jakob |
| robin-map, inside nanobind | MIT | (c) 2017 Thibaut Goetghebuer-Planchon |

On Windows it also brings Microsoft's Visual C++ runtime (`msvcp140`), under Microsoft's terms for redistributing it.

### BSD-3-Clause (libzint, libzueci, nanobind; copyright lines above)

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the
following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following
   disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following
   disclaimer in the documentation and/or other materials provided with the distribution.
3. Neither the name of the copyright holder or project nor the names of its contributors may be used to endorse or
   promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES,
INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF
THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

### MIT (raqm, the UTF-8 decoder, robin-map; copyright lines above)

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Inside the HEIC library

`pillow-heif` itself is BSD-3-Clause (Copyright (c) 2021-2023, Pillow-Heif contributors). The ready-built package the app
contains also carries these libraries, so as a whole it is under the GPL, version 2 or later; this app passes it on under
the GPL-3.0 (`LICENSE`). Its own `*.dist-info/licenses` folder has the list it ships with.

| Part | Licence | Source code |
|---|---|---|
| libheif 1.23.7 | LGPL-3.0 | https://github.com/strukturag/libheif/tree/v1.23.7 |
| libde265 1.1.3 (reads HEVC) | LGPL-3.0 | https://github.com/strukturag/libde265/tree/v1.1.3 |
| x265 4.3 (writes HEVC) | GPL-2.0-or-later | https://github.com/Multicorewareinc/x265/tree/4.3 |
| MinGW-w64 runtime, Windows only: `libgcc`, `libstdc++` | GPL-3.0 with the GCC Runtime Library Exception | https://gcc.gnu.org |
| MinGW-w64 runtime, Windows only: `libwinpthread` | MIT and BSD-style | https://sourceforge.net/p/mingw-w64/mingw-w64/ci/master/tree/COPYING |

The LGPL-3.0 is the GPL-3.0 (`LICENSE`) with the extra permissions in `licenses/LGPL-3.0.txt`. These
libraries are separate files inside the app, so another build of them can be put in their place.
