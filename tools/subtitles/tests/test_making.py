"""Real videos with made-up words: put in, burned in, taken out."""
import re
import struct

import pytest

from conftest import ffmpeg, snapshot
from core import encode, frames, hidden, media, proc
from core.errors import Cancelled, MediaError
from core.proc import CancelToken
from core.subtitles import cues
from tools.subtitles import drawn, fonts, maker, texts
from core.subtitles.cues import Cue, Words
from tools.subtitles.drawn import Style
from tools.subtitles.maker import Taken

FOLDER = 'Subtitles'
MANY = ('¿Dónde está <i>el niño</i>?\nZażółć gęślą jaźń', 'Привет, мир! Καλημέρα', 'שלום, עולם 123!', 'مرحبا بالعالم', 'नमस्ते दुनिया', 'สวัสดีครับ', '♪ ♥ → <b>№ 5</b> ★ ♪')
WORDS = Words('srt', tuple(Cue(number * 0.5 + 0.25, number * 0.5 + 0.65, text) for number, text in enumerate(MANY)))


@pytest.fixture
def folder(tmp_path):
    made = tmp_path / "Ñandú O'Brien [a], 日本; b=c"          # everything a filter could trip over
    made.mkdir()
    return made


def grey(path, seconds=4, size=(640, 360), *more, fps=25):
    ffmpeg('-f', 'lavfi', '-i', f'color=c=0x404040:s={size[0]}x{size[1]}:r={fps}:d={seconds}', '-f', 'lavfi', '-i', f'sine=duration={seconds}',
           *more, path)
    return media.read(path)


def lit(path) -> list[bool]:
    """For each picture of the video: does it have white letters?"""
    done = hidden.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-i', str(path), '-map', '0:v:0', '-vf', 'scale=320:180,format=gray', '-f',
                       'rawvideo', '-'], capture_output=True).stdout
    size = 320 * 180
    return [max(done[at:at + size]) > 170 for at in range(0, len(done), size)]


def tracks(path):
    return media.read(path).subtitles


# ----- put in -----

VIDEOS = {'a.mp4': ('mp4', 'mov_text', ()), 'a.mov': ('mov', 'mov_text', ()), 'a.mkv': ('mkv', 'subrip', ()), 'a.ts': ('mkv', 'subrip', ()),
          'a.avi': ('mkv', 'subrip', ('-c:v', 'mpeg4', '-c:a', 'mp3')),
          'a.webm': ('webm', 'webvtt', ('-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', 8, '-c:a', 'libopus'))}


@pytest.mark.parametrize('name', VIDEOS)
def test_put_in_and_taken_out_again(guard, folder, name):
    ending, codec, more = VIDEOS[name]
    clip = grey(folder / name, 4, (320, 180), *more)
    before = snapshot(folder)
    made = maker.put(clip, WORDS, 'es', guard, FOLDER)
    assert made.path.name == f'a with subtitles.{ending}' and snapshot(folder) == before
    after = media.read(made.path)
    (track,) = after.subtitles
    assert (track.codec, track.language, track.default) == (codec, 'spa', True)
    assert after.video.codec == clip.video.codec and after.audio[0].codec == clip.audio[0].codec
    if name not in ('a.ts', 'a.avi'):
        old, new = media.stream_hashes(clip.path), media.stream_hashes(made.path)
        assert [old[0], old[1]] == [new[0], new[1]]                 # bit for bit
    with guard.workspace('x') as place:
        found = maker.take(after, track, place).words.cues
    assert len(found) == len(WORDS.cues)
    for got, wanted in zip(found, WORDS.cues):
        assert got.text == wanted.text
        assert got.start == pytest.approx(wanted.start, abs=0.01) and got.end == pytest.approx(wanted.end, abs=0.01)


def test_the_tracks_that_were_there_stay_and_the_new_one_is_shown(guard, folder):
    first = maker.put(grey(folder / 'a.mkv', 4, (320, 180)), WORDS, 'en', guard, FOLDER)
    second = maker.put(media.read(first.path), WORDS, 'es', guard, FOLDER)
    assert [(track.language, track.default) for track in tracks(second.path)] == [('eng', False), ('spa', True)]


def test_words_after_the_end_are_left_out(guard, folder):
    clip = grey(folder / 'a.mp4', 2, (320, 180))
    words = Words('srt', (Cue(0.5, 1, 'a'), Cue(1.5, 9, 'b'), Cue(5, 6, 'c')))
    made = maker.put(clip, words, '', guard, FOLDER)
    assert made.notes == (texts.SOME_LATE.format(count=1),) and media.read(made.path).seconds == pytest.approx(2, abs=0.1)
    with pytest.raises(MediaError, match='come after the end'):
        maker.put(clip, Words('srt', (Cue(5, 6, 'c'),)), '', guard, FOLDER)


def test_words_up_at_the_same_time_stay_readable_in_an_mp4(guard, folder):
    """MP4 cannot hold two at once."""
    words = Words('srt', (Cue(0.5, 2, 'long'), Cue(1, 1.5, 'short')))
    made = maker.put(grey(folder / 'a.mp4', 3, (320, 180)), words, '', guard, FOLDER)
    with guard.workspace('x') as place:
        found = maker.take(media.read(made.path), tracks(made.path)[0], place).words.cues
    assert [(round(cue.start, 2), round(cue.end, 2), cue.text) for cue in found] == [(0.5, 1, 'long'), (1, 1.5, 'long\nshort'), (1.5, 2, 'long')]


def test_the_same_line_said_twice_stays_twice():
    twice = (Cue(0, 1, 'No.'), Cue(1, 2, 'No.'))
    assert drawn.together(twice) == twice


ASS = ('[Script Info]\nScriptType: v4.00+\nPlayResX: 640\nPlayResY: 360\n\n[V4+ Styles]\n'
       'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, '
       'ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n'
       'Style: Top,Comic Sans MS,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,0,8,10,10,10,1\n\n[Events]\n'
       'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
       'Dialogue: 0,0:00:00.50,0:00:01.50,Top,,0,0,0,,{\\c&H0000FF&}Hé {\\fnPapyrus}مرحبا{\\r} ok\n')


def test_an_ass_file_keeps_its_look_in_an_mkv_and_loses_it_in_an_mp4(guard, folder):
    words = cues.parse(ASS)
    made = maker.put(grey(folder / 'a.mkv', 2, (320, 180)), words, '', guard, FOLDER)
    assert tracks(made.path)[0].codec == 'ass' and not made.notes
    with guard.workspace('x') as place:
        assert '{\\c&H0000FF&}' in maker.take(media.read(made.path), tracks(made.path)[0], place).words.source
    assert maker.put(grey(folder / 'b.mp4', 2, (320, 180)), words, '', guard, FOLDER).notes == (texts.LOOK_LOST,)


# ----- take out -----

def test_saved_beside_the_video_for_players_to_find(guard, folder):
    clip = grey(folder / 'film.mkv', 4, (320, 180))
    for kind in ('srt', 'vtt'):
        path = maker.save(clip, WORDS, kind, 'spa', guard, FOLDER)
        assert path.name == f'film.es.{kind}' and cues.read(path).cues == WORDS.cues
    assert maker.save(clip, WORDS, 'srt', '', guard, FOLDER).name == 'film.srt'
    assert maker.save(clip, WORDS, 'srt', '', guard, FOLDER).name == 'film (1).srt'


def pictures(path):
    """A Blu-ray subtitle track (PGS) with one small white box, from 0.5 to 1.5 s."""
    def piece(seconds, kind, data):
        return b'PG' + struct.pack('>IIBH', round(seconds * 90000), 0, kind, len(data)) + data
    window = b'\x01\x00' + struct.pack('>HHHH', 100, 300, 8, 2)
    dots = (b'\x01' * 8 + b'\x00\x00') * 2
    thing = struct.pack('>HBB', 0, 0, 0xC0) + (len(dots) + 4).to_bytes(3, 'big') + struct.pack('>HH', 8, 2) + dots
    shown = struct.pack('>HHBHBBBB', 720, 576, 0x10, 0, 0x80, 0, 0, 1) + struct.pack('>HBBHH', 0, 0, 0, 100, 300)
    gone = struct.pack('>HHBHBBBB', 720, 576, 0x10, 1, 0, 0, 0, 0)
    path.write_bytes(piece(0.5, 0x16, shown) + piece(0.5, 0x17, window) + piece(0.5, 0x14, b'\x00\x00\x01\xeb\x80\x80\xff')
                     + piece(0.5, 0x15, thing) + piece(0.5, 0x80, b'') + piece(1.5, 0x16, gone) + piece(1.5, 0x17, window) + piece(1.5, 0x80, b''))
    return path


def test_subtitles_made_of_pictures_cannot_become_text_but_stay_in_the_video(guard, folder):
    grey(folder / 'a.mkv', 2, (720, 576))
    ffmpeg('-i', folder / 'a.mkv', '-i', pictures(folder / 'p.sup'), '-map', 0, '-map', 1, '-c', 'copy', folder / 'disc.mkv')
    clip = media.read(folder / 'disc.mkv')
    assert [(track.codec, track.text) for track in clip.subtitles] == [('hdmv_pgs_subtitle', False)]
    with guard.workspace('x') as place, pytest.raises(MediaError, match='are pictures, not text'):
        maker.take(clip, clip.subtitles[0], place)
    made = maker.put(clip, Words('srt', (Cue(0, 1, 'a'),)), '', guard, FOLDER)
    assert [track.codec for track in tracks(made.path)] == ['hdmv_pgs_subtitle', 'subrip']


def test_a_recording_that_does_not_begin_at_zero(guard, folder):
    """TV recordings count from anywhere: the words must still fit the picture."""
    grey(folder / 'a.mkv', 4, (320, 180))
    ffmpeg('-i', folder / 'a.mkv', '-c', 'copy', '-output_ts_offset', 3700, folder / 'tv.ts')
    clip = media.read(folder / 'tv.ts')
    made = maker.burn(clip, Taken(Words('srt', (Cue(1, 2, 'NOW'),))), Style(), guard, FOLDER)
    assert lit(made.path)[:75] == [False] * 25 + [True] * 25 + [False] * 25


# ----- burn in -----

@pytest.mark.parametrize('look', [drawn.OUTLINE, drawn.BOX])
def test_burned_in_words_are_up_exactly_when_they_should_be(guard, folder, look):
    clip = grey(folder / 'a.mp4', 3)
    before = snapshot(folder)
    made = maker.burn(clip, Taken(Words('srt', (Cue(0.4, 1.2, 'One'), Cue(2, 2.6, 'Two')))), Style(look), guard, FOLDER)
    after = media.read(made.path)
    assert (after.video.codec, after.video.pixels, after.video.width, after.video.height) == ('h264', 'yuv420p', 640, 360)
    assert not after.subtitles and after.seconds == pytest.approx(3, abs=0.05) and snapshot(folder) == before
    assert [number for number, on in enumerate(lit(made.path)) if on] == [*range(10, 30), *range(50, 65)]


def test_only_the_apps_own_fonts_are_used(guard, folder, monkeypatch):
    """libass says which font it takes for each run of letters. A font of the computer must never be among them."""
    log = []
    clip = grey(folder / 'a.mp4', 4)
    real = encode.make
    monkeypatch.setattr(maker.encode, 'make', lambda clip_, settings, *a, **k: (log.append(settings.filters[0]), log.append(asked(settings.filters[0])),
                                                                               real(clip_, settings, *a, **k))[2])

    def asked(wanted):
        return hidden.run([proc.exe('ffmpeg'), '-v', 'verbose', '-nostdin', '-i', str(clip.path), '-vf', wanted, '-f', 'null', '-'], capture_output=True,
                          text=True, encoding='utf-8').stderr
    for words, style in ((WORDS, Style()), (cues.parse(ASS), Style(drawn.OWN))):
        log.clear()
        maker.burn(clip, Taken(words), style, guard, FOLDER)
        taken = re.findall(r'fontselect: \((.*?), \d+, \d+\) -> (\S+?),', log[1])
        assert taken and all(name.startswith('Noto') for _, name in taken), taken
        assert 'failed to find' not in log[1].lower() and 'glyph 0x' not in log[1].lower()
    assert {name for name, _ in taken} == {'Noto Sans Medium', 'Noto Sans Arabic Med'}


FORMAT, STYLE = re.search(r'(Format: Name.*\n)(Style: .*\n)', ASS).groups()


@pytest.mark.parametrize('source', [
    ASS.replace(FORMAT, ''),
    ASS.replace(FORMAT + STYLE, STYLE + FORMAT),
    ASS.replace(FORMAT + STYLE, FORMAT.replace('Fontname, Fontsize', 'Fontsize, Fontname') + '[V4+ Styles]\n' + STYLE.replace('Comic Sans MS,40', '40,Comic Sans MS')),
    ASS.replace('Fontname', 'Whatever'),
    ASS.replace(FORMAT + STYLE, ''),
    ASS.replace('1.50,Top', '1.50,Nobody'),
    ASS.replace('1.50,Top', '1.50,top'),
    ASS.replace('\\fnPapyrus', '\\ fnPapyrus'),
], ids=['no format', 'format after the style', 'format of an earlier section', 'format without a font', 'no styles', 'unknown style', 'other capitals',
        'a space in the mark'])
def test_unusual_ass_files_get_no_font_of_the_computer_either(tmp_path, source):
    wanted = drawn.prepare(tmp_path, cues.parse(source), Style(drawn.OWN), (640, 360))
    said = hidden.run([proc.exe('ffmpeg'), '-v', 'verbose', '-nostdin', '-f', 'lavfi', '-i', 'color=gray:s=640x360:d=2:r=5', '-vf', wanted, '-f', 'null', '-'],
                      capture_output=True, text=True, encoding='utf-8').stderr
    taken = re.findall(r'fontselect: \((.*?), \d+, \d+\) -> (\S+?),', said)
    # Without a style of its own, libass looks "Arial" up when the line begins. No letter is drawn with it: see the next test.
    assert [name for name, _ in taken if name != 'Arial'] and all(name.startswith('Noto') for wish, name in taken if wish != 'Arial'), taken


def asked_fonts(wanted):
    """The fonts libass takes for this filter."""
    said = hidden.run([proc.exe('ffmpeg'), '-v', 'verbose', '-nostdin', '-f', 'lavfi', '-i', 'color=gray:s=640x360:d=2:r=5', '-vf', wanted, '-f', 'null', '-'],
                      capture_output=True, text=True, encoding='utf-8').stderr
    return {name for _, name in re.findall(r'fontselect: \((.*?), \d+, \d+\) -> (\S+?),', said)}


@pytest.mark.parametrize('text', [r'\{مرحبا} ok', r'{\p1}{\p(0)}مرحبا', r'{\p1}{\p 0}مرحبا', r'{\p1}m 0 0 l 9 9{\p0}مرحبا', r'back\مرحبا', r'a\\{\i1}مرحبا'])
def test_letters_in_odd_places_get_a_font_of_the_app(tmp_path, text):
    words = cues.parse(ASS[:ASS.rindex(',,') + 2] + text + '\n')
    assert 'مرحبا' in words.cues[0].text                 # so a letter without a font is noticed there, too
    taken = asked_fonts(drawn.prepare(tmp_path, words, Style(drawn.OWN), (640, 360)))
    assert 'NotoSansArabic-Medium' in taken and all(name.startswith('Noto') for name in taken), taken
    made = (tmp_path / drawn.FILE).read_text('utf-8')
    assert not re.search(r'\\\{\\fn', made)               # libass would show the mark itself


def test_letters_without_a_font_are_noticed_in_odd_places_too():
    for text in (r'\{日本}', r'{\p1}m 0 0 l 9 9{\p(0)}日本'):
        words = cues.parse(ASS[:ASS.rindex(',,') + 2] + text + '\n')
        assert set(fonts.lacking(drawn.spoken(words))) == {'日', '本'}


def test_a_backslash_before_other_letters_does_not_show_the_mark(tmp_path):
    for text in ('back\\مرحبا', 'back\\<i>new</i>'):
        assert all(name.startswith('Noto') for name in asked_fonts(drawn.prepare(tmp_path, Words('srt', (Cue(0, 1, text),)), Style(), (640, 360))))
        assert not re.search(r'\\\{\\(fn|i)', (tmp_path / drawn.FILE).read_text('utf-8'))


@pytest.mark.parametrize('text', [r'Hello {\r}ok', r'\hHello\N\Nthere', r'\NHé مرحبا ok', r'{\p1}m 0 0 l 100 0 100 50{\p0} Hello', r'{\fs60}Big{\r\i1}small'])
def test_the_font_a_line_begins_with_changes_nothing(tmp_path, text):
    """So the font of a missing style, which only the computer has, cannot be seen."""
    usual = fonts.own()[0]
    wanted = drawn.prepare(tmp_path, cues.parse(ASS), Style(drawn.OWN), (640, 360))

    def picture(font, line):
        (tmp_path / drawn.FILE).write_text(ASS[:ASS.index('Dialogue')].replace('Comic Sans MS', font) + f'Dialogue: 0,0:00:00.00,0:00:02.00,Top,,0,0,0,,{line}\n',
                                           'utf-8')
        return hidden.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'color=gray:s=640x360:d=1:r=2', '-vf', wanted, '-frames:v', '1',
                           '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    # (a font of the app that looks different stands for one of the computer)
    other = next(font.name for font in fonts.own() if 'Thai' in font.name)
    named = drawn._own_line(text, usual, lambda name: usual)
    assert len(picture(usual.name, named)) == 640 * 360 * 3 and picture(usual.name, named) == picture(other, named)


def test_letters_without_a_font_are_refused_by_name(guard, folder):
    clip = grey(folder / 'a.mp4', 1, (320, 180))
    with pytest.raises(MediaError, match='日 本'):
        maker.burn(clip, Taken(Words('srt', (Cue(0, 1, 'ok 日本 日'),))), Style(), guard, FOLDER)
    assert not (guard.root / FOLDER).exists()


def test_the_fonts_a_video_carries_are_used(guard, folder):
    font = fonts.FOLDER / 'NotoSansThai-Medium.ttf'
    grey(folder / 'plain.mkv', 2, (320, 180))
    (folder / 'w.ass').write_text(ASS.replace('Comic Sans MS', 'Noto Sans Thai Medium').replace('Hé', 'สวัสดี'), 'utf-8')
    ffmpeg('-i', folder / 'plain.mkv', '-i', folder / 'w.ass', '-map', 0, '-map', 1, '-c', 'copy', '-attach', font, '-metadata:s:t', 'mimetype=font/ttf',
           '-metadata:s:t', 'filename=../../evil.ttf', folder / 'a.mkv')
    clip = media.read(folder / 'a.mkv')
    with guard.workspace('x') as place:
        taken = maker.take(clip, clip.subtitles[0], place)
        assert [font_.names[-1] for font_ in taken.carried] == ['Noto Sans Thai Medium']
        assert taken.carried[0].path.parent == place and not list(folder.rglob('evil.ttf'))         # never where the video says
        assert 'Style: Top,Noto Sans Thai Med,' in drawn.script(taken.words, Style(drawn.OWN), (320, 180), taken.carried)
        assert maker.burn(clip, taken, Style(drawn.OWN), guard, FOLDER).path.is_file()


def test_a_turned_clip_has_upright_words(guard, folder):
    grey(folder / 'flat.mp4', 2, (640, 360))
    ffmpeg('-display_rotation', 90, '-i', folder / 'flat.mp4', '-c', 'copy', folder / 'phone.mp4')
    clip = media.read(folder / 'phone.mp4')
    assert (clip.video.width, clip.video.height) == (360, 640)
    made = media.read(maker.burn(clip, Taken(Words('srt', (Cue(0, 2, 'HELLO THERE'),))), Style(), guard, FOLDER).path)
    assert (made.video.width, made.video.height, made.video.rotation) == (360, 640, 0)
    wide, high = where(frames.still(made, 1, max_width=360, max_height=640))
    assert wide[1] - wide[0] > 3 * (high[1] - high[0]) and 640 * 0.7 < high[0] < 640 * 0.85          # one line, above the buttons of the apps


def where(picture):
    """((first, last) column, (first, last) row) of the white letters."""
    white = [at // 3 for at in range(0, len(picture.rgb), 3) if min(picture.rgb[at:at + 3]) > 170]
    columns, lines = [at % picture.width for at in white], [at // picture.width for at in white]
    return (min(columns), max(columns)), (min(lines), max(lines))


def test_an_hdr_clip_gets_normal_colours_and_normal_white(guard, folder):
    ffmpeg('-f', 'lavfi', '-i', 'color=c=0x404040:s=640x360:r=25:d=2', '-c:v', 'libx265', '-pix_fmt', 'yuv420p10le', '-x265-params',
           'colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc:log-level=error', '-color_primaries', 'bt2020', '-color_trc', 'smpte2084',
           '-colorspace', 'bt2020nc', '-tag:v', 'hvc1', folder / 'hdr.mp4')
    clip = media.read(folder / 'hdr.mp4')
    assert clip.video.hdr == 'pq'
    taken = Taken(Words('srt', (Cue(0, 2, 'IIIIIIII'),)))
    made = media.read(maker.burn(clip, taken, Style(size='large'), guard, FOLDER).path)
    assert not made.video.hdr and made.video.pixels == 'yuv420p'
    assert max(frames.still(made, 1, max_width=640, max_height=360).rgb) > 240                  # white, not a dull grey


@pytest.mark.parametrize('style', [Style(), Style(drawn.BOX, 'large', drawn.TOP)])
@pytest.mark.parametrize('size', [(640, 360), (360, 640)])
def test_the_still_on_the_page_is_what_the_video_shows(guard, folder, style, size):
    clip, taken = grey(folder / 'a.mp4', 4, size), Taken(WORDS)
    made = media.read(maker.burn(clip, taken, style, guard, FOLDER).path)
    for moment in (0.4, 1.4, 1.9):
        plain = frames.still(clip, moment, max_width=1280, max_height=1280)
        shown = maker.still(plain, size, taken, style, moment)
        saved = frames.still(made, moment, max_width=1280, max_height=1280)
        apart = sum(abs(a - b) for a, b in zip(shown.rgb, saved.rgb)) / len(saved.rgb)
        assert shown.rgb != plain.rgb and apart < 1.5
    assert maker.still(plain, size, taken, style, 0.1) is plain


def test_stopping_leaves_nothing(guard, folder):
    clip, token = grey(folder / 'a.mp4', 40, (1280, 720)), CancelToken()
    with pytest.raises(Cancelled):
        maker.burn(clip, Taken(WORDS), Style(), guard, FOLDER, progress=lambda percent, left=None: percent > 5 and token.cancel(), cancel=token)
    assert list((guard.root / FOLDER).iterdir()) == []


def test_nothing_is_overwritten_and_a_changed_video_is_noticed(guard, folder):
    clip = grey(folder / 'a.mp4', 4, (320, 180))
    names = [maker.put(clip, WORDS, '', guard, FOLDER).path.name for _ in range(2)]
    assert names == ['a with subtitles.mp4', 'a with subtitles (1).mp4']
    grey(folder / 'a.mp4', 3, (320, 180))
    for work in (lambda: maker.put(clip, WORDS, '', guard, FOLDER), lambda: maker.burn(clip, Taken(WORDS), Style(), guard, FOLDER)):
        with pytest.raises(MediaError, match='changed after it was opened'):
            work()


# ----- fonts -----

def test_every_font_has_its_licence_and_its_letters():
    assert 'SIL OPEN FONT LICENSE' in (fonts.FOLDER / 'NotoSans-OFL.txt').read_text('utf-8').upper()
    assert {path.name for path in fonts.FOLDER.glob('*.ttf')} == set(fonts.FILES)
    assert fonts.lacking(''.join(MANY)) == '' and fonts.lacking('a日b한😀日') == '日한😀'


def test_a_space_stays_with_its_word_and_latin_goes_back_to_the_first_font():
    found = [(font.name, piece) for font, piece in fonts.runs('Hola שלום 12 ok')]
    assert found == [('Noto Sans Medium', 'Hola '), ('Noto Sans Hebrew Medium', 'שלום '), ('Noto Sans Medium', '12 ok')]


def test_commands_in_the_words_are_only_words():
    line = drawn.script(Words('srt', (Cue(0, 1, r'{\b1}a\Nb\{'),)), Style(), (640, 360)).splitlines()[-1]
    assert '\\{\\b1\\}' in line and '\\N' not in line.replace('\\\u2060N', '')


def test_what_is_no_font_is_a_value_error(tmp_path):
    for number, data in enumerate((b'', b'not a font at all', (fonts.FOLDER / fonts.FILES[0]).read_bytes()[:300])):
        (tmp_path / f'{number}.ttf').write_bytes(data)
        with pytest.raises(ValueError):
            fonts.read(tmp_path / f'{number}.ttf')


def test_long_films_are_quick():
    import time
    many = tuple(Cue(number * 2, number * 2 + 1.5, f'Line {number} says привет') for number in range(5000))
    begun = time.monotonic()
    drawn.script(Words('srt', many), Style(), (1920, 1080))
    assert time.monotonic() - begun < 5
