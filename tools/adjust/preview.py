"""The exact picture of the result at one moment: the same filters as the saved file, one frame. No Qt."""
from __future__ import annotations

import math

from core import frames, media, proc
from core.encode import picture, texts as encode_texts
from core.encode.engine import engine
from core.errors import ConversionError, MediaError

from . import logic

_RUN_UP, _RUN_UP_TV = 1.0, 4.0      # s: reading starts this much before, ffmpeg can land late
_LONGEST_WAIT = 60


def frame(clip: media.Clip, choices: logic.Choices, at: float, *, max_width: int, max_height: int, crop: bool = True,
          cancel=None) -> frames.Picture:
    """The result's picture for the moment ``at`` of the source (before any change of speed), fitted into the given room,
    never larger. ``crop=False``: the whole turned picture (to draw the crop on)."""
    video = clip.video
    if video is None:
        raise MediaError(encode_texts.NO_PICTURE)
    stream = next(one for one in clip.info['streams'] if one['index'] == video.index)
    colours = picture.colours(video, stream, keep_wide=False)
    if colours.convert and 'zscale' not in engine().filters:
        raise ConversionError(encode_texts.NO_HDR_FILTER)
    target = logic.result_size(clip, choices) if crop else logic.turned_size(clip, choices.turn)
    shrink = min(1.0, max_width / target[0], max_height / target[1])
    size = max(1, round(target[0] * shrink)), max(1, round(target[1] * shrink))
    extra = logic.picture_filters(clip, choices, crop=crop)
    chain = ([f'scale={video.width}:{video.height}', 'setsar=1'] if not video.square else []) + [*colours.convert, *extra]
    if crop and logic.resized(clip, choices):
        chain.append(f'scale={target[0]}:{target[1]}')      # as soft as the saved file will be
    matrix = colours.source_matrix
    name = {'bt470bg': 'bt601', 'smpte170m': 'bt601', 'bt2020nc': 'bt2020', 'bt2020c': 'bt2020'}.get(matrix, matrix)
    reads = 'bt709' if colours.convert else name
    chain += [f'scale={size[0]}:{size[1]}:in_color_matrix={reads}', 'setsar=1']
    at = max(0.0, at)
    for moment in (at, max(0.0, at - 0.5)):
        data = _one(clip, moment, chain, cancel)
        if len(data) == size[0] * size[1] * 3:
            return frames.Picture(*size, data)
    raise MediaError(encode_texts.CHECK_UNREADABLE)


def _aim(clip: media.Clip, at: float, cancel) -> float:
    """Just after the frame before the one shown at ``at``, so that the first frame from here on is that one."""
    track = clip.video
    if not frames.steady(clip):
        times = frames.frame_times(clip, at, cancel=cancel)
        shown = [time for time in times if time <= at + frames.ROUNDING] or times[:1]
        if shown:
            return (shown[-1] + shown[-2]) / 2 if len(shown) > 1 else shown[-1] - 2 * frames.ROUNDING
        if not track.fps:
            return at
    last = frames.last_moment(clip)
    number = max(0, frames.number_at(track, min(at, last) if math.isfinite(last) else at))
    return track.start + float((number - 0.5) / track.fps)


def _one(clip: media.Clip, at: float, chain: list[str], cancel) -> bytes:
    aim = _aim(clip, at, cancel)
    run_up = _RUN_UP_TV if clip.container in ('mpegts', 'mpeg') else _RUN_UP
    begin = max(0.0, aim - run_up) if clip.jumps else 0.0
    video = clip.video
    before = ['bwdif=mode=send_frame:parity=auto:deint=interlaced'] if video.interlaced else []
    filters = ','.join([*before, f'trim=start={aim + media.clip_zero(clip.info):.6f}', *chain])
    args = [proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-copyts',
            *(['-ss', f'{begin:.6f}'] if begin > 0 else []), '-i', str(clip.path), '-map', f'0:{video.index}',
            '-an', '-sn', '-dn', '-vf', filters, '-fps_mode', 'passthrough', '-frames:v', '1', '-f', 'rawvideo',
            '-pix_fmt', 'rgb24', '-']
    return proc.run(args, cancel=cancel, check=False, text=False, timeout=_LONGEST_WAIT).stdout
