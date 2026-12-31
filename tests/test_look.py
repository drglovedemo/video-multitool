"""The look, measured (DESIGN.md): one palette with the same names in light and dark, words and outlines that can be read on every
ground they stand on, and colours that come from one file only."""
import re
from pathlib import Path

import pytest
from PySide6.QtGui import QColor

from core import theme

ROOT = Path(__file__).resolve().parent.parent
MODES = ['light', 'dark']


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
WORDS += [('muted', back) for back in ('ground', 'raised', 'field', 'hover', 'selection')]
WORDS += [('warning', back) for back in ('ground', 'raised', 'field')] + [('on_inverse', 'inverse'), ('on_inverse', 'muted')]       # (a filled key, and pressed)
SHAPES = [('edge', 'ground'), ('edge', 'raised'), ('edge', 'field'), ('live', 'ground'), ('warning', 'ground'), ('inverse', 'ground'), ('inverse', 'raised'),
          ('text', 'ground')]


@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('words, back', WORDS)
def test_words_can_be_read(mode, words, back):
    palette = theme.PALETTES[mode]
    assert contrast(palette[words], palette[back]) >= 4.5, round(contrast(palette[words], palette[back]), 2)


@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('shape, back', SHAPES)
def test_outlines_and_signs_can_be_seen(mode, shape, back):
    palette = theme.PALETTES[mode]
    assert contrast(palette[shape], palette[back]) >= 3.0, round(contrast(palette[shape], palette[back]), 2)


def test_both_palettes_have_the_same_names():
    palettes = theme.PALETTES.values()
    assert set(theme.PALETTES) == set(MODES) and set(theme.DARK) == set(theme.LIGHT)
    assert all(QColor(colour).isValid() for palette in palettes for colour in palette.values())


@pytest.mark.parametrize('mode', MODES)
def test_the_small_arrows_have_the_text_colour(mode):
    """Pictures in the style sheet cannot read the palette: near enough that nobody sees a difference."""
    for ending, role in (('', 'text'), ('-off', 'muted')):
        drawn = (ROOT / 'assets' / 'icons' / f'caret-{"light" if mode == "dark" else "dark"}{ending}.svg').read_text('utf-8')
        colour = re.search(r'fill="(#[0-9a-f]{6})"', drawn)[1]
        assert contrast(colour, theme.PALETTES[mode][role]) < 1.2, (colour, role)


@pytest.mark.parametrize('mode', MODES)
def test_nothing_is_red(mode):
    """Greys only; amber for problems is the one colour."""
    assert all(colour[1:3] == colour[3:5] == colour[5:7] for role, colour in theme.PALETTES[mode].items() if role != 'warning')


def test_colours_stand_in_one_file_only():
    literal = re.compile(r'''['"]#[0-9a-fA-F]{3,8}['"]|QColor\(\s*\d''')
    files = [path for folder in ('core', 'app', 'tools') for path in (ROOT / folder).rglob('*.py')
             if 'tests' not in path.parts and path.name != 'theme.py']
    found = [f'{path.relative_to(ROOT)}: {line.strip()}' for path in files
             for line in path.read_text('utf-8').splitlines() if literal.search(line)]
    assert found == []
