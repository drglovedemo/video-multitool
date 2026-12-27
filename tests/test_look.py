"""Both looks, measured (DESIGN.md): one palette with the same names in light and dark, words and outlines that can be read on every
ground they stand on, square corners in Monitors, and colours that come from the looks' own files only."""
import re
from pathlib import Path

import pytest
from PySide6.QtGui import QColor

from core import theme

ROOT = Path(__file__).resolve().parent.parent
MODES = ['light', 'dark']
BOTH = [(look, mode) for look in theme.LOOKS for mode in MODES]


def luminance(colour: str) -> float:
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4
    c = QColor(colour)
    return 0.2126 * channel(c.red()) + 0.7152 * channel(c.green()) + 0.0722 * channel(c.blue())


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


WORDS = [('text', back) for back in ('ground', 'raised', 'field', 'hover', 'pressed', 'selection')]
WORDS += [('muted', back) for back in ('ground', 'raised', 'field', 'hover')]
WORDS += [('warning', back) for back in ('ground', 'raised', 'field')] + [('on_inverse', 'inverse')]
SHAPES = [('edge', 'ground'), ('edge', 'raised'), ('edge', 'field'), ('live', 'ground'), ('warning', 'ground'), ('inverse', 'ground'), ('inverse', 'raised'),
          ('text', 'ground')]


@pytest.mark.parametrize('look, mode', BOTH)
@pytest.mark.parametrize('words, back', WORDS)
def test_words_can_be_read(look, mode, words, back):
    palette = theme.LOOKS[look].palette(mode)
    assert contrast(palette[words], palette[back]) >= 4.5, round(contrast(palette[words], palette[back]), 2)


@pytest.mark.parametrize('look, mode', BOTH)
@pytest.mark.parametrize('shape, back', SHAPES)
def test_outlines_and_signs_can_be_seen(look, mode, shape, back):
    palette = theme.LOOKS[look].palette(mode)
    assert contrast(palette[shape], palette[back]) >= 3.0, round(contrast(palette[shape], palette[back]), 2)


def test_every_palette_has_the_same_names():
    palettes = [theme.LOOKS[look].palette(mode) for look, mode in BOTH]
    assert all(set(palette) == set(theme.DARK) for palette in palettes)
    assert all(QColor(colour).isValid() for palette in palettes for colour in palette.values())


@pytest.mark.parametrize('mode', MODES)
def test_the_small_arrows_have_the_text_colour(mode):
    """Pictures in the style sheet cannot read the palette."""
    drawn = (ROOT / 'assets' / 'icons' / f'caret-{"light" if mode == "dark" else "dark"}.svg').read_text('utf-8')
    assert f'fill="{theme.PALETTES[mode]["text"]}"' in drawn
    switched_off = (ROOT / 'assets' / 'icons' / f'caret-{"light" if mode == "dark" else "dark"}-off.svg').read_text('utf-8')
    assert f'fill="{theme.PALETTES[mode]["muted"]}"' in switched_off


@pytest.mark.parametrize('mode', MODES)
def test_every_corner_of_monitors_is_square(mode):
    assert set(re.findall(r'radius:\s*(\S+?);', theme.build_qss(theme.PALETTES[mode]))) <= {'0', '0px'}


def test_colours_stand_in_the_looks_own_files_only():
    literal = re.compile(r'''['"]#[0-9a-fA-F]{3,8}['"]|QColor\(\s*\d''')
    files = [path for folder in ('core', 'app', 'tools') for path in (ROOT / folder).rglob('*.py')
             if 'tests' not in path.parts and path.name not in ('theme.py', 'monochrome.py')]
    found = [f'{path.relative_to(ROOT)}: {line.strip()}' for path in files
             for line in path.read_text('utf-8').splitlines() if literal.search(line)]
    assert found == []
