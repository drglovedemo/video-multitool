"""Playing a video inside a page: ``Player`` (the engine) and ``Picture`` (the widget that shows it).

QtMultimedia is loaded when a page first opens a clip, not here: the app starts faster without it.
"""
from .ahead import Ahead
from .picture import Picture
from .player import Player

__all__ = ['Ahead', 'Picture', 'Player']
