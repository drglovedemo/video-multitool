"""The arithmetic, held to what Convert itself expects."""
import importlib
from fractions import Fraction
from types import SimpleNamespace

import pytest

from core.encode import fit
from core.encode.limits import DISCORD
from core.encode.settings import Settings
from tools.size_calc import logic

plan = importlib.import_module('core.encode.plan')       # ``core.encode.plan`` names the function there
CHOICES = [(picture, rate, codec, sound) for picture in logic.PICTURES for rate in logic.RATES for codec in logic.CODECS
           for sound in (True, False)]


@pytest.mark.parametrize('quality', logic.QUALITIES)
@pytest.mark.parametrize('picture, rate, codec, sound', CHOICES)
def test_a_size_is_what_convert_expects(quality, picture, rate, codec, sound):
    clip = SimpleNamespace(seconds=None, size=0)                        # nothing known of a source
    chosen = SimpleNamespace(audio=[SimpleNamespace(channels=2)] if sound else [])
    settings = Settings(quality=quality, codec=codec, format='mkv', sound_kbps=logic.SOUND_KBPS)
    expected = plan._guess(clip, settings, chosen, logic.PICTURES[picture], Fraction(int(rate)), 600)
    assert logic.bytes_for(600, quality, picture, rate, codec, sound) == expected


@pytest.mark.parametrize('limit', [1_000_000, 19_000_000, 950_000_000])
@pytest.mark.parametrize('quality', logic.QUALITIES)
def test_the_length_that_fits_makes_a_file_of_that_size(limit, quality):
    seconds = logic.seconds_under(limit, quality, '720', '30', 'h264', True)
    assert abs(logic.bytes_for(seconds, quality, '720', '30', 'h264', True) - limit) <= 1


def test_better_quality_fits_less_and_a_thriftier_codec_more():
    high, good, small = (logic.seconds_under(19_000_000, q, '1080', '30', 'h264', True) for q in logic.QUALITIES)
    assert high < good < small
    assert logic.seconds_under(19_000_000, 'good', '1080', '30', 'av1', True) > good
    assert logic.seconds_under(19_000_000, 'good', '1080', '60', 'h264', True) < good
    assert logic.seconds_under(19_000_000, 'good', '1080', '30', 'h264', False) > good


@pytest.mark.parametrize('picture, rate, codec, sound', CHOICES)
def test_the_most_is_where_convert_stops(picture, rate, codec, sound):
    limit = DISCORD['free'].target
    most = logic.longest(limit, picture, rate, codec, sound)

    def fitted(seconds):
        return fit.fit(limit, seconds, size=logic.PICTURES[picture], box=None, fps=Fraction(int(rate)), most_fps=None,
                       codec=codec, sounds=int(sound), sound_kbps=logic.SOUND_KBPS)
    assert not isinstance(fitted(most), int) and isinstance(fitted(most + 1), int)
    assert most > logic.seconds_under(limit, 'small', picture, rate, codec, sound)


def test_a_size_too_small_for_anything():
    assert logic.longest(1000, '1080', '60', 'h264', True) == 0
    assert logic.seconds_under(1000, 'good', '1080', '30', 'h264', True) == 0


def test_the_targets_are_convert_s():
    assert logic.target_bytes('free', 5) == DISCORD['free'].target and logic.target_bytes('custom', 5) == 5_000_000


def test_the_sizes_and_the_sound_are_those_convert_offers():
    convert = pytest.importorskip('tools.convert.logic')
    assert logic.PICTURES == {key: size for key, size in convert.SIZES.items() if size}
    assert logic.SOUND_KBPS == convert.SOUND_KBPS[convert.DEFAULTS['sound']]
