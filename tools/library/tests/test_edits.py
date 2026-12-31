"""What the page remembers and works out, without a window: edits with undo, what a crash leaves, which copy belongs to which video, names."""
import csv
import json
import os
import shutil
import sys
import time
from pathlib import Path

import pytest

from conftest import ROOT, make_clip, snapshot
from core import hidden, media, proc, running, safety, settings, tags, unfinished
from core.tags import save
from tests.tag_help import picture
from tools.library import copies, listing, logic, recovery, rename, texts, tidy, work
from tools.library.edits import Edits, edited, normal
from tools.library.logic import Video


def film(path, **more) -> Video:
    return Video(Path(path), size=10, changed=1, ready=True, codec='h264', width=640, height=360, seconds=60.0, **more)


# ----- edits -----

def test_one_step_holds_many_videos_and_typing_in_one_box_is_one_step():
    edits = Edits()
    for text in ('T', 'Ti', 'Tides'):
        edits.change({'a': {'title': text}}, joins=('a', 'title'))
    edits.change({'a': {'title': 'Tides', 'show': 'C'}}, joins=('a', 'show'))
    edits.settle()
    many = {str(number): {'year': '2020'} for number in range(3000)}
    began = time.perf_counter()
    edits.change(many)
    assert edits.undo() == set(many) and edits.all == {'a': {'title': 'Tides', 'show': 'C'}}
    assert edits.undo() == {'a'} and edits.of('a') == {'title': 'Tides'}
    assert edits.undo() == {'a'} and not edits and edits.undo() is None
    assert edits.redo() == {'a'} and edits.redo() == {'a'} and edits.redo() == set(many) and edits.redo() is None
    assert time.perf_counter() - began < 1


def test_what_was_saved_never_comes_back_with_undo():
    edits = Edits()
    edits.change({'a': {'title': 'A'}, 'b': {'title': 'B'}})
    edits.change({'a': {'title': 'A2'}})
    edits.forget(['a'])
    assert edits.all == {'b': {'title': 'B'}} and edits.undo() == {'b'} and not edits and edits.undo() is None and edits.redo() == {'b'}
    edits.forget(['b'])
    assert not edits.can_undo and not edits.can_redo


def test_edits_go_with_a_file_that_gets_another_name():
    edits = Edits()
    edits.change({'a': {'title': 'A'}})
    edits.belong_to({'a': film('a')})
    edits.change({'b': {'title': 'B'}})
    edits.renamed({'a': 'z'})
    assert edits.all == {'z': {'title': 'A'}, 'b': {'title': 'B'}} and edits.about == {'z': (10, 1)}
    edits.undo(), edits.undo()
    assert edits.redo() == {'z'}


def test_an_edit_is_only_what_differs_from_the_file_and_is_seen_in_the_list():
    video = film('a.mp4', title='Tides', year='2024-05-01', season=1, cover=True)
    assert normal(video, {'title': ' Tides ', 'year': '2024-05-01', 'season': '1', 'episode': '', 'cover': None}) == {'cover': None}
    seen = edited(video, {'title': 'Storm', 'episode': '7', 'season': 'x', 'cover': None})
    assert (seen.title, seen.episode, seen.season, seen.cover, seen.year) == ('Storm', 7, None, False, '2024-05-01')
    assert edited(video, {}) is video and video.title == 'Tides'


# ----- a crash -----

@pytest.fixture
def crashed(tmp_path, monkeypatch):
    """What was written down looks like that of a copy of the app that is gone."""
    monkeypatch.setattr(unfinished, '_at_work', set())
    monkeypatch.setattr(running, 'this', lambda: None)


def test_edits_are_there_after_a_crash_with_their_covers(tmp_path, crashed):
    cover = picture(tmp_path)
    kept = recovery.Kept()
    entries = [recovery.Entry('C:/x/Tides ñ.mkv', {'title': 'Old'}, {'title': 'New', 'cover': cover}, (5, 7)), recovery.Entry('C:/x/b.mp4', {}, {'cover': None})]
    assert kept.write(kept.turn(), entries[:1]) and kept.write(kept.turn(), entries)
    folder = settings.config_path().parent / unfinished.FOLDER
    assert len(list(folder.glob('library-*.json'))) == 1
    unfinished._at_work.clear()
    before = recovery.found()
    assert before.entries == entries
    before.forget()
    assert not list(folder.iterdir()) and recovery.found() is None


def test_nothing_stays_when_everything_is_saved_and_a_late_write_does_not_win(tmp_path):
    kept, entry = recovery.Kept(), recovery.Entry('a', {'title': ''}, {'title': 'x', 'cover': picture(tmp_path)})
    late = kept.turn()
    assert kept.write(kept.turn(), [entry]) and not kept.write(late, [])
    folder = settings.config_path().parent / unfinished.FOLDER
    assert len(list(folder.iterdir())) == 2
    assert kept.write(kept.turn(), []) and not list(folder.iterdir())
    kept.write(kept.turn(), [entry])
    kept.end()
    assert not list(folder.iterdir()) and not kept.write(late, [entry])


def test_a_full_drive_keeps_the_note_from_before(tmp_path, crashed, monkeypatch):
    kept, entry = recovery.Kept(), recovery.Entry('a', {'title': ''}, {'title': 'x'})
    assert kept.write(kept.turn(), [entry])

    def full(_handle):
        raise OSError(28, 'No space left on device')
    monkeypatch.setattr(os, 'fsync', full)
    assert not kept.write(kept.turn(), [recovery.Entry('b', {'title': ''}, {'title': 'y'})])
    unfinished._at_work.clear()
    assert recovery.found().entries == [entry]


@pytest.mark.parametrize('damage', [{'edits': 3}, {'edits': {'a': []}}, {'edits': {'a': {'was': {}, 'draft': {'title': 5}}}}, {},
                                    {'edits': {'a': {'was': {}, 'draft': {'cover': '../../settings.json'}}}, 'covers': '..'}])
def test_a_note_that_nobody_can_read_offers_nothing(crashed, damage):
    unfinished.begin(recovery.PAGE, ['a'], damage)
    unfinished._at_work.clear()
    assert recovery.found() is None and settings.config_path().is_file()


# ----- which copy belongs to which video -----

@pytest.fixture
def saved(tmp_path, guard):
    """(the folder in the list, an original in a folder of it, its copy)."""
    place = tmp_path / 'Series'
    (place / 'Coast' / 'Season 1').mkdir(parents=True)
    source = make_clip(place / 'Coast' / 'Season 1' / '01.mkv', seconds=1)
    return place, source, made_of(source, guard, title='Tides')


def made_of(source, guard, **details):
    """A copy as the page makes it."""
    return work.run(work.COPY, logic.read_video(source), details, guard, known=copies.Copies(), cancel=proc.CancelToken(), moved=lambda _share: None).path


def linked(place, guard, known=None):
    videos = logic.look([str(place)], {})[0]
    copies.link(videos, copies.Copies().load(), known or {})
    found = []
    logic.read_all(videos, found.append, proc.CancelToken())
    return found


def test_a_line_means_the_copy_with_the_saved_details(saved, guard):
    place, source, copy = saved
    [video] = linked(place, guard)
    assert video.path == source and video.now.path == copy and (video.title, video.now.title) == ('', 'Tides')
    assert logic.replace(video, as_it_was=True).now.path == source
    copy.unlink()
    assert linked(place, guard)[0].now.path == source


def test_the_newest_copy_counts_and_an_original_that_changed_has_none(saved, guard):
    place, source, copy = saved
    [video] = linked(place, guard)
    second = work.run(work.COPY, logic.replace(video, as_it_was=True), {'title': 'Storm'}, guard, known=copies.Copies(), cancel=proc.CancelToken(),
                      moved=lambda _share: None).path
    assert second.name == '01 (1).mkv' and linked(place, guard)[0].now.path == second
    second.unlink()
    assert linked(place, guard)[0].now.path == copy
    was = os.stat(source).st_mtime
    os.utime(source, (1_000_000_000,) * 2)                      # another file took over the name, an older one too
    assert linked(place, guard)[0].now.path == source
    os.utime(source, (was, was))


def test_a_copy_whose_drive_is_off_is_not_taken_for_gone(saved, guard, monkeypatch):
    place, source, copy = saved
    copy.unlink()
    with monkeypatch.context() as patch:
        patch.setattr(copies, '_drive_is_there', lambda _path: False)
        [video] = linked(place, guard)
    assert video.copy_away and video.now.path == source
    assert not linked(place, guard)[0].copy_away


def test_what_is_known_of_the_copies_is_never_taken_for_nothing(saved, monkeypatch):
    known = copies.Copies()
    before = known.load()
    real = Path.read_text
    with monkeypatch.context() as patch:
        patch.setattr(copies, 'WAIT', 0.05)
        patch.setattr(Path, 'read_text', lambda path, *args: (_ for _ in ()).throw(PermissionError(13, 'in use')) if path.name == copies.FILE
                      else real(path, *args))
        with pytest.raises(OSError):
            known.load()
        assert not known.put(saved[2], saved[1], 1, 1, 'x')
    assert copies.Copies().load() == before and len(before) == 1


def test_a_copy_that_could_not_be_noted_is_noted_with_the_next_one(saved, monkeypatch, tmp_path):
    known, source = copies.Copies(), saved[1]
    real = os.replace
    with monkeypatch.context() as patch:
        patch.setattr(copies, 'WAIT', 0.05)
        patch.setattr(os, 'replace', lambda old, new: (_ for _ in ()).throw(PermissionError(13, 'in use')) if str(new).endswith(copies.FILE)
                      else real(old, new))
        assert not known.put(tmp_path / 'b.mkv', source, 1, 1, 'x') and len(known.load()) == 2
    assert len(copies.Copies().load()) == 1 and known.put(tmp_path / 'c.mkv', source, 1, 1, 'x') and len(copies.Copies().load()) == 3
    assert not known.put(tmp_path / 'd.mkv', tmp_path / 'gone.mkv', 1, 1, 'x') and not list(known.path.parent.glob('*.tmp'))


def test_a_damaged_note_of_the_copies_is_set_aside(saved, tmp_path):
    known = copies.Copies()
    known.path.write_text('{"damaged', 'utf-8')
    assert known.load() == {} and known.put(tmp_path / 'b.mkv', saved[1], 1, 1, 'x') and len(known.load()) == 1
    assert [path.read_text('utf-8') for path in known.path.parent.glob('library-copies.broken-*.json')] == ['{"damaged']


WRITER = '''
import sys
sys.path.insert(0, sys.argv[1])
from tools.library.copies import Copies
known = Copies(sys.argv[2])
for number in range(25):
    known.put(f'{sys.argv[3]}-{number}.mkv', sys.argv[4], 1, 1, 'x')
'''


def test_two_copies_of_the_app_keep_every_note(saved, tmp_path):
    path = tmp_path / 'both.json'
    running_ = [hidden.popen([sys.executable, '-c', WRITER, str(ROOT), str(path), name, str(saved[1])]) for name in ('a', 'b')]
    assert [one.wait(60) for one in running_] == [0, 0] and len(copies.Copies(path).load()) == 50


def test_another_film_under_the_copys_name_is_not_taken_for_it(saved, guard, tmp_path):
    place, source, copy = saved
    copy.unlink()
    make_clip(copy, seconds=3)
    [video] = linked(place, guard)
    assert video.copy is not None and video.now.path == source


def test_a_season_stays_in_its_folder(saved, guard, tmp_path):
    place, source, copy = saved
    video = Video(source)
    assert copies.folders(video, [str(place)], guard.root) == ('Series', 'Coast', 'Season 1')
    assert copies.folders(video, [str(source)], guard.root) == () == copies.folders(video, [], guard.root)
    assert copies.folders(Video(copy), [str(tmp_path)], guard.root) == ()               # it lies there already
    inside = guard.root / 'Library' / 'Coast' / 'x.mkv'
    assert copies.folders(Video(inside), [str(tmp_path)], guard.root) == ('Coast',)
    deep = place.joinpath(*[f'{number} {"x" * 40}' for number in range(6)]) / 'a.mkv'
    parts = copies.folders(Video(deep), [str(place)], guard.root)
    if os.name == 'nt':
        assert parts[-1].startswith('5 ') and len(str((guard.root / 'Library').joinpath(*parts))) <= copies.LONGEST_FOLDER
    assert copies.folders(Video(Path('D:/Coast/a.mkv')), ['D:/'], guard.root)[-1:] == ('Coast',)


# ----- names -----

@pytest.mark.parametrize('now, stem, changes, sure', [
    ({}, 'Coast.S01E02.Tides.1080p.WEB', {'title': 'Tides', 'show': 'Coast', 'season': '1', 'episode': '2'}, True),
    ({'title': 'Coast.S01E02.1080p.WEB'}, 'x', {'title': '', 'show': 'Coast', 'season': '1', 'episode': '2'}, True),
    ({'title': 'Home'}, 'Home (2019)', {'year': '2019'}, True), ({'title': 'Other'}, 'Home (2019)', {}, True),
    ({'show': 'Coast', 'season': '1', 'episode': '2'}, 'Coast.S01E03', {}, True), ({}, 'Holiday 2019', {'title': 'Holiday', 'year': '2019'}, False),
    ({'title': 'Tides [HD]', 'year': '1999'}, 'Tides (2019)', {'title': 'Tides'}, True), ({}, 'VID_20260217_213044', {}, True)])
def test_what_is_empty_is_filled_in_and_nothing_else_is_overwritten(now, stem, changes, sure):
    found = tidy.propose(now, stem, tidy.Options())
    assert found.changes == changes and (found.sure is sure or not changes)


def test_a_file_without_a_place_for_a_show_keeps_the_words_in_its_title():
    holds = frozenset(('title', 'year'))
    assert tidy.propose({'title': 'Coast.S01E02.1080p'}, 'x', tidy.Options(), holds).changes == {'title': 'Coast S01E02'}
    assert tidy.propose({}, 'Coast.S01E02.Tides', tidy.Options(), holds).changes == {}


def test_find_and_replace_never_leaves_a_video_without_its_title():
    options = tidy.Options(False, False, 'TAPE', 'film')
    assert tidy.propose({'title': 'My tape', 'show': 'Tapes'}, 'x', options).changes == {'title': 'My film', 'show': 'films'}
    assert tidy.propose({'title': 'tape', 'show': 'tape'}, 'x', tidy.Options(False, False, 'tape')).changes == {'show': ''}
    assert tidy.propose({'title': r'a\1.b'}, 'x', tidy.Options(False, False, '.', r'\1')).changes == {'title': r'a\1\1b'}     # letters, not a pattern


# ----- file names -----

@pytest.mark.parametrize('details, pattern, name', [
    ({'show': 'Coast', 'season': 1, 'episode': 2, 'title': 'Tides'}, 'episode', 'Coast - S01E02 - Tides.mkv'),
    ({'show': 'Coast', 'season': 0, 'episode': 112}, 'episode', 'Coast - S00E112.mkv'),
    ({'show': 'Coast', 'title': 'Tides'}, 'episode', ''), ({'title': 'Home', 'year': '2019-05-01'}, 'film', 'Home (2019).mkv'),
    ({'title': 'What: a/b? "c" <d>'}, 'title', "What - a-b 'c' (d).mkv"), ({'title': '???'}, 'title', ''), ({'title': '..'}, 'title', ''),
    ({'title': '../../up'}, 'title', '-..-up.mkv'), ({'title': 'CON'}, 'title', '_CON.mkv'), ({'title': 'ñ' * 900}, 'title', None), ({'title': '\U0001F30A' * 300}, 'title', None)])
def test_file_names_are_made_of_the_details(tmp_path, details, pattern, name):
    video = film(tmp_path / 'a.mkv', **details)
    made = rename.file_name(video, pattern)
    if name is not None:
        assert made == name
    else:                                                       # cut, and short enough for this computer (on Windows the whole path counts)
        assert made[-5] in 'ñ\U0001F30A' and (os.name != 'nt' or len(str(tmp_path / made).encode('utf-16-le')) // 2 < 256)
        (tmp_path / made).write_bytes(b'x')
    assert Path(made).name == made


def test_only_the_apps_own_files_get_a_name_and_the_others_say_why(saved, guard, monkeypatch):
    place, source, copy = saved
    def line(path, key=None, **details):
        return film(path, **details)
    details = {'show': 'Coast', 'season': 1, 'episode': 2, 'title': 'Tides'}
    second, backup = copy.with_name('b.mkv'), guard.folder(safety.ORIGINALS) / 'old.mkv'
    for path, kind in ((second, save.KIND), (backup, rename.BACKUP)):
        shutil.copy(copy, path)
        guard.record(path, kind=kind)
    gone = guard.root / 'Library' / 'gone.mkv'
    shutil.copy(copy, gone)
    guard.record(gone, kind=save.KIND)
    gone.unlink()
    videos = [line(source, **details), line(copy, **details), line(second, **details), line(backup, **details), line(gone, **details),
              line(second, **details)]
    planned = rename.plan(videos, 'episode', rename.look(videos, guard))
    assert [(one.name, one.why) for one in planned] == [
        ('', texts.STAYS_ORIGINAL), ('Coast - S01E02 - Tides.mkv', ''), ('Coast - S01E02 - Tides (1).mkv', ''), ('', texts.STAYS_BACKUP),
        ('', texts.STAYS_GONE), ('', texts.STAYS_TWICE)]
    planned = rename.plan([line(copy, **details), line(second)], 'episode', rename.look(videos, guard), {logic.key_of(copy)})
    assert [one.why for one in planned] == [texts.STAYS_UNSAVED, texts.STAYS_MISSING.format(fields='show, season, episode')]


def test_a_renamed_file_keeps_its_place_on_the_list_and_nothing_is_overwritten(saved, guard):
    place, source, copy = saved
    before, taken = source.read_bytes(), copy.with_name('Tides.mkv')
    taken.write_bytes(b'the user put this here')
    new = rename.rename(copy, 'Tides.mkv', guard)
    assert new.name == 'Tides (1).mkv' and taken.read_bytes() == b'the user put this here' and not copy.exists()
    copies.Copies().moved(copy, new)
    assert save.own_copy(guard, new)['source'] == str(source) and linked(place, guard)[0].now.path == new and source.read_bytes() == before
    for path in (source, taken):
        with pytest.raises(safety.FileProblem, match='own file'):
            rename.rename(path, 'x.mkv', guard)
    assert source.is_file() and taken.is_file()


def test_a_file_somebody_changed_keeps_its_name(saved, guard, monkeypatch):
    copy = saved[2]
    with open(copy, 'ab') as file:
        file.write(b'more')
    with pytest.raises(safety.FileProblem, match='another program'):
        rename.rename(copy, 'x.mkv', guard)
    assert copy.is_file() and not copy.with_name('x.mkv').exists()


def test_a_change_in_the_moment_of_renaming_ends_the_apps_claim(saved, guard, monkeypatch):
    copy, real = saved[2], safety.OutputGuard.unchanged_since_recorded

    def then_changed(self, path, cancel=None):
        found = real(self, path, cancel)
        with open(path, 'ab') as file:
            file.write(b'theirs')
        return found
    monkeypatch.setattr(safety.OutputGuard, 'unchanged_since_recorded', then_changed)
    new = rename.rename(copy, 'x.mkv', guard)
    assert new.read_bytes().endswith(b'theirs') and save.own_copy(guard, new) is None      # so nothing ever replaces it


# ----- the list -----

def test_a_picture_needs_no_second_look_with_ffprobe(tmp_path):
    from core import frames
    for name, extra in (('a.mp4', ()), ('b.mkv', ('-vf', 'scale=90:160'))):
        path = make_clip(tmp_path / f'plain {name}', seconds=2)
        if extra:
            from conftest import ffmpeg
            ffmpeg('-i', path, *extra, '-c:a', 'copy', tmp_path / name)
            path = tmp_path / name
        video = logic.read_video(path)
        video = logic.replace(video, probe=json.loads(json.dumps(video.probe)))             # as library.json gives it back
        for moment in (0.0, 0.6, 1.5, 9.0):
            assert frames.small(logic.clip_of(video), moment, height=72) == frames.small(media.read(path), moment, height=72)
    assert logic.clip_of(film('x.mp4')) is None and logic.clip_of(film('x.mp4', probe={'index': 'x'})) is None


def test_what_is_known_of_a_copy_is_remembered_too(saved, guard, tmp_path):
    store = logic.Known(tmp_path / 'library.json')
    [video] = linked(saved[0], guard)
    assert store.save([video])
    known = store.load()
    assert set(known) == {video.key, logic.key_of(saved[2])}
    again = logic.look([str(saved[0])], known)[0]
    copies.link(again, copies.Copies().load(), known)
    assert not logic.to_read(again[0]) and again[0].now.title == 'Tides'


def test_the_same_title_is_found_also_with_other_words_round_it():
    videos = [film('a/1.mp4', title='Tides'), film('b/2.mp4', title='tídes (Official Video)'), film('c/3.mp4', title='Storm'), film('d/Storm.mp4'),
              film('e/Alone.mp4')]
    assert [video.path.name for video in logic.arranged(videos, only='same_title')] == ['3.mp4', 'Storm.mp4', '1.mp4', '2.mp4']
    assert logic.arranged(videos, only='failed', some={videos[4].key}, stay={videos[2].key}) == [videos[2], videos[4]]


def test_the_list_as_a_file(guard, tmp_path):
    videos = [film(tmp_path / 'á.mp4', title='=HYPERLINK("x")', show='Coast, "north"', season=1, episode=0, year='2020'), film(tmp_path / '-b.mkv')]
    path = listing.save([listing.row(video, 'Edited copy') for video in videos], guard)
    again = listing.save([], guard)
    assert path == guard.root / 'Library' / 'Library list.csv' and again.name == 'Library list (1).csv'
    assert path.read_bytes().startswith(b'\xef\xbb\xbf')
    head, one, two = csv.reader(path.read_text('utf-8-sig').splitlines())
    assert head == list(texts.CSV_COLUMNS.values()) and one[:7] == ['\'=HYPERLINK("x")', 'Coast, "north"', '1', '0', '2020', '0:01:00', '640x360']
    assert two[-2:] == ["'-b.mkv", str(tmp_path)] and snapshot(tmp_path / 'nothing') == {}


def test_thousands_of_videos_are_sorted_and_searched_with_edits():
    edits, videos = Edits(), [film(f'v/{number:04}.mp4', title=f'Part {number}') for number in range(3000)]
    edits.change({video.key: {'title': f'Piece {number}'} for number, video in enumerate(videos)})
    began = time.perf_counter()
    found = logic.arranged(videos, 'piece 29', 'title', True, seen=lambda video: edited(video.now, edits.of(video.key)))
    assert len(found) == sum('29' in f'{number:04}' for number in range(3000)) and found[0].title == 'Part 2999' and time.perf_counter() - began < 2
    assert len(logic.arranged(videos, only='same_title')) == 0


def test_tags_know_by_the_ending_what_a_file_can_hold():
    assert tags.stores_by_name('a.MP4') == tags.stores('mp4') and tags.stores_by_name('a.avi') == {'title', 'year'} and not tags.stores_by_name('a.ts')
