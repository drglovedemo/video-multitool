# Packaged app, first-time setup, updates and locked versions

How the app becomes a program that runs without Python, where ffmpeg comes from, and how versions are kept. The steps
for users are in [the user guide](guide.md#first-start-and-updates).

## 1. Python and package versions

- `.python-version` holds the one Python version for Windows and the Mac.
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

Nothing runs on GitHub's own machines, and nothing runs by itself, neither for a push nor for a pull request (`tests/test_workflows.py`).

- **Windows, on a PC:** `python packager/windows_build.py`. It wants everything committed, builds in an environment of its own
  (`build/win-env`, exactly the locked packages) on half of the processors, runs the start-up check, looks for names of this computer in the
  app (home folder, user, computer) and writes `dist/windows-build.json`: version, git tree and a checksum of the whole folder. With
  `--anyway` it also makes a test copy of changes that are not committed; that one cannot be released.
- **The Mac, on GetMac** (getmac.io, a rented Apple silicon Mac, label `getmac`; limited minutes a month):
  `gh workflow run Mac --ref <branch> -f what=build`. The app is under the run's Artifacts for 30 days. If no machine takes the job, look on
  cloud.getmac.io whether this repository is chosen under "Connect GitHub".
- **Before PyInstaller's own preparations (Windows):** `packager/hooks/first_hand_over.py` gives a double-clicked file to the copy that is open and ends, before
  Qt is loaded. It, `app/handover.py`, `app/focus.py` and `core/system.py` import nothing slow at the top (`tests/test_open_files.py`). PyInstaller's step for
  `multiprocessing` is left out (`recipe.NEEDLESS_HOOKS`): the app uses none, and a test keeps it so.
- **By hand on either system:** `python -m pip install -r packager/requirements-build.txt`, then `python packager/build.py` (on a Mac first
  `python packager/whisper_mac.py`). The result is in `dist/`.
- **Check any copy:** `python packager/check.py` (the source version) or with the path of a built app.

The Mac app brings the two programs of whisper.cpp for "Write from speech", since the project offers none ready for Macs:
`python packager/whisper_mac.py` builds them from the pinned source before `packager/build.py`. On Windows the app fetches the project's own build when
it is needed. The workflow keeps the two programs between runs until `whisper_mac.py` or `tools/subtitles/engine.py` changes.
`gh workflow run Mac -f what=speech` tries the real thing on a Mac; on Windows it is
`python -m pytest -q --online -s tools/subtitles/tests/test_real_speech.py` (both fetch a model of 190 MB).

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
Advanced -> Update later replaces an essentials copy with the full build, also when both have the same version number.

An install (`app/setup/install.py`) follows the "latest" address to one exact version, reads that version's checksum,
downloads into a hidden folder inside `programs`, compares, takes only the two programs out of the zip, checks the
signature (Mac), starts each once, and only then moves them into place. If anything fails, nothing is changed.

`python -m pytest -q --online -s -k real_install tests/test_setup.py` does this for real, into a temporary folder, and prints the encoders
and filters found; on the Mac `gh workflow run Mac -f what=downloads`. Run both before a release.

The Mac workflow installs ffmpeg with the same code (`app.setup.install`), so its tests run with what users get. On a PC the tests use the
ffmpeg on PATH.

## 4. Updates

`app/update/` reads the releases of the repository named in `core/identity.py`, by itself as often as Settings says (`update_every`; every day if
nobody chose). A release
is tagged `v.<version>` and carries `Video-Multitool-<version>-windows.zip` and `Video-Multitool-<version>-mac.zip`; on
Windows the zip holds the folder `Video Multitool/`, on the Mac `Video Multitool.app`. The new copy is downloaded next
to the old one, compared with GitHub's SHA-256, started once off-screen, and swapped in after the app closes. If the new
copy does not start, the old one is put back. The source version is updated with `git pull`.

**By itself** (`update_then`; "Download it" if nobody chose): what the app's own look finds is made ready in a quiet job (`core/jobs.py`). A failure stands only
in Activity, and the next look tries again. When it is ready, a line above the bottom bar offers "Restart to update" (`panel.RestartLine`); nothing ever restarts
by itself. "Check for updates" only looks; "Update" stays a press.

- **Closing the app** stops it. The download stays in the temporary folder (`.Video Multitool-update-…`) with `download.json` beside it, and the next start goes on
  with it (`update_under_way`): the rest is fetched with an HTTP range, and the checksum is compared over the whole. After the start check, `ready.json` takes their place.
- **Without internet** (`prepare.only_the_line`) the part stays too, and the app goes on with it at the next look or start, until "Just tell me" or "Never" is chosen. A try that brought something never counts as failed.
- **Never by itself again** (`update_refused`): a version that was put in place and did not start, and one that was cancelled. One that fails for another reason than the
  connection or the room is tried three times (`update_tries`): each time is a whole download. "Update" still does all of them, and a newer version starts afresh.
- **Restart** first compares every file of the new copy with what was tested (`still_ready`): it may have waited for weeks. If it is not the same, it is fetched again.
- **Before anything is moved** the helper looks once more for files of the user's in the app's folder (Windows, its top level) and then changes nothing (`not-alone`).
- The temporary folder is hidden, says whose account it is (`whose`), and another account leaves it alone for 30 days.
- While the finishing step waits for the app to close (`Updates.finishing`) nothing is looked for, fetched or replaced.
- All downloads (updates, ffmpeg, Whisper) connect through `core/web.py`: a site's addresses race, and Cancel is heard in every phase.

To try an update without publishing: set `VIDEO_MULTITOOL_UPDATE_SOURCE` to a folder with a `releases.json` (GitHub's
format) and the zips.

## 5. Publishing a release

1. Raise `core.__version__`, write the CHANGELOG entry (`## v.0.1.0 — date`, with that long dash), merge into `main` with green tests.
   If a page pictured in README.md looks different since the last release and its picture was not made again: `python design/preview.py`,
   look at every picture in `docs/screenshots/`, commit them.
2. `gh workflow run Mac --ref main`: all tests on the Mac and, if they pass, the app. `gh run list -w Mac -L 1` gives the run's number. (A
   run of a branch counts too when its files are the same as `main`'s.)
3. With `main` checked out on the PC: `python packager/release.py <run number>` (needs `gh`, signed in). It refuses a run that did not test
   everything and then build, and any app made from other files (it compares git trees). It takes the Windows app that is there or builds it,
   zips, publishes `v.<version>` with the CHANGELOG entries since the last published version as its text (`--notes FILE`: with a shorter text of
   one's own, when several versions come out together), and checks that the updater finds it.

## 6. Tests

`python packager/run_tests.py` runs every test on this computer, several at a time. `python -m pytest`
still runs them all one after the other.

- **Half of a PC:** on Windows the tests and all they start, ffmpeg too, get the upper half of the processors and no more (`packager/share.py`).
- **Heaps:** the files are dealt out in heaps, the longest first; whoever is free takes the next one. A file that takes minutes runs in
  pieces (`SLOW` in the script; each run prints which files took longest). Each heap has a temporary folder of its own (TEMP, TMP, TMPDIR).
- **`@pytest.mark.alone`** is for a test that measures time against a short limit or uses the graphics card. Those run after
  the heaps, one after the other. Give a new test of that kind this mark.
- **A failure by chance:** up to five failed tests run once more on their own. If they pass, the run is green and names them. A
  crash, a heap that hangs (40 minutes) or more failures are never repeated.
- **Only some:** `python packager/run_tests.py tests/test_media.py tools/trim`. On the Mac:
  `gh workflow run Mac --ref <branch> -f what=tests -f only="tests/test_media.py tools/trim"`. Such a run is never enough for a release.
- **Not covered on Windows:** the real Recycle Bin (`tests/test_originals.py`): that test runs only on the rented Mac.
