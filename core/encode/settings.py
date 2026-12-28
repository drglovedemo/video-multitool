"""What a page asks for."""
from __future__ import annotations

from dataclasses import dataclass

# The kinds of file and what each can hold here, the most widely playable first.
FORMATS = {'mp4': ('h264', 'hevc'), 'mov': ('h264', 'hevc'), 'mkv': ('h264', 'hevc', 'av1'), 'webm': ('vp9', 'av1')}
QUALITIES = ('high', 'good', 'small')
# When the clip's own picture is copied, which is quick and loses nothing, instead of being made anew:
#   'same': when it is already in the wanted form (with ``fit_bytes``: and small enough)
#   'any':  also when it is in another form that ``format`` is offered with here (H.265 instead of H.264, HDR)
#   'only': always; only the kind of file changes, and what the format cannot hold is a problem
STAYS = ('', 'same', 'any', 'only')
FULL_HD = (1920, 1080)
STRICT_FPS = 30         # the most H.264 level 4.0 allows at 1920 × 1080


@dataclass(frozen=True)
class Settings:
    format: str = 'mp4'                     # one of FORMATS
    codec: str = 'h264'                     # one the format can hold
    quality: str = 'good'                   # one of QUALITIES; not used with ``fit_bytes``
    fit_bytes: int | None = None            # the most the finished file may have
    box: tuple[int, int] | None = None      # longest and shortest side at most, whichever way the picture is turned
    fps: float | None = None                # at most
    sound: str = 'aac'                      # 'aac', 'opus', 'copy', 'none'; what the format cannot hold becomes what it can
    sound_kbps: int = 160                   # for stereo
    one_sound: bool = False                 # only the track players start with, in stereo (always so with strict, fit_bytes)
    graphics_card: bool = False
    strict: bool = False                    # the widest compatibility: H.264 High 4.0, one stereo track, 48 kHz
    start: float | None = None              # seconds; exact, to the picture
    end: float | None = None
    filters: tuple[str, ...] = ()           # more video filters; they see the upright picture with square pixels
    filtered_size: tuple[int, int] | None = None        # the picture's size after ``filters``, when they change it
    sound_filters: tuple[str, ...] = ()
    stay: str = ''                          # one of STAYS; ``fit_bytes`` alone means 'same'

    def __post_init__(self):
        if self.codec not in FORMATS.get(self.format, ()):
            raise ValueError(f'{self.format} does not hold {self.codec}')
        if self.quality not in QUALITIES or self.sound not in ('aac', 'opus', 'copy', 'none'):
            raise ValueError(f'unknown quality or sound: {self.quality}, {self.sound}')
        if self.strict and self.codec != 'h264':
            raise ValueError('strict means H.264')
        if self.stay not in STAYS:
            raise ValueError(f'unknown stay: {self.stay}')
        if self.stay == 'only' and (self.fit_bytes or self.box or self.fps or self.filters or self.sound_filters or self.start):
            raise ValueError('a picture that is not made anew cannot be changed')

    @property
    def only_main_sound(self) -> bool:
        return self.one_sound or self.strict or self.fit_bytes is not None
