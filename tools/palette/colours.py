"""The main colours of a picture. No Qt.

The colours are picked from pixels that are really in the picture, so a flat colour comes out exactly. Pixels are grouped
by how alike they look (in the OKLab colour space), starting from colours far from each other, so a small bright accent
is not lost beside a large dull area. Where there are fewer different colours than asked for, fewer come back.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from PIL import Image

SAMPLE = 256                # px, the longer side of what is looked at
SEEN = 128                  # alpha from which a pixel counts
ALIKE = 0.04                # OKLab: closer than this, two colours are one
ROUNDS = 12                 # of regrouping
SIZE_COUNTS = 0.75          # how much a colour's area weighs beside how different it is, when colours are picked


@dataclass(frozen=True)
class Colour:
    red: int
    green: int
    blue: int
    share: float            # of the picture, 0 to 1

    @property
    def rgb(self) -> tuple[int, int, int]:
        return self.red, self.green, self.blue

    @property
    def code(self) -> str:
        return f'#{self.red:02x}{self.green:02x}{self.blue:02x}'


def _lab(colour: tuple[int, int, int]) -> tuple[float, float, float]:
    """OKLab (B. Ottosson): equal steps look about equally different."""
    r, g, b = (part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4 for part in (v / 255 for v in colour))
    long = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    medium = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    short = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * long + 0.7936177850 * medium - 0.0040720468 * short,
            1.9779984951 * long - 2.4285922050 * medium + 0.4505937099 * short,
            0.0259040371 * long + 0.7827717662 * medium - 0.8086757660 * short)


def _apart(one, other) -> float:
    return (one[0] - other[0]) ** 2 + (one[1] - other[1]) ** 2 + (one[2] - other[2]) ** 2


def _buckets(picture: Image.Image) -> list[tuple[tuple[int, int, int], int]]:
    """(colour, how many pixels): near-equal pixels together, shown by the commonest one among them."""
    scale = min(1.0, SAMPLE / max(picture.size))
    size = max(1, round(picture.width * scale)), max(1, round(picture.height * scale))
    small = picture.convert('RGBA').resize(size, Image.Resampling.NEAREST)          # real pixels, none blended
    exact = Counter((r, g, b) for r, g, b, a in small.get_flattened_data() if a >= SEEN)
    grouped: dict[tuple, list] = {}
    for colour, count in exact.items():
        key = tuple(value >> 4 for value in colour)
        found = grouped.setdefault(key, [colour, 0, 0])             # commonest colour, its count, all together
        if count > found[1]:
            found[0], found[1] = colour, count
        found[2] += count
    return sorted(((colour, total) for colour, _most, total in grouped.values()), key=lambda item: (-item[1], item[0]))


def main_colours(picture: Image.Image, count: int) -> list[Colour]:
    """At most ``count`` colours, the largest share first; [] when nothing of the picture is visible."""
    buckets = _buckets(picture)
    if not buckets:
        return []
    labs = [_lab(colour) for colour, _weight in buckets]
    weights = [weight for _colour, weight in buckets]
    centres = [labs[0]]
    nearest = [_apart(lab, labs[0]) for lab in labs]
    while len(centres) < count:
        best = max(range(len(labs)), key=lambda i: nearest[i] * weights[i] ** SIZE_COUNTS)
        if nearest[best] < ALIKE ** 2:                          # only alike colours are left among the telling ones
            far = [i for i in range(len(labs)) if nearest[i] >= ALIKE ** 2]
            if not far:
                break
            best = max(far, key=lambda i: nearest[i] * weights[i] ** SIZE_COUNTS)
        centres.append(labs[best])
        nearest = [min(old, _apart(lab, labs[best])) for old, lab in zip(nearest, labs)]
    for _round in range(ROUNDS):
        members = [[] for _ in centres]
        for i, lab in enumerate(labs):
            members[min(range(len(centres)), key=lambda c: _apart(lab, centres[c]))].append(i)
        moved = [tuple(sum(labs[i][axis] * weights[i] for i in group) / sum(weights[i] for i in group) for axis in range(3))
                 if group else centres[c] for c, group in enumerate(members)]
        if moved == centres:
            break
        centres = moved
    total = sum(weights)
    found = []
    for centre, group in zip(centres, members):
        if not group:
            continue
        most = max(weights[i] for i in group)
        shown = min((i for i in group if weights[i] * 4 >= most), key=lambda i: _apart(labs[i], centre))
        found.append(Colour(*buckets[shown][0], share=sum(weights[i] for i in group) / total))
    return sorted(found, key=lambda colour: (-colour.share, colour.code))


def percentages(colours: list[Colour]) -> list[int]:
    """Whole percentages; a colour that is there never says 0."""
    return [max(1, round(colour.share * 100)) for colour in colours]
