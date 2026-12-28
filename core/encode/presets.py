"""Ready settings for the Convert page. Custom starts from ``CUSTOM`` and is changed with ``dataclasses.replace``."""
from __future__ import annotations

from .limits import DISCORD, MB
from .settings import FULL_HD, STRICT_FPS, Settings

SMALLER_MB = 100

PHONE = Settings(box=FULL_HD, fps=STRICT_FPS, sound_kbps=160, strict=True, stay='same')
TV = Settings(box=FULL_HD, fps=60, quality='high', sound_kbps=192, one_sound=True, stay='same')
CUSTOM = Settings()
AS_IT_IS = Settings(sound='copy', stay='only')        # only another kind of file


def smaller(megabytes: float = SMALLER_MB) -> Settings:
    """Fit under a size; the picture stays as big as that allows, and a clip that fits already stays as it is."""
    return Settings(fit_bytes=int(megabytes * MB), sound_kbps=128, stay='any')


def discord(limit: str = 'free') -> Settings:
    """``limit``: a name in ``limits.DISCORD``."""
    return Settings(fit_bytes=DISCORD[limit].target, box=FULL_HD, fps=60, sound_kbps=128)
