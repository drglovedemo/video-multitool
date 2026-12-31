"""The pictures of the app in README.md, all made again with one command (development tool, not part of the app).

    python design/preview.py [--only trim,player] [--out docs/screenshots]

Nothing opens on the screen. The footage is drawn (``design/drawn.py``), the names are made up, and a picture with a folder or
name of this computer in it is not saved. Each picture is made by ``shots_qt.py`` in a program of its own, so that none shows
what another left behind. Look at every picture before committing it.
"""
from __future__ import annotations

import argparse
import getpass
import os
import socket
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FOLDER = ROOT / 'docs' / 'screenshots'
SIZE = '1280x800'
NAMES = {'coast': 'Lighthouse walk.mp4', 'skate': 'Mountain cabin.mov', 'pancakes': 'City lights.mp4', 'kayak': 'Kayak morning.mp4',
         'fireworks': 'New Year fireworks.mp4'}
# name in the folder, film, seconds, what it says of itself, view and place of its cover
LIBRARY = [
    ('Films/Harbour at night.mp4', 'pancakes', 84, {'title': 'Harbour at night', 'year': '2024'}, 'city_night', 0.1),
    ('Films/The long way home.mp4', 'skate', 172, {'title': 'The long way home', 'year': '2019'}, 'mountains', 0.75),
    ('Films/Kayak morning.mp4', 'kayak', 208, {'title': 'Kayak morning', 'year': '2025'}, 'lake', 0.35),
    ('Films/New Year fireworks.mp4', 'fireworks', 64, {'title': 'New Year fireworks', 'year': '2026'}, 'city_fireworks', 0.4),
    ('Series/Coastlines S01E01.mp4', 'coast', 124, {'title': 'North', 'year': '2023', 'show': 'Coastlines', 'season': 1, 'episode': 1},
     'evening_coast', 0.95),
    ('Series/Coastlines S01E02.mp4', 'coast', 96, {'title': 'Tides', 'year': '2023', 'show': 'Coastlines', 'season': 1, 'episode': 2},
     'morning_dunes', 0.7),
    ('Series/Coastlines S01E03.mp4', 'coast', 116, {'title': 'The lighthouse keepers', 'year': '2023', 'show': 'Coastlines', 'season': 1,
                                                    'episode': 3}, 'night_coast', 0.05),
]


# what is said in the film of the Subtitles picture: from, to (seconds), words
SPOKEN = [(4.0, 6.5, 'I thought you would be asleep by now.'), (7.2, 10.4, 'The last bus left at ten past one.\nI walked.'),
          (12.5, 15.0, 'All the way from the harbour?'), (16.1, 19.3, 'It is not that far. And the rain stopped.'),
          (24.0, 26.2, 'You could have called, you know.'), (27.0, 28.6, 'My phone was off.'), (41.5, 43.9, 'There is soup on the stove.'),
          (58.0, 60.8, 'What time do you leave tomorrow?'), (61.5, 63.4, "Early. Don't get up."), (95.0, 98.2, 'Look, the lamp is on again.'),
          (112.4, 115.0, 'Somebody is still out there.')]


# ----- the scenes: the pages' own from tools/<id>/tests/scenes.py, with everyday content -----
def convert(window, temp):
    """Two done, one being converted, two waiting: nothing is really converted."""
    from tools.convert.tests import scenes
    page, listed = scenes._filled(window, temp)
    for row, share in zip(listed, (0.31, 0.27)):
        row.set_state('done', percent=100, made=SimpleNamespace(path=row.path, size=round(row.clip.size * share), notes=()))
    listed[2].set_state('working')
    listed[2].moved(62, 19)
    for row in listed[3:]:
        row.set_state('waiting')
    page.command.show_working(True)
    window.jobs.submit('Convert', 'Convert', scenes._busy, ask_before_close=False)
    window.bus.status.emit('convert', 'Converting 3 of 5. About 2 minutes left.')


def trim(window, temp):
    from tools.trim.tests import scenes
    scenes.exact(window, temp)


def player(window, temp):
    from design import clips
    from tools.player.tests import scenes
    page, files = scenes._page(window), clips.samples(temp)
    files[0].with_suffix('.srt').write_text('1\n00:00:00,100 --> 00:03:00,000\nThe tide is lower than yesterday.\n', 'utf-8')
    page.accept_files(files)
    clips.wait_for(lambda: len(page.session.queue) == len(files) and page.session.clip is not None)
    scenes._show(page, 0, 0.12)              # (subtitles beside a video are shown by themselves)
    clips.wait_for(lambda: all(entry in page.session.pictures for entry in page.session.queue.entries), 60)    # each row's small picture


def song(window, temp):
    from design import drawn
    from tools.song_video.tests import samples, scenes
    views = (drawn.city_night, drawn.evening_coast, drawn.lake, drawn.snow_night)
    samples.painting = lambda path, number, size=(1200, 1200): drawn.frame(views[number], 0.4, path, size, (0.0, 0.5, 0.35, 0.8)[number])
    scenes.part(window, temp)


def library(window, temp):
    from conftest import ffmpeg
    from core import tags
    from design import clips, drawn
    from tools.library.tests import scenes
    work = temp / 'work'
    work.mkdir()
    for number, (name, key, seconds, says, view, place) in enumerate(LIBRARY):
        plain, cover, target = work / f'{number}.mp4', work / f'{number}.png', temp / 'Videos' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg('-i', clips.FOOTAGE / f'{key}.mp4', '-t', seconds, '-c', 'copy', '-metadata:s:a:0', 'language=eng', plain)
        drawn.frame(getattr(drawn, view), 0.4, cover, (400, 600), place)
        tags.write(plain, target, tags.checked(says | {'cover': tags.read_cover(cover)}))
    scenes._choose(scenes._page(window, temp), 'S01E03')


def gifs(window, temp):
    from tools.gifs.tests import scenes
    page = scenes._open(window, temp, video=3, limit='8 MB')
    scenes._mark(page, 0.08, 0.13)
    scenes._go(page, 0.1)


def subtitles(window, temp):
    """A film with its subtitles about to be made part of the picture."""
    from design import clips
    from tools.subtitles.tests import scenes
    video = clips.samples(temp)[0]
    stamp = lambda seconds: f'00:{int(seconds) // 60:02}:{int(seconds) % 60:02},{round(seconds % 1 * 1000):03}'
    video.with_name(f'{video.stem}.en.srt').write_text(
        ''.join(f'{number}\n{stamp(start)} --> {stamp(end)}\n{words}\n\n' for number, (start, end, words) in enumerate(SPOKEN, 1)), 'utf-8')
    window.show_tool('subtitles')
    page = window.tool_widgets['subtitles']
    page.how.set_value('burn')
    page._choose('how', 'burn')
    page.accept_files([str(video)])
    clips.wait_for(lambda: page.clip is not None and not window.jobs.active())
    scenes.settle(page)
    page.look.picked.emit('box')
    page.table.selectRow(2)
    scenes.settle(page)


# file in docs/screenshots: scene, light or dark
PICTURES = {'convert': (convert, 'dark'), 'trim': (trim, 'light'), 'player': (player, 'dark'), 'subtitles': (subtitles, 'dark'),
            'library': (library, 'light'), 'song-to-video': (song, 'dark'), 'gifs': (gifs, 'light')}


# ----- nothing of this computer in a picture -----
def neutral(window, temp: Path):
    """The throw-away folder is shown as an everyday one. Any other sign of this computer stops the work."""
    from PySide6.QtWidgets import QAbstractButton, QLabel, QLineEdit
    private = [str(temp), str(Path.home()), Path.home().name, getpass.getuser(), socket.gethostname()]
    for part in [*window.findChildren(QLabel), *window.findChildren(QAbstractButton), *window.findChildren(QLineEdit)]:
        words = part.text()
        for folder in (str(temp.resolve()), str(temp)):
            if folder in words:
                words = words.replace(folder, 'D:' if os.name == 'nt' else '/Volumes/Media')
                part.setText(words)
        if part.isVisible() and any(word.lower() in words.lower() for word in private if len(word) > 2):
            raise SystemExit('A picture would show a name or folder of this computer. Nothing was saved.')


def one(name: str, footage: Path, out: Path) -> int:
    """In a program of its own: one picture."""
    from design import clips, shots_qt
    scene, mode = PICTURES[name]
    clips.FOOTAGE, clips.NAMES = footage, NAMES

    def shown(window, temp):
        scene(window, temp)
        neutral(window, temp)
    shots_qt.scenes_of_all = lambda: {name: shown}
    return shots_qt.main(['--out', str(out), '--size', SIZE, '--mode', mode, '--only', name])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--only', default='', help='comma-separated: ' + ', '.join(PICTURES))
    parser.add_argument('--out', default=str(FOLDER))
    parser.add_argument('--one', nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.one:
        return one(args.one[0], Path(args.one[1]), Path(args.one[2]))
    names = [name for name in args.only.split(',') if name] or list(PICTURES)
    if unknown := set(names) - set(PICTURES):
        parser.error(f'no such picture: {", ".join(sorted(unknown))}; there are {", ".join(PICTURES)}')

    from PIL import Image

    from core import hidden
    from design import drawn
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='video-multitool-preview-', ignore_cleanup_errors=True) as base:
        footage, made, work = (Path(base) / part for part in ('footage', 'made', 'work'))
        work.mkdir()
        for key in drawn.FILMS:
            print('drawing', key, flush=True)
            drawn.film(key, footage)
        for name in names:
            done = hidden.run([sys.executable, __file__, '--one', name, str(footage), str(made)], cwd=ROOT, capture_output=True, encoding='utf-8',
                              errors='replace', env=os.environ | {'TEMP': str(work), 'TMP': str(work), 'TMPDIR': str(work), 'PYTHONUTF8': '1'})
            picture = next(made.glob(f'{name}-*.png'), None) if done.returncode == 0 else None
            if picture is None:
                print(f'{name} could not be made:\n{(done.stdout + done.stderr)[-3000:]}')
                return 1
            with Image.open(picture) as image:
                image.convert('RGB').save(out / f'{name}.png', optimize=True)
            print(f'{name}.png', (out / f'{name}.png').stat().st_size // 1024, 'KB', flush=True)
    print('Now look at each picture, then commit them with the change.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
