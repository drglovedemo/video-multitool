"""Made-up files full of made-up details, for the tests and the pictures of the page."""
from __future__ import annotations

from pathlib import Path

from PIL import Image

PLACE = '+12.3456-045.6789/'
CAMERA = 'Imaginary Camera 3000'
PERSON = 'Persona Inventada'
WHEN = '2001:02:03 04:05:06'
NOTE = 'Made up note about the picture'
SECOND = 'Made up note in the second picture'


def plain(size=(120, 80)) -> Image.Image:
    made = Image.radial_gradient('L').resize(size).convert('RGB')
    made.paste((200, 60, 30), (0, 0, size[0] // 3, size[1]))
    return made


def exif(turn: int = 1) -> bytes:
    made = Image.Exif()
    made[274] = turn
    made[272] = CAMERA
    made[315] = PERSON
    made[270] = NOTE
    made.get_ifd(0x8769)[36867] = WHEN
    made.get_ifd(0x8825).update({1: 'N', 2: (12.0, 20.0, 44.0), 3: 'W', 4: (45.0, 40.0, 44.0)})
    return made.tobytes()


def xmp() -> bytes:
    return (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF><dc:creator>' + PERSON.encode() +
            b'</dc:creator></rdf:RDF></x:xmpmeta>')


def picture(folder: Path, name: str, turn: int = 1) -> Path:
    """A picture in the format of its name, telling where, when, with what and by whom."""
    path = folder / name
    suffix = path.suffix.lower()
    if suffix in ('.jpg', '.jpeg'):
        plain().save(path, exif=exif(turn), xmp=xmp(), comment=NOTE.encode(), quality=90)
    elif suffix == '.png':
        from PIL.PngImagePlugin import PngInfo
        text = PngInfo()
        text.add_text('Author', PERSON)
        text.add_itxt('XML:com.adobe.xmp', xmp().decode())
        plain().save(path, exif=exif(turn), pnginfo=text)
    elif suffix == '.webp':
        plain().save(path, exif=exif(turn), xmp=xmp(), lossless=True)
    elif suffix == '.gif':
        plain().save(path, comment=(NOTE + ' by ' + PERSON).encode())
    else:
        import pillow_heif
        pillow_heif.register_heif_opener()
        plain().save(path, format={'.avif': 'AVIF'}.get(suffix, 'HEIF'), exif=exif(turn), xmp=xmp())
    return path


def phone_photo(path: Path, what: bytes = b'') -> Path:
    """A photo as phones write it: a second, smaller picture behind it (depth, or the brightness for HDR screens), which has details
    of its own."""
    second = plain((60, 40)).convert('L')
    second.encoderinfo = {'exif': exif(), 'comment': what or SECOND.encode()}
    plain().save(path, 'MPO', save_all=True, append_images=[second], exif=exif(6), xmp=xmp(), quality=90)
    return path


def film(folder: Path, name: str = 'trip.mp4') -> Path:
    """A short video with place, date, device and names in its tags, chapters and a cover-free sound track."""
    from conftest import ffmpeg
    path = folder / name
    chapters = folder / 'chapters.txt'
    chapters.write_text(f';FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=1000\ntitle=At {PERSON} home\n',
                        encoding='utf-8')
    tags = {'location': PLACE, 'artist': PERSON, 'title': NOTE, 'comment': NOTE, 'creation_time': '2001-02-03T04:05:06Z'}
    if path.suffix in ('.mp4', '.mov'):
        source = ('-f', 'lavfi', '-i', 'testsrc2=size=160x90:rate=10:duration=2', '-f', 'lavfi', '-i', 'sine=duration=2',
                  '-i', chapters, '-map', '0', '-map', '1', '-map_chapters', '2', '-pix_fmt', 'yuv420p')
    elif path.suffix == '.mkv':
        source = ('-f', 'lavfi', '-i', 'testsrc2=size=160x90:rate=10:duration=2', '-f', 'lavfi', '-i', 'sine=duration=2',
                  '-i', chapters, '-map', '0', '-map', '1', '-map_chapters', '2', '-pix_fmt', 'yuv420p')
    else:
        source = ('-f', 'lavfi', '-i', 'sine=duration=2')
    extra = [part for key, value in tags.items() for part in ('-metadata', f'{key}={value}')]
    ffmpeg(*source, *extra, '-metadata:s:a:0', 'language=spa', '-metadata:s:a:0', f'title=Voice of {PERSON}', path)
    return path


def camera_box(path: Path) -> Path:
    """Add a box of a camera's own, with a made-up serial number, to the end of an MP4's ``moov``."""
    data = path.read_bytes()
    at = data.rindex(b'moov') - 4
    size = int.from_bytes(data[at:at + 4], 'big')
    content = b'\x01\x02SN-ZZ-4815162342\0'
    inner = (len(content) + 8).to_bytes(4, 'big') + b'CAMx' + content
    child = (len(inner) + 8).to_bytes(4, 'big') + b'udta' + inner
    path.write_bytes(data[:at] + (size + len(child)).to_bytes(4, 'big') + data[at + 4:at + size] + child)
    return path


def stream(folder: Path, name: str = 'programme.ts') -> Path:
    """A short TV stream with nothing in it: a kind that cannot be looked at fully."""
    from conftest import ffmpeg
    path = folder / name
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=size=160x90:rate=10:duration=1', '-pix_fmt', 'yuv420p', '-map_metadata', '-1',
           path)
    return path


def profile(name: str, rights: str) -> bytes:
    """A colour profile with these two texts, as phones and calibration programs write them."""
    import struct

    from PIL import ImageCms
    old = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    count = struct.unpack('>I', old[128:132])[0]
    tags = [struct.unpack('>4sII', old[132 + 12 * n:144 + 12 * n]) for n in range(count)]
    parts = [(tag, old[at:at + size]) for tag, at, size in tags if tag not in (b'desc', b'cprt')]
    for tag, said in ((b'desc', name), (b'cprt', rights)):
        said = said.encode('utf-16-be')
        parts.append((tag, b'mluc' + struct.pack('>IIIIII', 0, 1, 12, 0x656E5553, len(said), 28) + said))
    table, rest, at = b'', b'', 132 + 12 * len(parts)
    for tag, body in parts:
        body += bytes(-len(body) % 4)
        table += struct.pack('>4sII', tag, at + len(rest), len(body))
        rest += body
    whole = old[4:128] + struct.pack('>I', len(parts)) + table + rest
    return struct.pack('>I', len(whole) + 4) + whole


def box(kind: bytes, content: bytes) -> bytes:
    return (len(content) + 8).to_bytes(4, 'big') + kind + content


def put_in(data: bytes, where: list, new: bytes) -> bytes:
    """An HEIC or AVIF with one more box (or bytes) at the end of the box with this path. What lies behind it moves, so the places in
    the file's own lists move too."""
    from tools.private_info import pictures
    made, start, end, above = bytearray(data), 0, len(data), []
    for name in where:
        at, content, end = next((at, content, stop) for kind, at, content, stop in pictures._boxes(data, start, end) if kind == name)
        start = content + 4 if name == b'meta' else content
        above.append(at)
    for at in above:
        made[at:at + 4] = (int.from_bytes(made[at:at + 4], 'big') + len(new)).to_bytes(4, 'big')

    def move(place: int, width: int = 4):
        value = int.from_bytes(data[place:place + width], 'big')
        if value >= end:
            made[place:place + width] = (value + len(new)).to_bytes(width, 'big')
    for kind, _at, content, stop in pictures._boxes(data, 0, len(data)):
        if kind == b'meta':
            for _number, method, _spots, written in pictures._places(data, pictures._inside(data, content, stop)):
                for spot in written if not method else ():
                    move(*spot)
    place = 0
    while (place := data.find(b'stco', place)) >= 0:
        for number in range(int.from_bytes(data[place + 8:place + 12], 'big')):
            move(place + 12 + 4 * number)
        place += 4
    return bytes(made[:end]) + new + bytes(made[end:])
