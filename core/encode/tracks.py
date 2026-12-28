"""Sound, subtitles and what else a file carries: which tracks go into the result, and how."""
from __future__ import annotations

from dataclasses import dataclass

from ..media import AudioTrack, Clip, SubtitleTrack
from . import texts
from .settings import Settings

# Sound each kind of file can hold as it is (None: anything).
SOUND = {'mp4': frozenset('aac mp3 ac3 eac3 alac opus flac'.split()),
         'mov': frozenset('aac mp3 ac3 eac3 alac pcm_s16le pcm_s24le pcm_s32le pcm_f32le pcm_s16be pcm_s24be pcm_f32be pcm_u8 pcm_s8 '
                          'pcm_mulaw pcm_alaw adpcm_ima_qt'.split()),
         'webm': frozenset(('opus', 'vorbis')), 'mkv': None}
# Sound MKV has to hold in another form, with nothing lost: raw sound as Blu-rays, DVDs and QuickTime store it, and an old packed kind.
_RAW_IN_MKV = {'pcm_bluray': 'pcm_s24le', 'pcm_dvd': 'pcm_s24le', 'pcm_s8': 'pcm_s16le', 'pcm_s8_planar': 'pcm_s16le',
               'pcm_f32be': 'pcm_f32le', 'pcm_f64be': 'pcm_f64le', 'adpcm_ima_qt': 'pcm_s16le'}
# Pictures it can hold as they are.
PICTURE = {'mp4': frozenset('h264 hevc av1 vp9 mpeg4 mpeg2video mpeg1video mjpeg'.split()),
           'mov': frozenset('h264 hevc mpeg4 mpeg2video prores mjpeg dnxhd h263'.split()),
           'webm': frozenset(('vp8', 'vp9', 'av1')), 'mkv': None}
# Subtitles Matroska can hold as they are; other text becomes SubRip, and the rest (teletext, captions) has no place there.
_IN_MKV = frozenset('subrip srt text ass ssa webvtt dvd_subtitle dvb_subtitle hdmv_pgs_subtitle hdmv_text_subtitle '
                    'arib_caption'.split())
# Sound ffmpeg cannot read: the second track of iPhone clips with spatial sound (apac), and two kinds from TV.
_UNREADABLE = ('', 'none', 'unknown', 'apac', 'apple_apac', 'ac4', 'mpegh_3d_audio')
_ENCODERS = {'aac': 'aac', 'opus': 'libopus'}
_NO_TIME = 0.001        # s; a subtitle that begins this close to a part's end is not in it
_RATE = 48000           # Hz; every device plays it, and it is the only one Opus knows
_MOST_KBPS = 510
_MONO_KBPS = 96
# Where the place a video was taken is kept. A new file is usually made to be shared, so none keeps it, a lossless cut neither.
PLACES = ('location', 'location-eng', 'com.apple.quicktime.location.ISO6709')


@dataclass(frozen=True)
class Tracks:
    audio: tuple[AudioTrack, ...]
    subtitles: tuple[SubtitleTrack, ...]
    attachments: tuple[int, ...]            # fonts for the subtitles (Matroska only)
    notes: tuple[str, ...]
    lost: int = 0                           # so many of the first notes are about sound or subtitles that are missing in the result

    def told(self, *others: str) -> tuple[str, ...]:
        """All there is to say, with ``others`` about the rest of the result. What is missing comes first: some lists show only
        the first sentence, and "copied with no loss" there would be only half the truth."""
        return (*self.notes[:self.lost], *others, *self.notes[self.lost:])


def holds(container: str, codec: str) -> bool:
    allowed = SOUND[container]
    return allowed is None or codec in allowed


def shows(container: str, codec: str) -> bool:
    allowed = PICTURE[container]
    return allowed is None or codec in allowed


def choose(clip: Clip, container: str, *, sound: bool = True, one_sound: bool = False, begin: float = 0.0,
           end: float | None = None, small: bool = False) -> Tracks:
    """The tracks to keep, and a note for each kind that is left behind. Sound that is over before ``begin`` or starts after
    ``end`` is none.
    ``small``: it has to fit under a size, so no subtitles made of pictures."""
    notes = []
    audio = tuple(track for track in clip.audio if track.codec not in _UNREADABLE) if sound else ()
    if sound and (left := len(clip.audio) - len(audio)):
        notes.append(texts.SOUND_UNREADABLE.format(count=left))
    if one_sound and len(audio) > 1:
        notes.append(texts.SOUND_TRACKS_LEFT.format(count=len(audio) - 1))
        audio = (next((track for track in audio if track.default), audio[0]),)
    audio = tuple(track for track in audio if (track.seconds is None or track.start + track.seconds > begin)
                  and (end is None or track.start < end))
    subtitles = tuple(track for track in clip.subtitles
                      if track.text or container == 'mkv' and track.codec in _IN_MKV and not small)
    if left := len(clip.subtitles) - len(subtitles):
        notes.append((texts.SUBTITLES_NOT_KEPT if container == 'mkv' else texts.SUBTITLES_LEFT).format(count=left))
    lost = len(notes)
    if clip.covers:
        notes.append(texts.COVER_LEFT)
    if has_place(clip):
        notes.append(texts.PLACE_LEFT)
    attachments = tuple(stream['index'] for stream in clip.info.get('streams', ())
                        if stream.get('codec_type') == 'attachment') if container == 'mkv' else ()
    return Tracks(audio, subtitles, attachments, tuple(notes), lost)


def channels(track: AudioTrack, settings: Settings) -> int:
    if settings.only_main_sound and not settings.fit_bytes:
        return 2
    most = 2 if settings.fit_bytes else 8           # one channel stays one there: it needs fewer bits
    return max(1, min(track.channels or 2, most))


def kbps(count: int, stereo: int) -> int:
    """For this many channels, from the rate for two."""
    return min(stereo, _MONO_KBPS) if count == 1 else min(_MOST_KBPS, stereo * count // 2)


def encoder(kind: str, count: int, rate: int, number: int | None = None) -> list[str]:
    """ffmpeg's arguments that make 'aac' or 'opus' with ``count`` channels and ``rate`` kbit/s of the result's sound track ``number`` (None: of
    all). Every page takes them from here.

    AAC with one channel stays at 96: ffmpeg 9.1 can hang for good while it makes more than about 144 of it, with ordinary sounds. With more
    channels it does not. (Its other ways of making AAC are no way out: "twoloop" hangs too, "fast" makes loud tones quieter.)"""
    which = 'a' if number is None else f'a:{number}'
    if kind == 'aac' and count == 1:
        rate = min(rate, _MONO_KBPS)
    return [f'-c:{which}', _ENCODERS[kind], f'-b:{which}', f'{rate}k']


def sound_args(tracks: Tracks, settings: Settings, stereo_kbps: int, begin: float, seconds: float | None,
               kept: frozenset = frozenset()) -> list[str]:
    """``begin``, ``seconds``: the part to keep, in the time of what ffmpeg reads. ``kept``: the numbers of the tracks to copy."""
    args = []
    for number, track in enumerate(tracks.audio):
        args += ['-map', f'0:{track.index}']
        whole = not begin and seconds is None and not settings.sound_filters
        if track.index in kept or settings.sound == 'copy' and whole and not settings.fit_bytes and holds(settings.format, track.codec):
            args += [f'-c:a:{number}', _RAW_IN_MKV.get(track.codec, 'copy') if settings.format == 'mkv' else 'copy']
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
        args += [*encoder(wanted, count, kbps(count, stereo_kbps), number), f'-ar:a:{number}', _RATE,
                 f'-filter:a:{number}', ','.join(chain)]
        if count <= 2:
            args += [f'-ac:a:{number}', count]
        else:
            args += ([f'-mapping_family:a:{number}', 1] if wanted == 'opus' else [])
    return args


def _subtitle_window(begin: float | None, seconds: float | None) -> str:
    """The bitstream filters that keep the subtitles of a part, each no longer than the part."""
    start = f'{begin or 0.0:.6f}'
    drop, times, lasts = [], [], 'DURATION'
    if begin is not None:
        drop.append(rf'lte((pts+d)*tb\,{start})')
        times += [rf'pts=max(PTS-{start}/TB\,0)', rf'dts=max(DTS-{start}/TB\,0)']
        lasts += rf'+min(PTS-{start}/TB\,0)'
    if seconds is not None:
        end = (begin or 0.0) + seconds
        drop.append(rf'gte(pts*tb\,{end - _NO_TIME:.6f})')
        lasts = rf'min({lasts}\,{end:.6f}/TB-max(PTS\,{start}/TB))'
    return f'noise=drop={"+".join(drop)},setts={":".join([*times, f"duration={lasts}"])}'


def has_place(clip: Clip) -> bool:
    """Whether the file says where it was taken."""
    wanted = {name.lower() for name in PLACES}
    return any(name.lower() in wanted and str(value).strip() for tags in
               (clip.tags, *(stream.get('tags') or {} for stream in clip.info.get('streams', ()))) for name, value in tags.items())


def other_args(tracks: Tracks, container: str, *, source: int = 0, begin: float | None = None,
               seconds: float | None = None) -> list[str]:
    """Subtitles, fonts, chapters and texts such as the title, but not where it was taken. ``source``: the number of
    the file they come from (it can be opened a second time for them, see ``plan``). ``begin``: where the wanted part begins, as ffmpeg counts
    for this file; a subtitle that is up already then starts with it (a moment before the start would move the whole video).
    ``seconds``: how long the part is; a subtitle that is still up at its end ends there (it would make the file longer)."""
    args = []
    for number, track in enumerate(tracks.subtitles):
        if container == 'mkv':
            codec = 'copy' if track.codec in _IN_MKV else 'subrip'
        else:
            wanted, codec = ('webvtt', 'webvtt') if container == 'webm' else ('mov_text', 'mov_text')
            codec = 'copy' if track.codec == wanted else codec
        args += ['-map', f'{source}:{track.index}', f'-c:s:{number}', codec]
        if begin is not None or seconds is not None:
            args += [f'-bsf:s:{number}', _subtitle_window(begin, seconds)]
    for index in tracks.attachments:
        args += ['-map', f'{source}:{index}']
    if tracks.attachments:
        args += ['-c:t', 'copy']
    args += ['-map_metadata', source, '-map_chapters', source]
    for name in PLACES:
        args += ['-metadata', f'{name}=', '-metadata:s', f'{name}=']
    return args
