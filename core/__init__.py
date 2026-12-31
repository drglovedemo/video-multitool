"""Shared base for every page of Video Multitool.

Pages import only from ``core`` (never from each other). Modules here that have no Qt imports (errors, settings, proc,
safety, media, encode) can also be used from the command line and from tests without a window.
"""

__version__ = '0.15.0'


def shown_version(version: str = __version__) -> str:
    """How a version is shown: ``v.0.1.0``."""
    return f'v.{version}'
