# Run Video Multitool from source

For everyone who wants to change the code. The ready-made app needs none of this:
[download it](https://github.com/drglovedemo/video-multitool/releases/latest).

[Windows](#setup-windows) · [Mac](#setup-mac) · [Start](#start) · [Tests](#tests) · [Build the app](#build-the-app)

## Setup (Windows)

1. Install **Python 3.15** from [python.org](https://www.python.org/downloads/) (the version in [`.python-version`](../.python-version)).
2. Get the project: `git clone https://github.com/drglovedemo/video-multitool`, or on [its GitHub page](https://github.com/drglovedemo/video-multitool)
   **Code → Download ZIP** and extract it.
3. Open PowerShell in the project folder and create its private Python environment:
   ```powershell
   py -3.15 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
   ```
   `requirements-lock.txt` installs exactly the versions that were tested together, only for this project.
4. Make the double-click shortcuts, in the project folder and on the Desktop:
   ```powershell
   .\.venv\Scripts\python.exe -m app.shortcut --desktop
   ```

The video engine (ffmpeg) is installed by the app itself: its setup window offers it. The tests use the ffmpeg on PATH, so for them
install it once:

```powershell
winget install Gyan.FFmpeg
```

Then close and reopen PowerShell. If you move or rename the project folder or recreate `.venv`, make the shortcuts again.

## Setup (Mac)

1. Install **Python 3.15** from [python.org](https://www.python.org/downloads/), or with [Homebrew](https://brew.sh/): `brew install python@3.15`.
   For the tests, also `brew install ffmpeg`.
2. Get the project: `git clone https://github.com/drglovedemo/video-multitool`, or download the ZIP from
   [its GitHub page](https://github.com/drglovedemo/video-multitool) and open it.
3. In Terminal, go to the project folder and run:
   ```bash
   python3.15 -m venv .venv
   .venv/bin/python -m pip install -r requirements-lock.txt
   .venv/bin/python -m app.shortcut --desktop
   ```
   The last line makes **Video Multitool.app**, in the project folder and on the Desktop.

## Start

Double-click the **Video Multitool** shortcut (Mac: **Video Multitool.app**), or run it from the project folder:

```powershell
.\.venv\Scripts\python.exe run.pyw
```

On a Mac: `.venv/bin/python run.pyw`.

After you get a newer version with `git pull`, run the `pip install` line once more. Without it, a page that needs a new part says that it
could not be loaded. The app from source and the downloaded app use the same settings and output folder.

## Tests

In the app: **Settings → Advanced → Run tests**. Or from the project folder:

```powershell
.\.venv\Scripts\python.exe packager\run_tests.py
```

That runs everything, several parts at a time, on half of the computer; it takes a while (`python -m pytest -q` runs them one after the
other instead). For one file:
`.\.venv\Scripts\python.exe -m pytest tests\test_version.py -q`. On a Mac, use `.venv/bin/python` and `/`.

Tests open no window and use no sound device, make their own small videos, and never touch your settings. Tests that use the internet run
only with `--online`.

Nothing is tested or built on GitHub's own machines, and nothing runs by itself after a push. Windows is tested and built on a PC. The Mac is
tested and built only on request, with the workflow [`mac.yml`](../.github/workflows/mac.yml) started by hand on a rented Mac:

```powershell
gh workflow run Mac --ref <branch> -f what=build
```

## Build the app

On Windows, with everything committed:

```powershell
.\.venv\Scripts\python.exe packager\windows_build.py
```

By hand, on either system (on a Mac first run `packager/whisper_mac.py`, which builds the speech programs):

```powershell
.\.venv\Scripts\python.exe -m pip install -r packager\requirements-build.txt
.\.venv\Scripts\python.exe packager\build.py
```

The result is in `dist/`. Publishing a release and how updates work: [packaging.md](packaging.md). How the code is built:
[ARCHITECTURE.md](../ARCHITECTURE.md).
