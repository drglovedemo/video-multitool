# Packaged app, first-time setup, updates and locked versions

How the app becomes a program that runs without Python, where ffmpeg comes from, and how versions are kept. The steps
for users are in README.md.

## 1. Python and package versions

- `.python-version` holds the one Python version for Windows, the Mac and GitHub.
- `requirements.txt` says what the app needs and why; `requirements-lock.txt` pins every package at the versions tested
  together. Installs use the lock: `python -m pip install -r requirements-lock.txt`.
- `packager/requirements-build.txt` is the lock plus PyInstaller and its helpers.
- Only `PySide6_Essentials` and `PySide6_Addons` are used, not the package `PySide6` (it adds a web browser and more).

To raise a version: make a fresh environment with the pinned Python, install the wanted versions from `requirements.txt`
plus `pyinstaller pyinstaller-hooks-contrib`, run `python -m pip freeze`, copy the versions into both files (keep the
markers on the packages of one system). With a new PySide6, also the source addresses in `THIRD-PARTY-NOTICES.md` (a test
compares them, FFmpeg's version included). Then run the tests on both systems and one build.

## 2. Building

PyInstaller, one folder and not one file: a one-file build unpacks itself on every start. `packager/recipe.py` decides
what goes in, `packager/video_multitool.spec` is PyInstaller's recipe, `packager/build.py` runs it, checks that every
licence text is there and starts the result with its start-up check (`app/startcheck.py`, off-screen, temporary settings).

- **On GitHub:** Actions -> Build apps -> Run workflow. Both apps are under the run's Artifacts for 30 days.
- **On your computer:** `python -m pip install -r packager/requirements-build.txt`, then `python packager/build.py`. The
  result is in `dist/`.
- **Check any copy:** `python packager/check.py` (the source version) or with the path of a built app.
  It also starts the app once with each other look saved: the look must be there.

The Mac app brings the two programs of whisper.cpp for "Write from speech", since the project offers none ready for Macs:
`python packager/whisper_mac.py` builds them from the pinned source before `packager/build.py`. On Windows the app fetches the project's own build when
it is needed. Actions -> Speech -> Run workflow tries the real thing on both systems.

The Mac app is for Apple silicon and macOS 14 or newer (what PySide6 6.12 needs). It is signed ad hoc, not with an Apple
certificate, so macOS asks before the first start. The Windows app is not signed either (SmartScreen may ask).

## 3. ffmpeg

ffmpeg and ffprobe are separate programs, not part of the download: they are large, GPL-licensed, and updated on their
own. `core.proc.exe` looks at a path set in Settings, then the app's own programs folder, then PATH. If one is missing,
the setup window offers to install both into `programs` next to `settings.json` (no admin rights). It also has a row for Whisper, which is
optional, never opens the window and is fetched by the Subtitles page's own code (`tools/subtitles/extra.py`). What people read there is in
plain words; the technical reason of a failure goes to the log (`SetupFailed.detail`).

| System | Build | Checked with |
|---|---|---|
| Windows | Gyan's "full" release build from GitHub (`GyanD/codexffmpeg`), about 265 MB, 460 MB installed | the SHA-256 GitHub lists for the file |
| Windows, only if GitHub cannot be reached | gyan.dev's "essentials" release build, about 120 MB | gyan.dev's `.sha256` file |
| Mac (Apple silicon) | Martin Riedl's release build | its `.sha256` file and the signature of the developer team |

Why "full": it is the one with SVT-AV1, the fast AV1 encoder. "Essentials" has only libaom for AV1, which is much
slower. It is a fallback, because gyan.dev offers the full build only as `.7z`, which Python cannot unpack. Settings ->
Programs -> Update later replaces an essentials copy with the full build, also when both have the same version number.

An install (`app/setup/install.py`) follows the "latest" address to one exact version, reads that version's checksum,
downloads into a hidden folder inside `programs`, compares, takes only the two programs out of the zip, checks the
signature (Mac), starts each once, and only then moves them into place. If anything fails, nothing is changed.

Actions -> Setup download -> Run workflow does this for real on both systems and prints the encoders and filters found.
Run it before a release.

GitHub's test machines install ffmpeg with the same code (`app.setup.install`), so the tests run with what users get.

## 4. Updates

`app/update/` reads the releases of the repository named in `core/identity.py`, at most once a day by itself. A release
is tagged `v.<version>` and carries `Video-Multitool-<version>-windows.zip` and `Video-Multitool-<version>-mac.zip`; on
Windows the zip holds the folder `Video Multitool/`, on the Mac `Video Multitool.app`. The new copy is downloaded next
to the old one, compared with GitHub's SHA-256, started once off-screen, and swapped in after the app closes. If the new
copy does not start, the old one is put back. The source version is updated with `git pull`.

To try an update without publishing: set `VIDEO_MULTITOOL_UPDATE_SOURCE` to a folder with a `releases.json` (GitHub's
format) and the zips.

## 5. Publishing a release

1. Raise `core.__version__`, write the CHANGELOG entry (`## v.0.1.0 — date`, with that long dash), merge into `main` with green tests.
   If a page pictured in README.md looks different since the last release and its picture was not made again: `python design/preview.py`,
   look at every picture in `docs/screenshots/`, commit them.
2. Actions -> Build apps -> Run workflow on `main`; note the run's number.
3. `python packager/release.py <run number>` (needs `gh`, signed in). It checks that the build was made from the same
   files, zips, publishes `v.<version>` with the CHANGELOG entry as its text, and checks that the updater finds it.
