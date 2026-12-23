"""Convert's choices and its queue, without a window and without ffmpeg."""
import threading
from types import SimpleNamespace

import pytest

from core import encode
from core.encode import limits
from core.encode.settings import FORMATS
from core.errors import Cancelled, ConversionError
from core.proc import CancelToken
from tools.convert import logic, texts, texts_es_mx


def choice(**changes):
    return {**logic.DEFAULTS, **changes}


def test_every_choice_makes_settings_the_engine_accepts():
    for preset in logic.PRESETS:
        for format_ in logic.FORMATS:
            for codec in FORMATS[format_]:
                for sound in logic.SOUNDS:
                    logic.settings_of(choice(preset=preset, format=format_, codec=codec, sound=sound, graphics_card=True))


def test_every_sound_choice_changes_something():
    """Also "As it is", which the engine cannot do where a size has to be met."""
    for preset in logic.PRESETS:
        offered = logic.SOUNDS_OF[preset]
        made = [logic.settings_of(choice(preset=preset, sound=sound)) for sound in offered]
        assert len(set(made)) == len(made), preset
        assert not any(settings.sound == 'copy' and settings.fit_bytes for settings in made)
        assert set(offered) == set(texts.SOUND_NAMES[preset]) == set(texts_es_mx.SOUND_NAMES[preset])


def test_a_sound_choice_of_another_preset_counts_as_normal():
    for preset in logic.PRESETS:
        for sound in set(logic.SOUNDS) - set(logic.SOUNDS_OF[preset]):
            assert logic.settings_of(choice(preset=preset, sound=sound)) == logic.settings_of(choice(preset=preset))


def test_smaller_is_plain_megabytes():
    assert logic.settings_of(choice(megabytes=100)).fit_bytes == 100_000_000


def test_discord_stays_under_its_limit():
    for name, limit in limits.DISCORD.items():
        made = logic.settings_of(choice(preset='discord', discord=name))
        assert made.fit_bytes == limit.target < limit.megabytes * 1_000_000
        assert (made.format, made.codec) == ('mp4', 'h264')


def test_a_phone_always_gets_sound_it_can_play():
    made = logic.settings_of(choice(preset='phone', sound='copy', format='mkv', codec='av1', size='480', graphics_card=True))
    assert (made.format, made.codec, made.sound, made.strict, made.graphics_card) == ('mp4', 'h264', 'aac', True, False)
    assert logic.settings_of(choice(preset='phone', sound='none')).sound == 'none'


def test_options_a_preset_does_not_offer_are_not_used():
    assert logic.settings_of(choice(preset='tv', rate='24', size='480')) == logic.settings_of(choice(preset='tv'))
    assert logic.settings_of(choice(preset='custom', size='720', rate='24')).box == (1280, 720)


@pytest.mark.parametrize('text, number', [('100', 100), ('100 MB', 100), (' 1.5 gb ', 1500), ('1,5GB', 1500), ('24.5', 24.5),
                                          ('500 KB', None), ('', None), ('big', None), ('0', None), ('-3', None), ('1.2.3', None)])
def test_read_megabytes(text, number):
    assert logic.read_megabytes(text) == number


def test_what_the_box_shows_can_be_read_again():
    for number in (1, 24.5, 100, 1500, 99_000):
        assert logic.read_megabytes(logic.megabytes_words(number)) == number


def test_damaged_settings_fall_back():
    odd = {'preset': 'gone', 'megabytes': 'many', 'format': 'webm', 'codec': 'h264', 'graphics_card': 'yes', 'size': 7}
    assert logic.usable(odd) == choice(format='webm', codec='vp9')
    assert logic.usable({'megabytes': True})['megabytes'] == logic.DEFAULTS['megabytes']


# ----- the queue -----

class Job:
    def __init__(self):
        self.token, self.message, self.percents = CancelToken(), '', []

    def report(self, percent=None, message=None):
        if percent is not None:
            self.percents.append(percent)
        self.message = message or self.message

    def log(self, _text):
        pass


class Teller:
    def __init__(self):
        self.news = []

    def began(self, key):
        self.news.append(('began', key))

    def moved(self, key, percent, left):
        self.news.append(('moved', key, percent))

    def ended(self, key, outcome):
        self.news.append(('ended', key, type(outcome).__name__))


def clip(name='a.mov', seconds=10.0):
    return SimpleNamespace(path=name, seconds=seconds)


@pytest.fixture
def queue():
    return logic.Queue(encode.Settings(), 'Converted', Teller())


def ends(queue):
    return [news[1:] for news in queue.tell.news if news[0] == 'ended']


def fake(monkeypatch, make):
    monkeypatch.setattr(logic.encode, 'make', make)


def made(name='x.mp4'):
    return encode.Made(name, 1, 10.0, ())


def test_one_failure_does_not_stop_the_others(queue, monkeypatch):
    def make(source, settings, guard, folder, name, *, progress, **_):
        progress(50, 3.0)
        if source.path == 'b.mov':
            raise ConversionError('no')
        if source.path == 'c.mov':
            raise PermissionError(13, 'denied', 'c.mov')
        return made(name)
    fake(monkeypatch, make)
    for key, name in enumerate(('a.mov', 'b.mov', 'c.mov', 'd.mov')):
        assert queue.add(key, clip(name))
    job = Job()
    queue.run(job, None)
    assert ends(queue) == [(0, 'Made'), (1, 'ConversionError'), (2, 'FileProblem'), (3, 'Made')]
    assert (queue.done, queue.failed) == (2, 2)
    assert job.message == '2 converted, 2 failed. The list says why.'
    assert job.percents == sorted(job.percents) and job.percents[-1] < 100


def test_a_video_can_join_and_leave_while_it_works(queue, monkeypatch):
    def make(source, *_args, cancel, **_):
        if source.path == 'a.mov':
            assert queue.add(9, clip('late.mov'))
            queue.take_out(2)
        if source.path == 'b.mov':
            queue.take_out(1)               # the one being worked on
            cancel.check()
        return made()
    fake(monkeypatch, make)
    for key, name in enumerate(('a.mov', 'b.mov', 'c.mov')):
        queue.add(key, clip(name))
    queue.run(Job(), None)
    assert ends(queue) == [(0, 'Made'), (1, 'Cancelled'), (9, 'Made')]
    assert queue.total == queue.done == 2
    assert not queue.add(10, clip())        # it is over: the page starts a new one


def test_stop_ends_the_work_and_starts_nothing_new(queue, monkeypatch):
    job = Job()

    def make(*_args, cancel, **_):
        job.token.cancel()
        cancel.check()
    fake(monkeypatch, make)
    queue.add(1, clip())
    queue.add(2, clip())
    with pytest.raises(Cancelled):
        queue.run(job, None)
    assert ends(queue) == [(1, 'Cancelled')]


def test_two_at_once_never_take_the_same_video(queue, monkeypatch):
    monkeypatch.setattr(logic.parallel, 'file_workers', lambda: 2)
    both = threading.Barrier(2, timeout=5)
    seen = []

    def make(source, *_args, **_):
        seen.append(source.path)
        if len(seen) <= 2:
            both.wait()
        return made()
    fake(monkeypatch, make)
    for key in range(7):
        queue.add(key, clip(str(key)))
    queue.run(Job(), None)
    assert sorted(seen) == [str(key) for key in range(7)] and queue.done == 7


def test_the_line_for_the_bottom_bar(queue, monkeypatch):
    queue.add(1, clip())
    assert queue.line() == 'Converting.'
    queue.add(2, clip())
    queue.done = 1
    assert queue.line() == 'Converting 2 of 2.'
