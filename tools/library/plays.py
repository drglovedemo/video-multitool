"""What is inside a file in everyday words, and why it may not play on a phone or a TV. No Qt widgets.

The rules are about devices in general (an ordinary phone of the last ten years, a TV with a USB stick), so the answer is "may
not play", never "does not".
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from . import texts

# Names of codecs: the same in every language.
CODECS = {'h264': 'H.264', 'hevc': 'H.265', 'av1': 'AV1', 'vp9': 'VP9', 'vp8': 'VP8', 'mpeg4': 'MPEG-4', 'msmpeg4v3': 'DivX 3',
          'msmpeg4v2': 'MPEG-4 v2', 'mpeg2video': 'MPEG-2', 'mpeg1video': 'MPEG-1', 'prores': 'ProRes', 'dnxhd': 'DNxHD', 'mjpeg': 'Motion JPEG',
          'wmv1': 'WMV 7', 'wmv2': 'WMV 8', 'wmv3': 'WMV 9', 'vc1': 'VC-1', 'flv1': 'Flash Video', 'vp6f': 'VP6', 'theora': 'Theora',
          'h263': 'H.263', 'dvvideo': 'DV', 'ffv1': 'FFV1', 'rawvideo': 'RAW', 'utvideo': 'Ut Video', 'cinepak': 'Cinepak',
          'aac': 'AAC', 'mp3': 'MP3', 'mp2': 'MP2', 'ac3': 'Dolby Digital (AC-3)', 'eac3': 'Dolby Digital Plus (E-AC-3)', 'dts': 'DTS',
          'truehd': 'Dolby TrueHD', 'opus': 'Opus', 'vorbis': 'Vorbis', 'flac': 'FLAC', 'alac': 'ALAC', 'wmav2': 'WMA', 'wmapro': 'WMA Pro',
          'amr_nb': 'AMR', 'amr_wb': 'AMR', 'subrip': 'SRT', 'ass': 'ASS', 'ssa': 'SSA', 'webvtt': 'WebVTT', 'mov_text': 'MP4',
          'hdmv_pgs_subtitle': 'Blu-ray', 'dvd_subtitle': 'DVD', 'dvb_subtitle': 'DVB', 'dvb_teletext': 'Teletext'}
KINDS = {'.mp4': 'MP4', '.m4v': 'MP4', '.mov': 'MOV', '.mkv': 'MKV', '.webm': 'WebM', '.avi': 'AVI', '.divx': 'AVI', '.ts': 'TS', '.mts': 'MTS',
         '.m2ts': 'M2TS', '.wmv': 'WMV', '.asf': 'WMV', '.flv': 'FLV', '.f4v': 'FLV', '.mpg': 'MPG', '.mpeg': 'MPG', '.m2v': 'MPG', '.vob': 'VOB',
         '.ogv': 'OGV', '.mxf': 'MXF', '.3gp': '3GP', '.3g2': '3GP'}
_CHANNELS = {1: 'mono', 2: 'stereo', 6: '5.1', 8: '7.1'}

_PHONE_FILES, _TV_FILES = {'MP4', 'MOV', '3GP'}, {'MP4', 'MKV', 'TS', 'MTS', 'M2TS', 'MPG'}
_PHONE_SOUND, _TV_SOUND = {'aac', 'mp3', 'amr_nb', 'amr_wb'}, {'aac', 'mp3', 'mp2', 'ac3', 'eac3'}


def codec_name(codec: str) -> str:
    if codec.startswith('pcm_'):
        return 'PCM'
    return CODECS.get(codec, codec.upper().replace('_', ' '))


def kind_name(path) -> str:
    return KINDS.get(path.suffix.lower(), path.suffix[1:].upper())


# ----- phone and TV -----

@dataclass(frozen=True)
class Answer:
    device: str                     # 'phone', 'tv'
    reasons: tuple[str, ...]        # why it may not play there; none: it should

    @property
    def fine(self) -> bool:
        return not self.reasons


def answers(clip) -> tuple[Answer, Answer]:
    return Answer('phone', tuple(_phone(clip))), Answer('tv', tuple(_tv(clip)))


def _odd_colours(video) -> bool:
    """H.264 beyond what the chips in phones and TVs show: 10 bits, or colours in more than quarter size."""
    return video.bits > 8 or not any(kind in video.pixels for kind in ('420', 'nv12', 'nv21')) and bool(video.pixels)


def _phone(clip):
    video, kind, name = clip.video, kind_name(clip.path), codec_name(clip.video.codec)
    if kind not in _PHONE_FILES:
        yield texts.WHY_FILE_PHONE.format(kind=kind)
    if video.codec in ('hevc', 'av1', 'vp9'):
        yield texts.WHY_NEW_PHONE.format(codec=name)
    elif video.codec == 'h264':
        if _odd_colours(video):
            yield texts.WHY_COLOURS
    elif video.codec not in ('h263', 'mpeg4') or kind == 'AVI':
        yield texts.WHY_CODEC_PHONE.format(codec=name)
    if max(video.width, video.height) > 4096:
        yield texts.WHY_HUGE
    yield from _either(video)
    if clip.sound is not None and clip.sound.codec not in _PHONE_SOUND:
        yield texts.WHY_SOUND_PHONE.format(codec=codec_name(clip.sound.codec))


def _tv(clip):
    video, kind, name = clip.video, kind_name(clip.path), codec_name(clip.video.codec)
    if kind not in _TV_FILES:
        yield texts.WHY_FILE_TV.format(kind=kind)
    if video.codec == 'hevc':
        yield texts.WHY_NEW_TV.format(codec=name)
    elif video.codec in ('av1', 'vp9'):
        yield texts.WHY_NEWEST_TV.format(codec=name)
    elif video.codec == 'h264':
        if _odd_colours(video):
            yield texts.WHY_COLOURS
    elif video.codec not in ('mpeg2video', 'mpeg1video'):
        yield texts.WHY_CODEC_TV.format(codec=name)
    if max(video.width, video.height) > 4096:
        yield texts.WHY_HUGE
    elif max(video.width, video.height) > 1920 or min(video.width, video.height) > 1088:
        yield texts.WHY_4K
    yield from _either(video)
    if clip.sound is not None and clip.sound.codec not in _TV_SOUND:
        yield texts.WHY_SOUND_TV.format(codec=codec_name(clip.sound.codec))


def _either(video):
    if video.fps and not video.variable and video.fps > 61:
        yield texts.WHY_FAST
    if video.hdr or video.dolby_vision:
        yield texts.WHY_HDR


# ----- what is inside -----

def rate(fps: Fraction | None) -> str:
    return f'{float(fps):.2f}'.rstrip('0').rstrip('.') if fps else ''


def video_line(clip) -> str:
    video = clip.video
    parts = [codec_name(video.codec), f'{video.width} × {video.height}']
    if video.fps:
        parts.append(texts.ABOUT_RATE.format(rate=rate(video.fps)) if video.variable else texts.RATE.format(rate=rate(video.fps)))
    if video.bits > 8:
        parts.append(texts.BITS.format(bits=video.bits))
    if video.dolby_vision:
        parts.append('Dolby Vision')
    elif video.hdr:
        parts.append('HDR10' if video.hdr == 'pq' else 'HLG')
    if video.interlaced:
        parts.append(texts.INTERLACED)
    if video.rotation:
        parts.append(texts.TURNED.format(degrees=video.rotation))
    return ', '.join(parts)


def sound_line(track) -> str:
    channels = _CHANNELS.get(track.channels) or texts.CHANNELS.format(count=track.channels)
    return ', '.join(filter(None, (language(track.language), codec_name(track.codec), channels, track.title)))


def subtitle_line(track) -> str:
    return ', '.join(filter(None, (language(track.language), codec_name(track.codec), '' if track.text else texts.AS_PICTURES,
                                   track.title)))


def language(code: str) -> str:
    """The language's name in the language of the app, else its own name, else its code."""
    from PySide6.QtCore import QLocale
    if not code or code.lower() in ('und', 'zxx', 'mis', 'mul'):
        return ''
    found = QLocale.codeToLanguage(code.replace('_', '-').split('-')[0].lower())
    if found in (QLocale.Language.AnyLanguage, QLocale.Language.C):
        return code
    short = QLocale.languageToCode(found)
    return texts.LANGUAGES.get(short) or QLocale(found).nativeLanguageName() or QLocale.languageToString(found)
