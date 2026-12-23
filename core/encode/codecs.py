"""Encoder options: software for everything, graphics cards for quality-based H.264 and HEVC."""
from __future__ import annotations

import sys

SOFTWARE = {'h264': 'libx264', 'hevc': 'libx265', 'av1': 'libsvtav1', 'vp9': 'libvpx-vp9'}
_MAKERS = ('videotoolbox',) if sys.platform == 'darwin' else ('nvenc', 'qsv', 'amf')
GRAPHICS = {codec: tuple(f'{codec}_{maker}' for maker in _MAKERS) for codec in ('h264', 'hevc')}

# Lower is better. The steps look about alike between the codecs.
_CRF = {'h264': {'high': 18, 'good': 21, 'small': 26}, 'hevc': {'high': 20, 'good': 24, 'small': 29},
        'av1': {'high': 24, 'good': 31, 'small': 39}, 'vp9': {'high': 24, 'good': 31, 'small': 39}}
_SPEED = {'h264': ('-preset', 'medium'), 'hevc': ('-preset', 'fast'), 'av1': ('-preset', '8'),
          'vp9': ('-deadline', 'good', '-cpu-used', '4', '-row-mt', '1')}
_GRAPHICS = {'high': 20, 'good': 24, 'small': 29}
_GRAPHICS_MAC = {'high': 70, 'good': 58, 'small': 42}       # VideoToolbox: higher is better
STRICT_KBPS = 10_000        # Wi-Fi, old TVs and USB sticks keep up with this
_STRICT = ('-profile:v', 'high')
_PASS_FILE = 'passes'       # in the workspace


def _strict(level: str) -> list[str]:
    return [*_STRICT, '-level:v', level, '-maxrate', f'{STRICT_KBPS}k', '-bufsize', f'{2 * STRICT_KBPS}k']


def tag(codec: str, container: str) -> list[str]:
    """Apple's players only open HEVC under this name."""
    return ['-tag:v:0', 'hvc1'] if codec == 'hevc' and container in ('mp4', 'mov') else []


def software(codec: str, quality: str, strict: bool) -> list[str]:
    args = ['-c:v:0', SOFTWARE[codec], *_SPEED[codec], '-crf', _CRF[codec][quality]]
    if codec == 'vp9':
        args += ['-b:v', 0]
    if codec == 'hevc':
        args += ['-x265-params', 'log-level=error']
    return args + (_strict('4.0') if strict else [])


def graphics(encoder: str, quality: str, strict: bool) -> list[str]:
    level, maker = _GRAPHICS[quality], encoder.rsplit('_', 1)[1]
    how = {'nvenc': ['-preset', 'p5', '-tune', 'hq', '-rc', 'vbr', '-cq', level, '-b:v', 0],
           'qsv': ['-preset', 'medium', '-global_quality', level],
           'amf': ['-rc', 'cqp', '-qp_i', level, '-qp_p', level],
           'videotoolbox': ['-q:v', _GRAPHICS_MAC[quality]]}[maker]
    profile = _strict('4.0') if strict else [*_STRICT] if encoder.startswith('h264') else []
    return ['-c:v:0', encoder, *how, *profile]


def passes(codec: str) -> int:
    """SVT-AV1 has no two-pass mode in ffmpeg; its one pass looks far enough ahead."""
    return 1 if codec == 'av1' else 2


def sized(codec: str, kbps: int, number: int, strict: bool) -> list[str]:
    """For a wanted size: pass ``number`` (1, 2; 0: the only one)."""
    args = ['-c:v:0', SOFTWARE[codec], *_SPEED[codec], '-b:v', f'{kbps}k']
    if codec == 'hevc':
        return args + ['-x265-params', f'log-level=error:pass={number}:stats={_PASS_FILE}.log']
    if number:
        args += ['-pass', number, '-passlogfile', _PASS_FILE]
    if codec == 'h264':
        most = min(STRICT_KBPS, 2 * kbps) if strict else 2 * kbps
        args += [*_STRICT, *(['-level:v', '4.0'] if strict else []), '-maxrate', f'{most}k', '-bufsize', f'{2 * most}k']
    return args
