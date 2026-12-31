"""Timing probe for Video Multitool: writes JSON lines (times since 1970) to $PROBE_LOG. Python loads this file by itself when its folder
is on PYTHONPATH. Not part of the app."""
import importlib.abc
import importlib.machinery
import json
import os
import sys
import threading
import time

LOG = os.environ.get('PROBE_LOG')
_lock = threading.Lock()


def ev(name, **more):
    with _lock, open(LOG, 'a', encoding='utf-8') as out:
        out.write(json.dumps({'t': time.time(), 'ev': name, 'pid': os.getpid(), **more}) + '\n')


def before(owner, name, word):
    """Note ``word`` each time this function is called."""
    real = getattr(owner, name)

    def noted(*args, **more):
        ev(word)
        return real(*args, **more)
    setattr(owner, name, noted)


def around(owner, name, first, last):
    real = getattr(owner, name)

    def noted(*args, **more):
        ev(first)
        try:
            return real(*args, **more)
        finally:
            ev(last)
    setattr(owner, name, noted)


def patch_single(module):
    add = module.Incoming.add

    def noted(self, paths, *rest, **more):
        paths = list(paths)
        if paths:
            ev('arrived')
        return add(self, paths, *rest, **more)
    module.Incoming.add = noted


def patch_window(module):
    around(module.MainWindow, 'show', 'window_begins_to_show', 'window_shown')
    before(module.MainWindow, 'open_paths', 'handed')


def patch_media(module):
    around(module, 'read', 'read_start', 'read_end')


def patch_player(module):
    around(module, '_multimedia', 'multimedia_start', 'multimedia_loaded')
    around(module.Player, 'open', 'player_open', 'player_open_done')
    before(module.Player, '_begin', 'qt_has_loaded')
    before(module.Player, 'play', 'play_called')
    arrived = module.Player._arrived

    def noted(self, frame):
        if self.clip is not None and frame.isValid() and self.frame is None:
            ev('first_frame')
        return arrived(self, frame)
    module.Player._arrived = noted


def patch_picture(module):
    paint, last = module.Picture._paint, [None]

    def noted(self, painter):
        paint(self, painter)
        if self._seen is not None and self.player.clip is not None and self.player.clip is not last[0]:
            last[0] = self.player.clip
            ev('first_picture')
    module.Picture._paint = noted


PATCHES = {'app.single': patch_single, 'app.window': patch_window, 'core.media': patch_media, 'core.playback.player': patch_player,
           'core.playback.picture': patch_picture}


class Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name not in PATCHES:
            return None
        spec = importlib.machinery.PathFinder.find_spec(name, path)
        if spec is None:
            return None
        load, patch = spec.loader.exec_module, PATCHES[name]

        def exec_module(module):
            load(module)
            patch(module)
        spec.loader.exec_module = exec_module
        return spec


if LOG:
    ev('python_up')
    sys.meta_path.insert(0, Finder())
