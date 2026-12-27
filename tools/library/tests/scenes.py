"""Pictures of Library for ``design/shots_qt.py``. All videos are made by ffmpeg, in a temporary folder."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

LONG = ('Kayak weekend on the Soča, part 1, both cameras, colour corrected, final version (with the good sound from Sunday), full '
        'length for the club evening')
# (every ``seed`` is fixed: the pictures come out the same each time) name, picture, sound, what it says of itself, cover colour
MADE = [
    ('Films/Harbour at night.mp4', 'mandelbrot=s=640x360:r=24', 'aac', {'title': 'Harbour at night', 'year': '2024'}, '0x24526b'),
    ('Films/The long way home.mkv', 'gradients=s=640x272:r=24:c0=0x7a2f1d:c1=0xe0b070:x0=0:x1=640:seed=1', 'ac3', {'title': 'The long way home', 'year': '2019'}, '0x8a3b22'),
    ('Films/VID_20260217_213044.mov', 'testsrc2=s=360x640:r=30', 'aac', {}, ''),
    (f'Films/{LONG}.mp4', 'cellauto=s=640x360:r=24:rule=110:seed=1', 'aac', {}, ''),
    ('Series/Coastlines S01E01.mkv', 'life=s=640x360:r=24:mold=20:death_color=0x203040:life_color=0x60a0c0:seed=1', 'aac', {'title': 'North', 'year': '2023', 'show': 'Coastlines', 'season': 1, 'episode': 1}, '0x3c6e71'),
    ('Series/Coastlines S01E02.mkv', 'gradients=s=640x360:r=24:c0=0x204060:c1=0x90c0d0:seed=1', 'aac', {'title': 'Tides', 'year': '2023', 'show': 'Coastlines', 'season': 1, 'episode': 2}, '0x3c6e71'),
    ('Series/Coastlines S01E10.mkv', 'gradients=s=640x360:r=24:c0=0x406030:c1=0xd0d090:seed=1', 'dts', {'title': 'The lighthouse keepers', 'year': '2023', 'show': 'Coastlines', 'season': 1, 'episode': 10}, '0x3c6e71'),
    ('Series/old tape.avi', 'smptehdbars=s=640x480:r=25', 'mp3', {'title': 'Old tape'}, ''),
    ('Series/recording.ts', 'rgbtestsrc=s=640x360:r=25', 'aac', {}, ''),
]


def _make(temp: Path) -> Path:
    """The folders of videos, once per run."""
    from core import hidden, proc, tags
    top = temp / 'Videos'
    if top.exists():
        return top
    work = temp / 'work'
    work.mkdir()

    def one(numbered):
        number, (name, picture, sound, says, colour) = numbered
        target, plain = top / name, work / f'{number}{Path(name).suffix}'
        target.parent.mkdir(parents=True, exist_ok=True)
        codec = {'.avi': ['-c:v', 'mpeg4']}.get(plain.suffix, ['-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p'])
        more = ['-strict', '-2', '-ac', '2'] if sound == 'dts' else []
        hidden.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', picture, '-f', 'lavfi', '-i', 'sine=440',
                    '-t', str(4 + 2 * number), *codec, '-c:a', {'dts': 'dca', 'mp3': 'libmp3lame'}.get(sound, sound), *more, '-metadata:s:a:0', 'language=eng',
                    str(plain)], check=True, capture_output=True)
        changes = dict(says)
        if colour:
            cover = work / f'{number}.jpg'
            hidden.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-f', 'lavfi', '-i',
                        f'gradients=s=400x600:c0={colour}:c1=0xc8b89a:x0=0:y0=0:x1=400:y1=600:nb_colors=2:seed=1', '-frames:v', '1', str(cover)], check=True,
                       capture_output=True)
            changes['cover'] = tags.read_cover(cover)
        if changes:
            tags.write(plain, target, tags.checked(changes))
        else:
            plain.replace(target)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, enumerate(MADE)))
    (top / 'Series' / 'broken download.mp4').write_bytes(b'not a video' * 9000)
    return top


def _page(window, temp, filled: bool = True):
    from design.clips import wait_for
    window.show_tool('library')
    page = window.tool_widgets['library']
    page.panel.shown_key = page.editing = ''
    page.drafts.clear()
    page.outcomes.clear()
    page.saving = None
    if filled and not page.places:
        page.accept_files([_make(temp) / 'Films', _make(temp) / 'Series'])
    page.search.clear()
    page._search()
    if filled:
        wait_for(lambda: page.looking is None and all(video.ready for video in page.list.model().videos.values()))
        page.missing = []
        page._refresh()
    return page


def _choose(page, name: str):
    from design.clips import wait_for, wait_for_frames
    video = next(video for video in page.list.model().shown if name in video.path.name)
    page.list.clearSelection()
    page.list.choose(video.key)
    wait_for(lambda: page.opened is not None or 'broken' in name)
    wait_for(lambda: not page.background.busy())
    wait_for_frames()
    wait_for(lambda: not page.background.busy())
    return page


def empty(window, temp):
    page = _page(window, temp, filled=False)
    page.places = []
    page._refresh()


def listed(window, temp):
    _choose(_page(window, temp), 'Coastlines S01E10')


def plain(window, temp):
    _choose(_page(window, temp), 'VID_2026')


def long_name(window, temp):
    _choose(_page(window, temp), 'Kayak')


def no_place(window, temp):
    _choose(_page(window, temp), 'recording.ts')


def broken(window, temp):
    _choose(_page(window, temp), 'broken')


def nothing_found(window, temp):
    page = _page(window, temp)
    page.search.setText('penguins')
    page._search()


def reading(window, temp):
    """The first time: some files have been read, the rest is on its way."""
    from tools.library.logic import Video
    page = _page(window, temp)
    videos = list(page.list.model().videos.values())
    page.kept = videos
    page.list.model().videos = {video.key: video if number < 3 else Video(video.path, video.size, video.changed)
                                for number, video in enumerate(videos)}
    page.looking, page._to_read, page._read_count = SimpleNamespace(), 1204, 118
    window.jobs.submit('Look', 'Library', _busy, ask_before_close=False)
    page.list.arrange()
    page._refresh()
    page.looking = None


def missing(window, temp):
    from dataclasses import replace
    _ended(window)
    page = _page(window, temp)
    if hasattr(page, 'kept'):
        page.list.model().videos = {video.key: video for video in page.kept}
    page.kept = list(page.list.model().videos.values())
    page.list.model().videos = {video.key: replace(video, away='Series' in str(video.path)) for video in page.kept}
    page.missing = [place for place in page.places if 'Series' in place]
    page.list.arrange()
    page._refresh()
    page.list.choose(next(video.key for video in page.list.model().shown if video.away))


def _back(page):
    if hasattr(page, 'kept'):
        page.list.model().videos = {video.key: video for video in page.kept}
        page.list.arrange()
    return page


def many(window, temp):
    """Thousands of files: the list stays quick, the pictures come for what is seen."""
    from dataclasses import replace
    page = _back(_page(window, temp))
    page.kept = list(page.list.model().videos.values())
    more = [replace(video, path=video.path.with_name(f'{number:04d} {video.path.name}'), away=True) for number in range(500) for video in page.kept]
    page.list.model().videos = {video.key: video for video in [*page.kept, *more]}
    page.list.arrange()
    page._refresh()
    _choose(page, 'Harbour')


def edit(window, temp):
    page = _choose(_back(_page(window, temp)), 'Coastlines S01E02')
    page.edit()
    page.panel.form.boxes['title'].setText('Tides and storms')


def edit_covers(window, temp):
    """A new cover for a file with several cover pictures."""
    from tests.tag_help import picture
    edit(window, temp)
    form = window.tool_widgets['library'].panel.form
    form._pictures = 3
    form.set_cover(picture(temp, 'new-cover.jpg', 'teal'))


def edit_few(window, temp):
    page = _choose(_back(_page(window, temp)), 'VID_2026')
    page.edit()


def edit_wrong(window, temp):
    page = _choose(_back(_page(window, temp)), 'Coastlines S01E02')
    page.edit()
    page.panel.form.boxes['year'].setText('202')
    page.save('copy')


def _busy(job):
    while True:
        job.token.check()
        time.sleep(0.05)


def working(window, temp):
    from tools.library.ui import _Saving
    page = _choose(_back(_page(window, temp)), 'Coastlines S01E02')
    job = window.jobs.submit('Save', 'Library', _busy, ask_before_close=False)
    page.saving = _Saving('original', page.opened.video.key, page.opened.path, job)
    page._moved(0.62)


def _ended(window):
    for job in window.jobs.active():
        job.cancel()


def done(window, temp):
    from tools.library import work
    _ended(window)
    page = _choose(_back(_page(window, temp)), 'Coastlines S01E02')
    old = Path('C:/x/Originals backup/a.mkv')
    page.opened.change = {'time': '2026-12-22T20:15:00', 'old_version': str(old)}
    page.outcomes[page.opened.video.key] = work.Outcome('original', SimpleNamespace(
        path=page.opened.path, rebuilt=False, replaced=SimpleNamespace(in_recycle_bin=True, old_version=old)))
    page.panel.shown_key = ''
    page._show()


def failed(window, temp):
    from core.proof import Unproven
    from tools.library import work
    page = _choose(_back(_page(window, temp)), 'Coastlines S01E02')
    page.edit()
    page.panel.form.boxes['title'].setText('Tides and storms')
    page._say_problem(work.Outcome('original', problem=Unproven('build')))


SCENES = {'library-empty': empty, 'library-list': listed, 'library-plain': plain, 'library-long-name': long_name,
          'library-no-place': no_place, 'library-broken': broken, 'library-nothing-found': nothing_found, 'library-reading': reading,
          'library-missing': missing, 'library-many': many, 'library-edit': edit, 'library-edit-few': edit_few,
          'library-edit-covers': edit_covers,
          'library-edit-wrong': edit_wrong, 'library-working': working, 'library-done': done, 'library-failed': failed}
