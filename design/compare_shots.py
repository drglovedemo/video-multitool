"""Compares two folders of pictures by ``design/shots_qt.py``, pixel by pixel (development tool, not part of the app).

    python design/compare_shots.py before after [--show differences]

Says which pictures differ, by how many pixels and where, and which are missing. ``--show``: a folder for one picture per difference: before,
after, and what differs in red. Ends with 1 if anything differs. Two runs of the same code show which pictures are never quite the same (``--among``:
a third folder; what differs there already does not count)."""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops


def difference(before: Path, after: Path):
    """(number of pixels that differ, their box, the pictures and a mask), or None when the pictures are the same."""
    with Image.open(before) as one, Image.open(after) as two:
        one, two = one.convert('RGB'), two.convert('RGB')
    if one.size != two.size:
        return one.size[0] * one.size[1], (0, 0, *two.size), one, two, None
    apart = ImageChops.difference(one, two)
    box = apart.getbbox()
    if box is None:
        return None
    red, green, blue = apart.split()
    mask = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(lambda value: 255 if value else 0)
    return mask.histogram()[255], box, one, two, mask


def compare(before: Path, after: Path) -> tuple[dict, list[str], int]:
    """(name -> difference, names found in one folder only, how many were compared)"""
    first, second = ({path.name for path in folder.glob('*.png')} for folder in (before, after))
    both = sorted(first & second)
    with ThreadPoolExecutor(6) as pool:
        found = {name: apart for name, apart in zip(both, pool.map(lambda name: difference(before / name, after / name), both)) if apart}
    return found, sorted(first ^ second), len(both)


def show(name: str, found, folder: Path):
    _, _, one, two, mask = found
    marked = two.copy()
    if mask is not None:
        marked.paste((255, 0, 0), mask=mask)
    sheet = Image.new('RGB', (one.width + two.width + marked.width + 20, max(one.height, two.height)), 'white')
    for x, picture in ((0, one), (one.width + 10, two), (one.width + two.width + 20, marked)):
        sheet.paste(picture, (x, 0))
    folder.mkdir(parents=True, exist_ok=True)
    sheet.save(folder / name)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--show', type=Path)
    parser.add_argument('--among', type=Path, help='the same as "before", made a second time')
    args = parser.parse_args(argv)
    found, alone, count = compare(args.before, args.after)
    restless = compare(args.before, args.among)[0] if args.among else {}
    for name, apart in found.items():
        print(f'{name}: {apart[0]} pixels, in {apart[1]}' + (' (it differs without a change, too)' if name in restless else ''))
        if args.show:
            show(name, apart, args.show)
    for name in alone:
        print(f'{name}: only in one of the two')
    changed = len(set(found) - set(restless))
    print(f'{count} compared, {changed} differ, {len(set(found) & set(restless))} differ also without a change, {len(alone)} only in one folder')
    return 1 if changed or alone or not count else 0


if __name__ == '__main__':
    sys.exit(main())
