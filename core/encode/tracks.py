"""Sound, subtitles and what else a file carries: which tracks go into the result, and how."""
from __future__ import annotations

from dataclasses import dataclass

from ..media import AudioTrack, Clip, SubtitleTrack
from . import texts
from .settings import Settings

# Sound each kind of file can hold as it is (None: anything).
SOUND = {'mp4': frozenset('aac mp3 ac3 eac3 alac opus flac'.split()),
         'mov': frozenset('aac mp3 ac3 eac3 alac pcm_s16le pcm_s24le pcm_s32le pcm_f32le pcm_s16be pcm_s24be'.split()),
         'webm': frozenset(('opus', 'vorbis')), 'mkv': None}
_ENCODERS = {'aac': 'aac', 'opus': 'libopus'}
_RATE = 48000           # Hz; every device plays it, and it is the only one Opus knows
_MOST_KBPS = 510
_MONO_KBPS = 96
# Where the place a video was taken is kept. A converted file is usually made to be shared.
PLACES = ('location', 'location-eng', 'com.apple.quicktime.location.ISO6709')


@dataclass(frozen=True)
class Tracks:
    audio: tuple[AudioTrack, ...]
    subtitles: tuple[SubtitleTrack, ...]
    attachments: tuple[int, ...]            # fonts for the subtitles (Matroska only)
    notes: tuple[str, ...]


def holds(container: str, codec: str) -> bool:
    allowed = SOUND[container]
    return allowed is None or codec in allowed


def choose(clip: Clip, container: str, *, sound: bool = True, one_sound: bool = False, begin: float = 0.0) -> Tracks:
    """The tracks to keep, and a note for each kind that is left behind. Sound that is over before ``begin`` is none."""
    notes = []
    audio = clip.audio if sound else ()
    if one_sound and len(audio) > 1:
        notes.append(texts.SOUND_TRACKS_LEFT.format(count=len(audio) - 1))
        audio = (clip.sound,)
    audio = tuple(track for track in audio if track.seconds is None or track.start + track.seconds > begin)
    subtitles = clip.subtitles if container == 'mkv' else tuple(track for track in clip.subtitles if track.text)
    if left := len(clip.subtitles) - len(subtitles):
        notes.append(texts.SUBTITLES_LEFT.format(count=left))
    if clip.covers:
        notes.append(texts.COVER_LEFT)
    attachments = tuple(stream['index'] for stream in clip.info.get('streams', ())
                        if stream.get('codec_type') == 'attachment') if container == 'mkv' else ()
    return Tracks(audio, subtitles, attachments, tuple(notes))


def channels(track: AudioTrack, settings: Settings) -> int:
    if settings.only_main_sound and not settings.fit_bytes:
        return 2
    most = 2 if settings.fit_bytes else 8           # one channel stays one there: it needs fewer bits
    return max(1, min(track.channels or 2, most))


def kbps(count: int, stereo: int) -> int:
    """For this many channels, from the rate for two."""
    return min(stereo, _MONO_KBPS) if count == 1 else min(_MOST_KBPS, stereo * count // 2)


def sound_args(tracks: Tracks, settings: Settings, stereo_kbps: int, begin: float, seconds: float | None) -> list[str]:
    """``begin``, ``seconds``: the part to keep, in the time of what ffmpeg reads."""
    args = []
    for number, track in enumerate(tracks.audio):
        args += ['-map', f'0:{track.index}']
        whole = not begin and seconds is None and not settings.sound_filters
        if settings.sound == 'copy' and whole and not settings.fit_bytes and holds(settings.format, track.codec):
            args += [f'-c:a:{number}', 'copy']
            continue
        wanted = 'opus' if settings.sound == 'opus' or settings.format == 'webm' else 'aac'
        count = channels(track, settings)
        # Gaps are filled with silence and the sound begins at 0, so it stays with the picture in every player.
        chain = []
        if begin:
            chain += [f'atrim=start={begin:.6f}', f'asetpts=PTS-{begin:.6f}/TB']
        chain.append('aresample=async=1:first_pts=0')
        if seconds is not None:
            chain.append(f'atrim=end={seconds:.6f}')
        chain += settings.sound_filters
        if count > 2:
            chain.append('aformat=channel_layouts=7.1|5.1|stereo|mono')
        args += [f'-c:a:{number}', _ENCODERS[wanted], f'-b:a:{number}', f'{kbps(count, stereo_kbps)}k', f'-ar:a:{number}', _RATE,
                 f'-filter:a:{number}', ','.join(chain)]
        if count <= 2:
            args += [f'-ac:a:{number}', count]
        else:
            args += ([f'-mapping_family:a:{number}', 1] if wanted == 'opus' else [])
    return args


def other_args(tracks: Tracks, container: str, *, places: bool = False) -> list[str]:
    """Subtitles, fonts, chapters and texts such as the title. ``places``: keep where it was taken."""
    args = []
    for number, track in enumerate(tracks.subtitles):
        if container == 'mkv':
            codec = 'subrip' if track.codec == 'mov_text' else 'copy'
        else:
            wanted, codec = ('webvtt', 'webvtt') if container == 'webm' else ('mov_text', 'mov_text')
            codec = 'copy' if track.codec == wanted else codec
        args += ['-map', f'0:{track.index}', f'-c:s:{number}', codec]
    for index in tracks.attachments:
        args += ['-map', f'0:{index}']
    if tracks.attachments:
        args += ['-c:t', 'copy']
    args += ['-map_metadata', 0, '-map_chapters', 0]
    if not places:
        for name in PLACES:
            args += ['-metadata', f'{name}=']
    return args
