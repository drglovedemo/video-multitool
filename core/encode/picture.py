"""The picture: its size, frame rate and colours, and the ffmpeg filters that get it there."""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from ..media import VideoTrack

_USUAL_RATES = tuple(Fraction(n, d) for n, d in ((24000, 1001), (24, 1), (25, 1), (30000, 1001), (30, 1), (50, 1),
                                                 (60000, 1001), (60, 1)))
_CLOSE = 0.025                      # a varying rate this near a usual one (as a share) was meant to be that one
_ASSUMED_FPS = Fraction(30)         # for a file that does not say
_HD_WIDTH, _HD_HEIGHT = 1280, 720       # from here on untagged colours are taken for HD (bt709), as players do
_MATRICES = {'bt709': 'bt709', 'smpte170m': 'smpte170m', 'bt470bg': 'bt470bg', 'smpte240m': 'smpte240m', 'fcc': 'fcc',
             'bt2020nc': 'bt2020nc', 'bt2020c': 'bt2020c'}
_SCALE_NAMES = {'bt470bg': 'bt601', 'smpte170m': 'bt601', 'bt2020nc': 'bt2020', 'bt2020c': 'bt2020'}     # as ``scale`` says it
_DOLBY_ONLY = 5             # this Dolby Vision profile has no normal picture underneath


# ----- size and frame rate -----

def even(size: float) -> int:
    return max(2, int(size) // 2 * 2)


def fitted(size: tuple[int, int], box: tuple[int, int] | None) -> tuple[int, int]:
    """The size inside ``box`` (longest, shortest side), never bigger than before, in even numbers as encoders need."""
    width, height = size
    if box is not None:
        shrink = min(1.0, max(box) / max(size), min(box) / min(size))
        if shrink < 1:
            width, height = (min(round(side * shrink / 2) * 2, max(box)) for side in size)
    return even(width), even(height)


def steady_rate(video: VideoTrack) -> Fraction:
    """The constant frame rate to make. One that varies (phones, screen recordings) becomes the usual one it is close to,
    else 30 or 60, so no movement is lost."""
    fps = video.fps or _ASSUMED_FPS
    if not video.variable:
        return fps
    nearest = min(_USUAL_RATES, key=lambda rate: abs(rate - fps))
    if abs(nearest - fps) <= nearest * Fraction(_CLOSE):
        return nearest
    return next((Fraction(rate) for rate in (30, 60) if rate > fps), Fraction(round(fps)))


def limited_rate(fps: Fraction, most: float | None) -> Fraction:
    """At most ``most``, by leaving out pictures evenly: 60 → 30, 50 → 25 (50 → 30 would stutter)."""
    if most is None or fps <= Fraction(most) * Fraction(1001, 1000):
        return fps
    return fps / math.ceil(fps / Fraction(most) / Fraction(1001, 1000))


# ----- colours -----

@dataclass(frozen=True)
class Colours:
    """How the finished file describes its colours, and the filters that convert to them (none: only the numbers' form)."""
    matrix: str
    primaries: str
    transfer: str
    convert: tuple[str, ...] = ()
    source_matrix: str = ''

    def tags(self) -> str:
        return f'setparams=colorspace={self.matrix}:color_primaries={self.primaries}:color_trc={self.transfer}:range=tv'


def _known(value, otherwise: str) -> str:
    return otherwise if value in (None, '', 'unknown', 'reserved', 'unspecified') else value


def only_dolby_vision(stream: dict) -> bool:
    return any(side.get('dv_profile') == _DOLBY_ONLY for side in stream.get('side_data_list') or ())


def colours(video: VideoTrack, stream: dict, keep_wide: bool) -> Colours:
    """``keep_wide``: the result can hold HDR and wide colours as they are; else they become normal ones (bt709)."""
    sides = video.coded_width, video.coded_height
    hd = max(sides) >= _HD_WIDTH or min(sides) >= _HD_HEIGHT
    usual = 'bt709' if hd or stream.get('color_space') == 'gbr' else 'smpte170m'
    wide = bool(video.hdr) or stream.get('color_primaries') == 'bt2020'
    if wide:
        usual = 'bt2020nc'
    source = _MATRICES.get(stream.get('color_space'), usual)
    transfer = _known(stream.get('color_transfer'), 'bt709' if wide or source == 'bt709' else 'smpte170m')
    if wide and not keep_wide:
        return Colours('bt709', 'bt709', 'bt709', _to_normal(source, transfer, bool(video.hdr)), source)
    primaries = _known(stream.get('color_primaries'), 'bt2020' if wide else source if source != 'bt2020c' else 'bt2020')
    return Colours(source, primaries, transfer, (), source)


def _to_normal(matrix: str, transfer: str, hdr: bool) -> tuple[str, ...]:
    """HDR brings white paper at 203 nits: that becomes a bright but not blinding white here, and highlights up to about
    1000 nits still differ. Darker parts keep their brightness."""
    # HLG: how bright a screen shows a spot depends on its brightness; the quick way ("agamma") does it for each colour, too strong
    exact = ':agamma=0' if transfer == 'arib-std-b67' else ''
    begin = f'zscale=min={matrix}:pin=bt2020:tin={transfer}:t=linear:npl=203{exact},format=gbrpf32le,zscale=p=bt709'
    end = 'zscale=t=bt709:m=bt709:r=tv,format=yuv420p'
    return (begin, 'tonemap=tonemap=mobius:param=0.3:desat=0:peak=5', end) if hdr else (begin, end)


# ----- the filters -----

@dataclass(frozen=True)
class Look:
    """The finished picture."""
    size: tuple[int, int]
    fps: Fraction
    pixels: str
    colours: Colours


@dataclass(frozen=True)
class Window:
    """The part to keep, in the time of what ffmpeg reads: from ``begin`` s, ``pictures`` pictures (None: all). It begins with the
    picture on the screen at that moment: the last one that is read before it."""
    begin: float = 0.0
    pictures: int | None = None


def filters(video: VideoTrack, look: Look, window: Window, extra: tuple[str, ...],
            extra_size: tuple[int, int] | None) -> str:
    """ffmpeg has turned the picture upright before this chain."""
    chain = []
    if window.begin:
        chain.append(f'setpts=PTS-{window.begin:.6f}/TB')       # what came up before the mark gets a time below 0 ...
    if video.interlaced:
        chain.append('bwdif=mode=send_frame:parity=auto:deint=interlaced')
    chain.append(f'fps={look.fps}:start_time=0')                # ... of which this keeps the last one
    if window.pictures is not None:
        chain.append(f'trim=end_frame={window.pictures}')
    if extra:
        if not video.square:
            chain += [f'scale={video.width}:{video.height}', 'setsar=1']
        size = extra_size or (video.width, video.height)
        chain += [*look.colours.convert, *extra, _scale(look, not look.colours.convert, size)]
    else:
        shown = (video.width, video.height) if video.square else None
        chain += [_scale(look, True, shown), *look.colours.convert]
    return ','.join([*chain, f'format={look.pixels}', 'setsar=1', look.colours.tags()])


def _scale(look: Look, from_source: bool, size: tuple[int, int] | None) -> str:
    """To the finished size; a picture one line too big for an even number loses that line instead of its sharpness."""
    width, height = look.size
    if size is not None and (even(size[0]), even(size[1])) == look.size:
        cut = f'crop={width}:{height}:0:0,' if size != look.size else ''
    else:
        cut = ''
    if not from_source:
        return f'{cut}scale={width}:{height}'
    matrix = look.colours.source_matrix
    name = _SCALE_NAMES.get(matrix, matrix)
    return f'{cut}scale={width}:{height}:in_color_matrix={name}:out_color_matrix={name}:out_range=tv'
