"""Sample videos for the pictures of the app: the clips in ``design/footage`` (not in git) under everyday names, or, where they are
missing, plain ones made with ffmpeg."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

FOOTAGE = Path(__file__).resolve().parent / 'footage'
NAMES = {'coast': 'Cape Kiwanda drone.webm', 'skate': 'Downhill slides.webm', 'pancakes': 'Poffertjes.webm',
         'kayak': 'Kayak weekend on the Soča, part 1, both cameras, colour corrected, final version (with the good sound from Sunday), '
                  'full length for the club evening.webm',
         'fireworks': 'VID_20260217_213044.webm'}


def samples(temp: Path) -> list[Path]:
    folder = temp / 'samples'
    folder.mkdir(exist_ok=True)
    made = []
    for key, name in NAMES.items():
        target, source = folder / name, next(FOOTAGE.glob(f'{key}.*'), None)
        if not target.exists() and source is not None:
            try:
                os.link(source, target)
            except OSError:
                shutil.copyfile(source, target)
        elif not target.exists():
            from conftest import make_clip
            target = target.with_suffix('.mp4')
            make_clip(target, seconds=6, size=(90, 160) if key == 'fireworks' else (160, 90))
        made.append(target)
    return made


def wait_for_frames(seconds: float = 60):
    """Until the strips on the screen have all their pictures."""
    from core import strip
    wait_for(lambda: False, 0.3)            # painting is what asks for them
    wait_for(lambda: not strip._queue._threads, seconds)


def wait_for(condition, seconds: float = 60):
    """Let the app work until ``condition()`` holds."""
    import time

    from PySide6.QtWidgets import QApplication
    end = time.monotonic() + seconds
    while not condition() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.01)
