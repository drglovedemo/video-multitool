"""The equalizer's room and its limiter, silence and damaged sound: sums on samples, and the player with a recorder in the speaker's place.
Nothing is ever played aloud."""
from __future__ import annotations

import math
import random
import time
from array import array

import pytest

from core.playback import equalizer, limiter, sound
from tests.test_playback import RATE, clip, level, opened, player, speakers, tone  # noqa: F401 (fixtures)

BASS = (6, 5, 4, 2, 0, 0, 0, 0, 0, 0)


def through(gains, samples, volume=1.0, fade=1.0):
    return equalizer.Equalizer(RATE, gains, volume, fade).process(samples)


# ----- the room a volume leaves -----

def test_a_boost_is_louder_where_the_volume_leaves_room():
    low, high = tone(62, 1, 0.2), tone(4000, 1, 0.2)
    flat = [level(through([0] * 10, sounding, 0.25), hertz) for sounding, hertz in ((low, 62), (high, 4000))]
    bass = [level(through(BASS, sounding, 0.25), hertz) for sounding, hertz in ((low, 62), (high, 4000))]
    assert bass[0] - flat[0] == pytest.approx(equalizer.curve(BASS, [62], RATE)[0], abs=0.6)
    assert bass[1] - flat[1] == pytest.approx(0, abs=0.3)       # and the rest stays as loud as it was


def test_at_full_volume_the_rest_gets_softer_but_less_than_the_whole_boost():
    boost = equalizer.boost_of(equalizer.clean(BASS))
    rest = level(through(BASS, tone(4000, 1, 0.2)), 4000) - level(tone(4000, 1, 0.2), 4000)
    assert boost > 7 and -boost < rest < -(boost - equalizer.SQUEEZE) + 0.3
    assert rest == pytest.approx(-equalizer.lowered(boost, 1.0), abs=0.3)


def test_how_much_is_lowered():
    assert equalizer.lowered(0, 1) == equalizer.lowered(3, 1) == equalizer.lowered(12, 0) == 0
    steps = [equalizer.lowered(12, volume / 100) for volume in range(1, 101)]
    assert steps == sorted(steps) and steps[9] < 0.1 and steps[-1] == pytest.approx(9, abs=0.1)
    heard = [20 * math.log10(volume / 100) - lower for volume, lower in zip(range(1, 101), steps)]
    assert heard == sorted(heard)                                # more volume is never softer
    assert equalizer.boost_of(equalizer.clean([-6] * 10)) == 0


def test_the_sleep_timer_leaves_no_room():
    """While everything gets softer, the bass must not come forward."""
    whole, half = (level(through(BASS, tone(62, 1, 0.1), 1.0, fade), 62) for fade in (1.0, 0.5))
    assert whole - half == pytest.approx(20 * math.log10(2), abs=0.05)


# ----- the limiter -----

def song(seconds=2.0, loud=1.6):
    """Beats over a tone, too loud."""
    made, noise = array('f'), random.Random(3)
    for number in range(round(RATE * seconds)):
        at = number / RATE
        left = loud * (0.7 * math.exp(-9 * (at % 0.4)) * math.sin(2 * math.pi * 55 * at) + 0.3 * math.sin(2 * math.pi * 700 * at)
                       + 0.05 * noise.uniform(-1, 1))
        made.extend((left, -0.6 * left))
    return made


def test_nothing_comes_out_too_loud():
    for sounding in (song(), array('f', [2.0, 2.0] * 4000), array('f', [0.0] * 9001 + [7.5] + [0.0] * 9000)):
        made = limiter.Limiter(RATE).process(sounding)
        assert max(map(abs, made)) <= limiter.CEILING + 1e-6
        assert len(sounding) - 2 * (limiter.AHEAD + 1) * limiter.BLOCK < len(made) <= len(sounding)


def test_quiet_sound_passes_bit_for_bit():
    quiet = song(0.5, 0.5)
    made = limiter.Limiter(RATE).process(quiet)
    assert made == quiet[:len(made)]


def test_loud_moments_are_turned_down_and_not_bent():
    """A tone twice too loud stays a tone: bending its waves would add its third and fifth."""
    made = through([12] * 10, tone(1000, 1, 0.9))
    main = level(made, 1000)
    assert max(level(made, hertz) - main for hertz in (3000, 5000, 7000)) < -60


def test_a_loud_moment_is_seen_coming_and_let_go_softly():
    sounding = tone(500, 1.2, 0.4)
    for number in range(round(0.5 * RATE), round(0.51 * RATE)):
        sounding[2 * number] *= 6
        sounding[2 * number + 1] *= 6
    made = limiter.Limiter(RATE).process(sounding)
    gains = [max(map(abs, made[2 * at:2 * (at + 96)])) / max(map(abs, sounding[2 * at:2 * (at + 96)])) for at in range(0, len(made) // 2 - 96, 96)]
    spot = round(0.5 * RATE) // 96
    assert gains[spot - 5] == pytest.approx(1) and 0.3 < gains[spot] < 0.55        # 6 ms before, and there
    assert max(abs(a - b) for a, b in zip(gains[spot + 7:], gains[spot + 8:])) < 0.03       # no jump on the way back
    assert gains[-1] == pytest.approx(1, abs=0.03)


def test_how_the_sound_is_cut_makes_no_difference_to_the_limiter():
    sounding, one, many = song(), limiter.Limiter(RATE), limiter.Limiter(RATE)
    whole = one.process(sounding)
    pieces = sum((many.process(sounding[at:at + 1778]) for at in range(0, len(sounding), 1778)), array('f'))
    assert len(pieces) == len(whole) and max(abs(a - b) for a, b in zip(pieces, whole)) < 1e-6
    assert one.inside == many.inside == (len(sounding) - len(whole)) // 2


# ----- damaged sound -----

@pytest.mark.parametrize('bad', [math.nan, math.inf, -math.inf, 1e30, -3e9])
def test_a_damaged_spot_spoils_nothing_else(bad):
    good = tone(440, 2, 0.3)
    hurt = array('f', good)
    for at in range(40001, 40009):
        hurt[at] = bad
    made, right = (through(BASS, equalizer.without_damage(sounding), 0.5) for sounding in (hurt, good))
    assert all(map(math.isfinite, made)) and max(map(abs, made)) <= 1
    after = 40000 + 2 * RATE                                    # a second later nothing is left of it
    assert max(abs(a - b) for a, b in zip(made[after:], right[after:])) < 0.002
    assert equalizer.without_damage(good) is good and len(equalizer.without_damage(array('f'))) == 0


class Piece:
    """A piece of sound as Qt hands it over."""

    def __init__(self, samples, start):
        self.samples, self.start = samples, start

    def isValid(self):      # noqa: N802
        return True

    def startTime(self):    # noqa: N802
        return round(self.start * 1e6)

    def frameCount(self):   # noqa: N802
        return len(self.samples) // 2

    def constData(self):    # noqa: N802
        return self.samples.tobytes()


class Speaker:
    """Knows how much of what it was given is still waiting, and at which volume each sample was heard."""

    def __init__(self):
        self.waiting, self.heard, self.volume, self.volumes = array('f'), array('f'), None, []

    @property
    def queued(self):
        return len(self.waiting) // 2

    def write(self, samples):
        self.waiting.extend(samples)

    def play(self, count):
        part = self.waiting[:2 * count]
        del self.waiting[:2 * count]
        self.heard.extend(value * self.volume for value in part)
        self.volumes += [self.volume] * (len(part) // 2)

    def silence(self):
        self.waiting = array('f')

    def set_volume(self, volume):
        self.volume = volume

    def close(self):
        pass


def feed(worker, speaker, start, seconds, sounding=None, step=1024):
    """The sound of this stretch, piece by piece, while the speaker plays as much."""
    whole = sounding or tone(440, seconds, 0.4)
    for at in range(0, len(whole) - 2 * step + 1, 2 * step):
        worker.hear(Piece(whole[at:at + 2 * step], start + at / 2 / RATE))
        if speaker:
            speaker[0].play(step)


@pytest.fixture
def worker():
    made = []
    working = sound._Worker(lambda: made.append(Speaker()) or made[-1], BASS, 1.0, (1.0, 1.0, False))
    working.speakers = made
    working.run(True)
    return working


@pytest.mark.parametrize('change', [(1.0, 1.0, True), (0.0, 1.0, False), (0.02, 1.0, False)], ids=['muted', 'at 0', 'soft'])
def test_silence_chosen_while_paused_lets_nothing_through(worker, change):
    feed(worker, worker.speakers, 0, 1)
    speaker, = worker.speakers
    assert max(map(abs, speaker.heard)) > 0.25
    worker.run(False)
    before = len(speaker.heard)
    worker.set_volume(change)
    worker.run(True)
    feed(worker, worker.speakers, 1, 1)
    assert max(map(abs, speaker.heard[before:])) <= 0.02        # not even the first moment


def test_softer_is_heard_at_once_and_louder_without_a_burst(worker):
    feed(worker, worker.speakers, 0, 1)
    speaker, = worker.speakers
    worker.set_volume((0.1, 1.0, False))
    before = len(speaker.heard)
    feed(worker, worker.speakers, 1, 0.1)                       # what is played now was made before the change
    assert max(map(abs, speaker.heard[before:])) < 0.06
    feed(worker, worker.speakers, 1.1, 0.9)
    assert speaker.volume == 1 and 0.03 < max(map(abs, speaker.heard[-RATE // 2:])) < 0.06
    worker.set_volume((1.0, 1.0, False))
    before = len(speaker.heard)
    feed(worker, worker.speakers, 2, 1)
    assert max(map(abs, speaker.heard[before:])) <= limiter.CEILING and speaker.volume == 1
    worker.set_volume((1.0, 1.0, True))
    assert speaker.volume == 0
    worker.set_volume((1.0, 1.0, False))
    assert speaker.volume == 1


@pytest.mark.parametrize('tempo', [1.0, 1.5])
def test_a_damaged_piece_is_over_soon(worker, tempo):
    worker.set_tempo(tempo)
    feed(worker, worker.speakers, 0, 1)
    speaker, = worker.speakers
    feed(worker, worker.speakers, 1, 0.1, array('f', [math.nan, 1e20] * 4800))
    feed(worker, worker.speakers, 1.1, 3)
    assert all(map(math.isfinite, speaker.heard))
    assert 0.2 < max(map(abs, speaker.heard[-RATE:])) < 0.5     # the tone is back, as loud as before


def test_muted_while_paused_and_played_again(player, qtbot, clip, speakers):            # noqa: F811
    """The same through the whole player."""
    player.set_equalizer(BASS)
    opened(player, qtbot, clip)
    player.play()
    qtbot.waitUntil(lambda: player.position > 0.6, timeout=20000)
    player.pause()
    player.set_muted(True)
    speaker, at = speakers[0], player.position
    player.play()
    began = time.perf_counter()
    qtbot.waitUntil(lambda: player.position > at + 0.5, timeout=20000)
    assert speaker.volume == 0 and speaker.pieces[-1][0] > began
