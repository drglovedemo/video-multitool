"""Making and saving codes. Saved files are read here again, apart from the app's own check: zxing on the file's pixels
(an SVG drawn by Qt). Everything typed is invented."""
import pytest
import zxingcpp
from PIL import Image

from core.safety import current_guard
from tools.qr import content, draw, logic, readback, texts
from tools.qr.content import Contact, Wifi, build

HARD = 'Acentos: ñandú Ünï, ÃÂ©, °±² · comas, punto y coma; "comillas" \\ diagonal\nsegunda línea\r\n\ttab 😀🎬 日本語 Привет €'
KINDS = {
    'link': build('link', 'https://example.com/a?b=1&c=ñ#x').payload,
    'text': HARD,
    'wifi': build('wifi', Wifi('Red;de,la:"casa"\\ 😀', 'p;a,s:s"w\\ord ñ', 'WPA', True)).payload,
    'contact': build('contact', Contact('Ana María', 'Núñez, hija', '+52 55 0000 0000', 'ana@example.com',
                                        'Acme; "Sons" \\ Co', 'https://example.com', 'Calle 1, int. 2', HARD)).payload,
}


@pytest.fixture
def guard_of(isolated_settings, qapp):
    return current_guard()


def request(payload, **more) -> logic.Request:
    return logic.Request(payload=payload, **more)


def decode(path) -> list:
    """The saved file's codes, read independently of the app's own read-back."""
    if path.suffix == '.svg':
        picture = readback.render_svg(path, 1480)           # eight pixels a square for the densest code
    else:
        picture = Image.open(path).convert('RGB')
    return zxingcpp.read_barcodes(picture)


def logo(colour=(200, 20, 20, 255), size=(300, 300)) -> Image.Image:
    return Image.new('RGBA', size, colour)


def saved_in(guard) -> list:
    folder = guard.root / logic.FOLDER
    return sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []


@pytest.mark.parametrize('format_', logic.FORMATS)
@pytest.mark.parametrize('kind', content.KINDS)
def test_every_kind_reads_back_exactly(guard_of, kind, format_):
    path = logic.save(guard_of, request(KINDS[kind], kind=kind, format=format_))
    found, = decode(path)
    assert found.text == KINDS[kind] and found.bytes == KINDS[kind].encode('utf-8')
    assert found.format == zxingcpp.BarcodeFormat.QRCode                   # never a Micro QR
    assert path.parent == guard_of.root / 'QR codes' and path.suffix == f'.{format_}'


@pytest.mark.parametrize('text', ['A', '1234567', 'HELLO', 'é', 'x' * 400, 'ñ' * 900, '1' * 3000])
def test_short_and_long_texts_are_full_codes_and_read_back(guard_of, text):
    path = logic.save(guard_of, request(text))
    found, = decode(path)
    assert found.text == text and found.format == zxingcpp.BarcodeFormat.QRCode


@pytest.mark.parametrize('format_', logic.FORMATS)
@pytest.mark.parametrize('kind', content.KINDS)
def test_a_code_with_a_logo_reads_back(guard_of, kind, format_):
    path = logic.save(guard_of, request(KINDS[kind], kind=kind, format=format_, logo=logo()))
    found, = decode(path)
    assert found.text == KINDS[kind] and found.ec_level == 'H'
    picture = readback.render_svg(path, 1000) if format_ == 'svg' else Image.open(path).convert('RGB')
    assert picture.getpixel((picture.width // 2, picture.height // 2)) == (200, 20, 20)     # the logo is in the middle


@pytest.mark.parametrize('shape', [(600, 40), (40, 600), (5, 5)])
def test_wide_tall_and_tiny_logos_keep_their_shape(guard_of, shape):
    path = logic.save(guard_of, request('https://example.com', logo=logo(size=shape)))
    picture = Image.open(path).convert('RGB')
    mask = Image.new('1', picture.size)
    mask.putdata([pixel == (200, 20, 20) for pixel in picture.get_flattened_data()])
    left, top, right, bottom = mask.getbbox()
    assert abs((right - left) / (bottom - top) - shape[0] / shape[1]) / (shape[0] / shape[1]) < 0.1


def test_the_logo_takes_at_most_a_quarter_of_the_width():
    for version in range(1, 41):
        width = 17 + 4 * version
        plate = draw.plate_width(width)
        assert plate % 2 and 0 < plate <= width * 0.25 < plate + 2, version


def test_a_logo_from_a_file_is_turned_upright_and_made_small(tmp_path):
    picture = Image.new('RGB', (4000, 2000), 'red')
    exif = picture.getexif()
    exif[0x0112] = 6                        # turned a quarter: it stands upright
    picture.save(tmp_path / 'photo.jpg', exif=exif)
    made = draw.load_logo(tmp_path / 'photo.jpg')
    assert made.mode == 'RGBA' and made.height == draw.LOGO_STORED and made.width == draw.LOGO_STORED // 2


@pytest.mark.parametrize('content_', [b'', b'not a picture', b'\x89PNG\r\n\x1a\n broken'])
def test_a_file_that_is_no_picture_is_refused_in_words(tmp_path, content_):
    (tmp_path / 'x.png').write_bytes(content_)
    with pytest.raises(draw.QrError, match=texts.BAD_LOGO):
        draw.load_logo(tmp_path / 'x.png')


@pytest.mark.parametrize('format_', logic.FORMATS)
def test_the_colours_are_the_chosen_ones(guard_of, format_):
    path = logic.save(guard_of, request('colores', dark='#102a80', light='#fff0d0', format=format_))
    picture = readback.render_svg(path, 580) if format_ == 'svg' else Image.open(path).convert('RGB')
    colours = {colour for _count, colour in picture.getcolors(1 << 16)}
    assert colours == {(16, 42, 128), (255, 240, 208)}
    assert decode(path)[0].text == 'colores'


@pytest.mark.parametrize('dark, light', [('#777777', '#777777'), ('#808080', '#909090'), ('#ffff00', '#ffffff')])
@pytest.mark.parametrize('format_', logic.FORMATS)
def test_colours_too_alike_are_never_saved(guard_of, dark, light, format_):
    with pytest.raises(draw.QrError, match='too alike'):
        logic.save(guard_of, request('x', dark=dark, light=light, format=format_))
    assert saved_in(guard_of) == []
    assert logic.preview(request('x', dark=dark, light=light)).problem == texts.SAME_COLOURS


def test_weak_and_light_on_dark_colours_are_warned_about_and_saved(guard_of):
    assert logic.preview(request('x')).warnings == ()
    assert logic.preview(request('x', dark='#ffffff', light='#000000')).warnings == (texts.LIGHT_ON_DARK,)
    assert logic.preview(request('x', dark='#888888', light='#ffffff')).warnings == (texts.WEAK_CONTRAST,)
    assert logic.save(guard_of, request('x', dark='#ffffff', light='#000000')).is_file()


@pytest.mark.parametrize('size', draw.SIZES)
def test_a_png_has_the_chosen_size_with_an_edge_round_the_code(guard_of, size):
    path = logic.save(guard_of, request('y' * 700, size=size))
    picture = Image.open(path)
    code = draw.make('y' * 700)
    scale = size // (code.width + 2 * draw.QUIET)
    assert picture.size == (size, size)
    edge = picture.convert('L').point(lambda value: 0 if value > 127 else 255).getbbox()
    assert min(edge[0], edge[1], size - edge[2], size - edge[3]) >= draw.QUIET * scale


def test_the_densest_svg_reads_back(guard_of):
    """Qt cuts off one very long path: the drawing must not be one."""
    text = 'a' * draw.BYTES_M
    assert decode(logic.save(guard_of, request(text, format='svg')))[0].text == text


@pytest.mark.parametrize('logo_', [None, 'logo'])
def test_too_much_is_said_in_words_and_nothing_is_saved(guard_of, logo_):
    picture = logo() if logo_ else None
    room = draw.BYTES_H if logo_ else draw.BYTES_M
    over = 'z' * (room + 1)
    with pytest.raises(draw.TooMuch, match=str(room)):
        logic.save(guard_of, request(over, logo=picture))
    assert saved_in(guard_of) == []
    assert str(room) in logic.preview(request(over, logo=picture)).problem
    assert logic.save(guard_of, request('z' * room, logo=picture)).is_file()


@pytest.mark.parametrize('format_', logic.FORMATS)
def test_a_code_that_does_not_read_back_is_never_saved(guard_of, format_, monkeypatch):
    """The check is made on the file itself: a drawing that loses the code is caught."""
    monkeypatch.setattr(draw, 'png', lambda code, dark, light, size, logo=None: Image.new('RGB', (size, size), 'white'))
    monkeypatch.setattr(draw, 'svg', lambda *a, **k: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"/>')
    with pytest.raises(draw.QrError, match=texts.UNREADABLE):
        logic.save(guard_of, request('hello', format=format_))
    assert saved_in(guard_of) == []
    assert list((guard_of.root / 'QR codes').glob('.*')) == []          # no workspace left behind


def test_a_broken_svg_file_is_not_saved(guard_of, monkeypatch):
    monkeypatch.setattr(draw, 'svg', lambda *a, **k: 'not a drawing')
    with pytest.raises(draw.QrError):
        logic.save(guard_of, request('hello', format='svg'))
    assert saved_in(guard_of) == []


def test_a_code_holding_something_else_does_not_count():
    picture = draw.png(draw.make('other'), '#000000', '#ffffff', 512)
    assert readback.holds(picture, 'other') and not readback.holds(picture, 'wanted')
    assert not readback.holds(Image.new('RGB', (300, 300), 'white'), 'other')


def test_nothing_is_ever_overwritten(guard_of):
    first = logic.save(guard_of, request('one', kind='text'))
    second = logic.save(guard_of, request('two', kind='text'))
    assert [first.name, second.name] == ['QR code, text.png', 'QR code, text (1).png']
    assert decode(first)[0].text == 'one' and decode(second)[0].text == 'two'


def test_file_names_never_hold_what_was_typed_except_a_links_site():
    assert logic.file_name(request('WIFI:T:WPA;S:Casa;P:abc;;', kind='wifi')) == 'QR code, Wi-Fi.png'
    assert logic.file_name(request('x', kind='contact', format='svg')) == 'QR code, contact.svg'
    assert logic.file_name(request('x', kind='link', host='example.com')) == 'QR code, example.com.png'
    assert logic.file_name(request('x', kind='link')) == 'QR code, link.png'
    assert len(logic.file_name(request('x', kind='link', host='a' * 300 + '.com'))) < 60


def test_a_stop_before_the_name_is_given_saves_nothing(guard_of):
    calls = []

    def stop_at_the_end():
        calls.append(None)
        if len(calls) == 3:
            raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        logic.save(guard_of, request('x'), stop_at_the_end)
    assert saved_in(guard_of) == []


def test_a_drive_problem_is_said_in_words(guard_of, monkeypatch):
    from core.errors import FileProblem

    def full(*_args, **_kwargs):
        raise OSError(28, 'No space left on device')
    monkeypatch.setattr(guard_of, 'finalize', full)
    with pytest.raises(FileProblem):
        logic.save(guard_of, request('x'))
