"""Made-up files for the tests of the details and of the proof (core/tags, core/proof): everything a file can hold, tiny."""
from __future__ import annotations

import struct
from pathlib import Path

from conftest import ffmpeg
from core import tags

LONG = {'title': 'Ñandú: “neu” 你好 & <b>', 'year': '2024', 'show': 'A Show', 'season': 0, 'episode': 300}
META = ['-metadata', 'title=Old title', '-metadata', 'date=2001-05-06', '-metadata', 'show=Old show', '-metadata', 'season_number=1',
        '-metadata', 'episode_sort=2', '-metadata', 'genre=Documentary', '-metadata', 'comment=Keep me']
SMALL = ['-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac']
KINDS = ('mp4', 'mov', 'mkv', 'webm', 'avi')
# HDR10 as films have it: colours, the screen it was made on, its brightest picture
HDR = ['-vf', 'setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc:range=tv', '-c:v', 'libx265', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p10le', '-tag:v', 'hvc1', '-color_primaries', 'bt2020',
       '-color_trc', 'smpte2084', '-colorspace', 'bt2020nc', '-x265-params',
       'log-level=none:hdr10=1:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc:max-cll=1000,400:master-display='
       'G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(10000000,50)']


def picture(folder: Path, name='cover.jpg', colour='red', size='60x90') -> tags.Cover:
    path = folder / name
    if not path.exists():
        ffmpeg('-f', 'lavfi', '-i', f'color={colour}:s={size}', '-frames:v', '1', path)
    return tags.read_cover(path)


def with_pictures(source: Path, target: Path, *pictures: Path) -> Path:
    """``source`` with these pictures in it, each under its own name (MKV) or as one more cover (MP4)."""
    if target.suffix == '.mkv':
        attached = [part for number, path in enumerate(pictures) for part in (
            '-attach', path, f'-metadata:s:t:{number}', 'mimetype=image/jpeg', f'-metadata:s:t:{number}', f'filename={path.name}')]
        ffmpeg('-i', source, '-map', '0:v:0', '-map', '0:a', '-c', 'copy', *attached, target)
    else:
        ffmpeg('-i', source, *(part for path in pictures for part in ('-i', path)), '-map', '0:v:0', '-map', '0:a',
               *(part for number in range(len(pictures)) for part in ('-map', f'{number + 1}:v')), '-c', 'copy',
               *(part for number in range(len(pictures)) for part in (f'-disposition:v:{number + 1}', 'attached_pic')), target)
    return target


def rich(folder: Path) -> dict[str, Path]:
    """One file per kind, each with all that kind can hold."""
    (folder / 'a.srt').write_text('1\n00:00:00,100 --> 00:00:00,900\nHello\n\n2\n00:00:01,000 --> 00:00:01,800\nBye\n', 'utf-8')
    (folder / 'chapters.txt').write_text(';FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=1000\ntitle=One\n[CHAPTER]\n'
                                         'TIMEBASE=1/1000\nSTART=1000\nEND=2000\ntitle=Two\n', 'utf-8')
    (folder / 'letters.ttf').write_bytes(b'\0\1\0\0 not really a font' * 20)
    picture(folder)
    video = ['-f', 'lavfi', '-i', 'testsrc=s=160x90:r=10:d=2']
    sound = ['-f', 'lavfi', '-i', 'sine=440:d=2', '-f', 'lavfi', '-i', 'sine=880:d=2']
    words = ['-i', folder / 'a.srt', '-i', folder / 'chapters.txt', '-map_chapters', '4', '-map', '0:v', '-map', '1:a', '-map', '2:a',
             '-map', '3:s', '-metadata:s:a:0', 'language=eng', '-metadata:s:a:1', 'language=spa', '-metadata:s:s:0', 'language=fra',
             '-metadata:s:a:1', 'title=Comments', '-disposition:a:0', '0', '-disposition:a:1', 'default']
    made = {kind: folder / f'rich.{kind}' for kind in KINDS}
    ffmpeg(*video, *sound, *words, *HDR, '-c:a', 'aac', '-c:s', 'mov_text', *META, made['mp4'])
    made['fast'] = folder / 'rich-fast.mp4'
    ffmpeg('-display_rotation', '90', '-i', made['mp4'], '-map', '0', '-map', '-0:d', '-c', 'copy', '-movflags', '+faststart', made['fast'])
    ffmpeg(*video, *sound, *words, *SMALL, '-c:s', 'mov_text', *META, made['mov'])
    ffmpeg(*video, *sound, *words, *HDR, '-c:a', 'aac', '-c:s', 'copy', '-attach', folder / 'letters.ttf', '-metadata:s:t:0',
           'mimetype=font/ttf', '-attach', folder / 'cover.jpg', '-metadata:s:t:1', 'mimetype=image/jpeg', '-metadata:s:t:1',
           'filename=cover.jpg', *META, made['mkv'])
    ffmpeg(*video, *sound, *words, '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8', '-c:a', 'libopus', '-c:s', 'webvtt',
           *META, made['webm'])
    ffmpeg(*video, *sound, '-map', '0', '-map', '1', '-map', '2', '-c:v', 'mpeg4', '-c:a', 'mp3', *META, made['avi'])
    return made


def changes_for(path, cover=None) -> dict:
    """An edit of everything this file can hold."""
    wanted = {**LONG, 'cover': cover} if cover else dict(LONG)
    return {name: value for name, value in wanted.items() if name in tags.stores(path)}


# ----- taking files apart by hand: nothing here comes from the code under test -----

def box(kind: bytes, body: bytes = b'') -> bytes:
    return struct.pack('>I4s', len(body) + 8, kind) + body


def boxes(data: bytes) -> list[tuple[bytes, bytes]]:
    found, at = [], 0
    while at < len(data):
        size, kind = struct.unpack_from('>I4s', data, at)
        size = size or len(data) - at
        found.append((kind, data[at + 8:at + size]))
        at += size
    return found


def rebox(parts) -> bytes:
    return b''.join(box(kind, body) for kind, body in parts)


def in_moov(data: bytes, change) -> bytes:
    """The MP4 with ``change(parts) -> parts`` applied to what is in its index. Only for files whose index stands at the end."""
    parts = boxes(data)
    assert parts[-1][0] == b'moov'
    return rebox([*parts[:-1], (b'moov', rebox(change(boxes(parts[-1][1]))))])


def ebml(kind: bytes, body: bytes = b'') -> bytes:
    return kind + (len(body) | 1 << 56).to_bytes(8, 'big') + body
