"""Still pictures and contact sheets from real little videos."""
import pytest
from PySide6.QtGui import QImage

from conftest import ffmpeg, make_clip, snapshot
from core import media
from core.errors import Cancelled, FileProblem, MultitoolError
from tools.gifs import animate, logic, paint, stills
from tools.gifs.animate import FOLDER

from .helpers import Job, colour, files_in, number, numbered, pixel


@pytest.fixture
def videos(tmp_path):
    (tmp_path / 'videos').mkdir()
    return tmp_path / 'videos'


def read(path) -> QImage:
    image = QImage(str(path))
    assert not image.isNull(), path
    return image


@pytest.fixture
def sheet_cells(monkeypatch):
    """The frames and the words under them, as handed to the drawing."""
    seen = []
    draw = paint.sheet
    monkeypatch.setattr(paint, 'sheet', lambda layout, title, facts, cells: (seen.append((layout, title, facts, cells)),
                                                                             draw(layout, title, facts, cells))[1])
    return seen


@pytest.mark.parametrize('name, rate', [('a.mp4', '30'), ('b.mkv', '30000/1001'), ('c.ts', '30')])
def test_the_frame_shown_now_exactly(videos, guard, app_look, name, rate):
    clip = numbered(videos / name, rate=rate, seconds=3)
    fps = float(clip.video.fps)
    for wanted in (0, 39, 40, 41):                              # also right before and after a key frame
        saved = stills.save_stills(Job(), clip, [clip.video.start + (wanted + 0.9) / fps], logic.PNG, guard)
        assert [number(read(path)) for path in saved] == [wanted]
        assert saved[0].parent == guard.root / FOLDER and saved[0].suffix == '.png'
        assert logic.time_name(wanted / fps) in saved[0].name


@pytest.mark.parametrize('kind', [logic.PNG, logic.JPG])
def test_one_every_so_many_seconds(videos, guard, app_look, kind):
    clip = media.read(make_clip(videos / 'beach.mp4', seconds=6))       # red, lime, blue, yellow, magenta, cyan
    before = snapshot(videos)
    times = logic.still_times(logic.Part(0.5, 5.5), 2)
    moved = []
    saved = stills.save_stills(Job(), clip, times, kind, guard, moved=lambda done, total: moved.append((done, total)))
    assert [colour(read(path)) for path in saved] == ['red', 'blue', 'magenta']
    assert [path.name for path in saved] == [f'beach, 0m0{time}0s.{kind}' for time in ('0.5', '2.5', '4.5')]
    assert {path.parent for path in saved} == {guard.root / FOLDER / 'beach, pictures'}
    assert moved == [(1, 3), (2, 3), (3, 3)] and snapshot(videos) == before
    assert read(saved[0]).size().toTuple() == (160, 90)
    again = stills.save_stills(Job(), clip, times, kind, guard)
    assert again[0].parent.name == 'beach, pictures (1)' and all(path.is_file() for path in saved)
    one = [stills.save_stills(Job(), clip, [2.5], kind, guard)[0] for _ in range(2)]
    assert one[0] != one[1] and all(path.is_file() for path in one)


def test_a_very_long_video(videos, guard, app_look):
    ffmpeg('-f', 'lavfi', '-i', 'color=red:s=64x36:r=1:d=3900', '-c:v', 'libx264', '-preset', 'ultrafast', videos / 'long.mp4')
    clip = media.read(videos / 'long.mp4')
    saved = stills.save_stills(Job(), clip, logic.still_times(logic.Part(0.0, logic.length(clip)), 900), logic.JPG, guard)
    assert [path.name for path in saved] == [f'long, {time}.jpg' for time in
                                             ('0m00.00s', '15m00.00s', '30m00.00s', '45m00.00s', '1h00m00.00s')]


def test_stopping_stills_leaves_nothing(videos, guard, app_look):
    clip = media.read(make_clip(videos / 'beach.mp4', seconds=6))
    job = Job()
    with pytest.raises(Cancelled):
        stills.save_stills(job, clip, [0.5, 1.5, 2.5, 3.5, 4.5, 5.5], logic.PNG, guard,
                           moved=lambda *_: job.token.cancel())
    assert files_in(guard.root) == [] and list((guard.root / FOLDER).iterdir()) == []


def test_the_sheet_in_order_with_its_times(videos, guard, app_look, sheet_cells):
    clip = media.read(make_clip(videos / 'beach.mp4', seconds=6))
    before = snapshot(videos)
    saved = stills.save_sheet(Job(), clip, logic.Part(0.0, 6.0), 3, 2, logic.PNG, guard)
    layout, title, facts, cells = sheet_cells[0]
    assert [cell.words for cell in cells] == ['0:00.50', '0:01.50', '0:02.50', '0:03.50', '0:04.50', '0:05.50']
    assert title == 'beach.mp4' and '160×90' in facts and '0:06' in facts
    image = read(saved)
    assert saved.name == 'beach, picture sheet.png' and image.size().toTuple() == (layout.width, layout.height)
    assert image.pixelColor(2, 2).name() == '#121212', 'sheets saved before and after an update look the same'
    found = []
    for place in range(6):
        across, down = place % 3, place // 3
        x = (layout.width - 3 * layout.cell[0] - 2 * layout.gap) // 2 + across * (layout.cell[0] + layout.gap)
        y = layout.margin + layout.head + down * (layout.cell[1] + layout.line + layout.gap)
        found.append(colour(image, x + layout.cell[0] // 2, y + layout.cell[1] // 2))
    assert found == ['red', 'lime', 'blue', 'yellow', 'magenta', 'cyan']
    assert snapshot(videos) == before
    assert stills.save_sheet(Job(), clip, logic.Part(0.0, 6.0), 3, 2, logic.PNG, guard).name == 'beach, picture sheet (1).png'


def test_a_sheet_of_a_marked_part_says_so(videos, guard, app_look, sheet_cells):
    clip = media.read(make_clip(videos / 'beach.mp4', seconds=6))
    stills.save_sheet(Job(), clip, logic.Part(2.0, 4.0), 2, 1, logic.JPG, guard)
    _, _, facts, cells = sheet_cells[0]
    assert [cell.words for cell in cells] == ['0:02.50', '0:03.50'] and '0:02' in facts and '0:04' in facts
    assert [colour(cell.picture) for cell in cells] == ['blue', 'yellow']


def test_a_turned_video_stands_upright_on_the_sheet(videos, guard, app_look, sheet_cells):
    make_clip(videos / 'flat.mp4', seconds=2)
    ffmpeg('-display_rotation', '90', '-i', videos / 'flat.mp4', '-c', 'copy', videos / 'phone.mp4')
    clip = media.read(videos / 'phone.mp4')
    stills.save_sheet(Job(), clip, logic.Part(0.0, 2.0), 2, 1, logic.PNG, guard)
    layout = sheet_cells[0][0]
    assert layout.cell == (90, 160) and sheet_cells[0][3][0].picture.size().toTuple() == (90, 160)
    saved = stills.save_stills(Job(), clip, [0.5], logic.PNG, guard)
    assert read(saved[0]).size().toTuple() == (90, 160)


def test_hdr_stills_have_normal_colours(videos, guard, app_look):
    ffmpeg('-f', 'lavfi', '-i', 'color=black:s=160x90:r=10:d=1,format=yuv420p10le,geq=lum=64+876*0.5807:cb=512:cr=512,'
           'setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc', '-c:v', 'ffv1', videos / 'hdr.mkv')
    saved = stills.save_stills(Job(), media.read(videos / 'hdr.mkv'), [0.5], logic.PNG, guard)
    red, green, blue = pixel(read(saved[0]), 80, 45)
    assert 205 < green < 240 and max(red, green, blue) - min(red, green, blue) <= 4      # white paper stays white


@pytest.mark.parametrize('share', [0.4, 0.8])
def test_a_cut_off_video_never_gives_a_picture_of_the_wrong_moment(videos, guard, app_look, share):
    whole = videos / 'whole.mp4'
    make_clip(whole, seconds=4, extra=('-movflags', '+faststart'))
    half = videos / 'half.mp4'
    data = whole.read_bytes()
    half.write_bytes(data[:int(len(data) * share)])
    clip = media.read(half)
    part = logic.Part(2.5, 3.9)
    for work in (lambda: stills.save_stills(Job(), clip, [0.5, 3.8], logic.PNG, guard),
                 lambda: stills.save_sheet(Job(), clip, part, 2, 2, logic.PNG, guard),
                 lambda: animate.make(Job(), clip, animate.Spec(logic.GIF, part, 0, 10.0, logic.FOREVER), guard, 'half')):
        with pytest.raises(MultitoolError) as problem:
            work()
        assert str(problem.value).strip().endswith('.') and files_in(guard.root) == []


def test_sound_that_goes_on_after_the_picture_is_no_damage(videos, guard, app_look):
    make_clip(videos / 'short.mp4', seconds=2)
    for name in ('long.mp4', 'long.mkv'):
        ffmpeg('-i', videos / 'short.mp4', '-f', 'lavfi', '-i', 'sine=d=5', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
               videos / name)
        clip = media.read(videos / name)
        saved = stills.save_stills(Job(), clip, [1.95, logic.length(clip) - 0.05], logic.PNG, guard)
        assert [colour(read(path)) for path in saved] == ['lime', 'lime']


def test_a_video_replaced_since_it_was_opened(videos, guard, app_look):
    """The new file at that name is what gets used; a sound file in its place is said in everyday words."""
    make_clip(videos / 'beach.mp4', seconds=2)
    clip = media.read(videos / 'beach.mp4')
    make_clip(videos / 'beach.mp4', seconds=4)
    saved = stills.save_stills(Job(), clip, [2.5], logic.PNG, guard)
    assert colour(read(saved[0])) == 'blue'
    ffmpeg('-f', 'lavfi', '-i', 'sine=d=1', '-c:a', 'aac', videos / 'beach.mp4')
    with pytest.raises(MultitoolError) as problem:
        stills.save_stills(Job(), clip, [0.5], logic.PNG, guard)
    assert 'beach.mp4' in str(problem.value)


def test_an_hd_video_without_colour_tags_keeps_its_colours(videos, guard, app_look, sheet_cells):
    """Read the old (SD) way, this red would come out as (187, 45, 32)."""
    ffmpeg('-f', 'lavfi', '-i', 'color=0xC83C1E:s=1280x720:r=10:d=1,format=rgb24', '-vf',
           'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,'
           'setparams=colorspace=unknown:color_primaries=unknown:color_trc=unknown', '-c:v', 'libx264', '-preset', 'ultrafast',
           videos / 'hd.mp4')
    clip = media.read(videos / 'hd.mp4')
    assert animate.untagged_hd(clip)
    saved = stills.save_stills(Job(), clip, [0.5], logic.PNG, guard)
    stills.save_sheet(Job(), clip, logic.Part(0.0, 1.0), 2, 1, logic.PNG, guard)
    made = animate.make(Job(), clip, animate.Spec(logic.GIF, logic.Part(0.0, 0.5), 320, 10.0, logic.FOREVER), guard, 'hd')
    for image in (read(saved[0]), sheet_cells[0][3][0].picture, read(made.path)):
        assert pixel(image, image.width() // 2, image.height() // 2) == pytest.approx((200, 60, 30), abs=5)
    assert all(not path.startswith('raw') for path in files_in(guard.root))


def test_an_hd_video_without_colour_tags_still_gives_the_exact_frame(videos, guard, app_look):
    clip = numbered(videos / 'hd.mp4', seconds=3, filters=',scale=1280:720:flags=neighbor')
    assert animate.untagged_hd(clip)
    for wanted in (0, 39, 40, 41, 89):
        saved = stills.save_stills(Job(), clip, [(wanted + 0.9) / 30], logic.PNG, guard)
        assert number(read(saved[0])) == wanted


@pytest.mark.parametrize('problem', [FileProblem('There is no room on the drive.'), Cancelled()])
def test_several_pictures_are_all_saved_or_none(videos, guard, app_look, monkeypatch, problem):
    clip = media.read(make_clip(videos / 'a.mp4', seconds=3))
    publish, calls = guard.finalize, []

    def third_fails(*args, **options):
        calls.append(args)
        if len(calls) == 3:
            raise problem
        return publish(*args, **options)
    monkeypatch.setattr(guard, 'finalize', third_fails)
    with pytest.raises(type(problem)):
        stills.save_stills(Job(), clip, [0.0, 0.5, 1.0, 1.5], logic.PNG, guard)
    assert len(calls) == 3 and not files_in(guard.root)
    assert [path.name for path in (guard.root / FOLDER).iterdir()] == []
