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


def test_as_it_is_only_changes_the_kind_of_file():
    for format_ in logic.FORMATS:
        asked = choice(preset='custom', quality=logic.SAME, format=format_, size='720', rate='24', graphics_card=True)
        made = logic.settings_of(asked)
        assert (made.format, made.stay, made.sound, made.box, made.fps, made.graphics_card) == (format_, 'only', 'copy', None, None, False)
        assert logic.settings_of({**asked, 'sound': 'none'}).sound == 'none'
        assert logic.options_of(asked) == ('sound', 'beside', 'folders') and logic.sounds_of(asked) == ('small', 'none')
    assert logic.settings_of(choice(preset='phone', quality=logic.SAME)) == encode.presets.PHONE          # another preset's choice


def test_only_the_sound_belongs_to_custom():
    for kind in logic.SOUND_FORMATS:
        asked = choice(preset='custom', sound_format=kind, quality=logic.SAME)
        assert logic.settings_of(asked) == encode.SoundOnly(kind) and logic.options_of(asked) == ('beside', 'folders')
        for preset in set(logic.PRESETS) - {'custom'}:
            assert isinstance(logic.settings_of({**asked, 'preset': preset}), encode.Settings)
    assert set(texts.SOUND_FORMATS) == set(texts_es_mx.SOUND_FORMATS) == set(logic.SOUND_FORMATS)
    assert logic.usable({'sound_format': 'wma'})['sound_format'] == '' and logic.usable({'sound_quality': 'best'})['sound_quality'] == 'good'
    for kind, quality in (('mp3', 'small'), ('flac', 'good')):            # nothing is lost in FLAC: no quality to choose
        asked = choice(preset='custom', sound_format=kind, sound_quality='small')
        assert logic.settings_of(asked) == encode.SoundOnly(kind, quality=quality)


def test_folders_are_kept_only_in_the_output_folder():
    assert logic.way_of(choice(folders=True))[1:] == (False, True)
    assert logic.way_of(choice(folders=True, beside=True))[1:] == (True, False)
    assert 'folders' not in logic.options_of(choice(beside=True)) and 'folders' in logic.options_of(choice())


def test_the_folders_a_file_came_in(tmp_path):
    trip, alone = tmp_path / 'Trip', tmp_path / 'alone.mp4'
    (trip / 'Day 1' / 'Morning').mkdir(parents=True)
    files = [trip / 'a.mp4', trip / 'Day 1' / 'b.mp4', trip / 'Day 1' / 'Morning' / 'c.mp4', alone]
    for path in files:
        path.write_bytes(b'')
    found = [path.resolve() for path in files]
    assert list(logic.folders_of([str(trip), alone], found).values()) == [('Trip',), ('Trip', 'Day 1'), ('Trip', 'Day 1', 'Morning'), ()]


def test_what_a_video_will_become():
    from tests.test_encode_plan import FakeEngine, clip as video
    settings = logic.settings_of(choice())
    assert logic.foresee(video(size=5_000_000), settings, FakeEngine()) == logic.Foreseen(5_000_000, True)
    big = logic.foresee(video(), settings, FakeEngine())
    assert 50_000_000 < big.bytes <= 100_000_000 and not big.copied and not big.problem
    assert 'does not fit' in logic.foresee(video(seconds=36_000.0), logic.settings_of(choice(megabytes=1)), FakeEngine()).problem
    sound = logic.settings_of(choice(preset='custom', sound_format='m4a'))
    assert logic.foresee(video(), sound, FakeEngine()).copied and 'no sound' in logic.foresee(video(audio=0), sound, FakeEngine()).problem


@pytest.mark.parametrize('count, words', [(96_437_000, '96 MB'), (1_234_000_000, '1.2 GB'), (4_720_000, '4.7 MB'), (55_400, '55 KB'), (0, '0 KB'),
                                          (999_000_000, '1 GB')])
def test_an_expected_size_does_not_promise_too_much(count, words):
    assert logic.about(count) == words


def test_up_to_where_a_damaged_video_can_be_saved():
    assert logic.rescued_at(encode.Damaged(71.63)) == 71 and logic.rescued_at(encode.Damaged(0.6)) is None
    assert logic.rescued_at(ConversionError('no')) is None and logic.rescued_at(None) is None


def test_an_e_mail_takes_it():
    """A file grows by a third and a little on its way (base64, with its line ends)."""
    assert limits.EMAIL_MB * 1_000_000 * 4 / 3 * 1.03 < 20_000_000


def test_smaller_leaves_other_codecs_alone_until_one_is_chosen():
    assert logic.settings_of(choice()).stay == 'any'
    assert logic.settings_of(choice(codec='hevc')).stay == 'same'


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


def test_folders_and_a_part_reach_the_engine(monkeypatch):
    asked = []

    def make(source, settings, guard, folder, name, **_):
        asked.append((folder, settings.end, type(settings).__name__))
        return made(name)
    fake(monkeypatch, make)
    monkeypatch.setattr(logic.encode, 'make_sound', make)
    for settings, folders in ((encode.Settings(), True), (encode.Settings(), False), (encode.SoundOnly(), True)):
        queue = logic.Queue(settings, 'Converted', Teller(), folders=folders)
        queue.add(1, clip('a.mov'), into=('Trip', 'Day 1'), until=71)
        queue.add(2, clip('b.mov'))
        queue.run(Job(), None)
    deep = ('Converted', 'Trip', 'Day 1')
    assert asked == [(deep, 71.0, 'Settings'), ('Converted', None, 'Settings'), ('Converted', 71.0, 'Settings'), ('Converted', None, 'Settings'),
                     (deep, 71.0, 'SoundOnly'), ('Converted', None, 'SoundOnly')]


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
