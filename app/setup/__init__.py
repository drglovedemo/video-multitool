"""First-time setup and Settings → Advanced installs: finds whether ffmpeg and ffprobe are missing and installs them per
user into the app's own programs folder (``core.programs``), from their official publishers.

- ``texts.py``    every text
- ``sources.py``  where the programs come from on Windows and on a Mac with Apple silicon (no Qt)
- ``install.py``  download, checksum, unpack, signature (Mac), test start, move in (no Qt)
- ``runner.py``   runs installs as background jobs; tells the window and Settings when anything changes
- ``window.py``   the setup window: the language, light or dark (``look_step.py``), the options (``options_step.py``), the programs
"""
