"""Making video files with ffmpeg (docs/contracts/encode.md). No Qt.

``plan`` decides (pure), ``make`` does it: encode in a workspace, check the result, publish. ``presets`` holds the ready
settings, ``limits`` other people's size limits, ``cut`` lossless cutting.
"""
from .checks import check
from .engine import Engine, engine
from .make import Made, make
from .plan import Plan, plan
from .problems import CannotFit, Damaged, TooShort
from .run import run
from .settings import Settings

__all__ = ['CannotFit', 'Damaged', 'Engine', 'Made', 'Plan', 'Settings', 'TooShort', 'check', 'engine', 'make',
           'plan', 'run']
