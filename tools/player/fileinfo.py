"""File info: what is in a file, in lines to read and to copy."""
from __future__ import annotations

from core import words
from core.details import show_details

from . import texts

KEYS = 'Ctrl+I'
_CONTAINERS = {'mov': 'MP4 / MOV', 'matroska': 'Matroska (MKV / WebM)', 'mpegts': 'MPEG-TS', 'mpeg': 'MPEG', 'avi': 'AVI', 'asf': 'Windows Media (WMV / WMA)',
               'mp3': 'MP3', 'flac': 'FLAC', 'wav': 'WAV', 'ogg': 'Ogg', 'aac': 'AAC', 'flv': 'Flash Video (FLV)', 'aiff': 'AIFF', 'amr': 'AMR'}
_CODECS = {'h264': 'H.264 (AVC)', 'hevc': 'H.265 (HEVC)', 'av1': 'AV1', 'vp8': 'VP8', 'vp9': 'VP9', 'mpeg4': 'MPEG-4', 'mpeg2video': 'MPEG-2',
           'mpeg1video': 'MPEG-1', 'prores': 'ProRes', 'mjpeg': 'Motion JPEG', 'aac': 'AAC', 'mp3': 'MP3', 'opus': 'Opus', 'vorbis': 'Vorbis',
           'flac': 'FLAC', 'alac': 'ALAC', 'ac3': 'Dolby Digital (AC-3)', 'eac3': 'Dolby Digital Plus (E-AC-3)', 'dts': 'DTS', 'truehd': 'Dolby TrueHD'}


def lines(clip) -> list[tuple[str, str]]:
    """(what it is, how much) of everything the file says."""
    streams = {stream.get('index'): stream for stream in clip.info.get('streams', [])}
    about, video, found = clip.info.get('format') or {}, clip.video, []
    kind = clip.container.split(',')[0]
    found.append((texts.INFO_TYPE, _CONTAINERS.get(kind, kind.upper())))
    if video is not None:
        found.append((texts.INFO_VIDEO, _listed(_codec(video.codec), _rate(streams.get(video.index)))))
        found.append((texts.INFO_PICTURE, f'{video.width} × {video.height}'))
        if video.fps:
            found.append((texts.INFO_FPS, f'{_figure(float(video.fps))} fps' + (f' ({texts.INFO_VARIES})' if video.variable else '')))
    for number, track in enumerate(clip.audio, 1):
        name = texts.INFO_SOUND if len(clip.audio) == 1 else texts.INFO_SOUND_NUMBER.format(number=number)
        found.append((name, _listed(_codec(track.codec), _rate(streams.get(track.index)), f'{_figure(track.rate / 1000)} kHz' if track.rate else '',
                                    texts.INFO_CHANNELS.get(track.channels) or texts.INFO_CHANNELS_MORE.format(count=track.channels))))
    if clip.seconds:
        found.append((texts.LENGTH, words.clock(clip.seconds)))
    size = words.size(clip.size)
    found.append((texts.INFO_SIZE, _listed(size, _rate(about))))
    found.append((texts.INFO_FOLDER, str(clip.path.parent)))
    return found


def _listed(*parts: str) -> str:
    return ', '.join(filter(None, parts))


def _codec(name: str) -> str:
    return _CODECS.get(name, 'PCM' if name.startswith('pcm_') else name.upper())


def _figure(value: float) -> str:
    return f'{value:.2f}'.rstrip('0').rstrip('.')


def _rate(said: dict | None) -> str:
    """The bit rate a track or a file states ('' when it does not)."""
    said = said or {}
    tags = {str(key).upper(): value for key, value in (said.get('tags') or {}).items()}
    try:
        rate = int(said.get('bit_rate') or tags.get('BPS') or tags.get('BPS-ENG') or 0)
    except (TypeError, ValueError):
        return ''
    return '' if rate <= 0 else f'{_figure(round(rate / 1e6, 1))} Mbit/s' if rate >= 999_500 else f'{round(rate / 1000)} kbit/s'


def show(parent, entry, clip, why: str):
    """The window with it, or with the reason why there is nothing to say."""
    if clip is None:
        return show_details(parent, texts.FILE_INFO, entry.name, '\n'.join(filter(None, (why, f'{texts.INFO_FOLDER}: {entry.path.parent}'))))
    return show_details(parent, texts.FILE_INFO, entry.name, '\n'.join(f'{name}: {value}' for name, value in lines(clip)))
