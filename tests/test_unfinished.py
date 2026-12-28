"""Long work that a crash or a power cut stopped is offered at the next start (core/unfinished.py)."""
import json

import pytest

from core import running, settings, unfinished

FILES = ['D:/Films/a.mp4', 'D:/Films/b.mp4', 'D:/Films/half \ud83c.mp4', 'D:/Films/b.mp4']


@pytest.fixture(autouse=True)
def folder():
    yield settings.config_path().parent / unfinished.FOLDER
    running.stop()


def crash():
    """What a new start of the app finds: nothing of the old one runs any more."""
    unfinished._at_work.clear()


def test_the_rest_is_offered_with_its_choices_and_what_is_done_is_not(folder):
    work = unfinished.begin('convert', FILES, {'format': 'mp4', 'size': 50})
    work.done(FILES[0])
    work.done(FILES[1])                             # twice in the list: one of them
    assert unfinished.left('convert') is None       # it is running
    crash()
    left = unfinished.left('convert')
    assert left.files == FILES[2:] and left.total == 4 and left.choices == {'format': 'mp4', 'size': 50}
    assert unfinished.left('join') is None and unfinished.left('convert').files == FILES[2:]       # until it is answered
    left.forget()
    assert unfinished.left('convert') is None and not list(folder.iterdir())


def test_work_that_ended_leaves_nothing(folder):
    work = unfinished.begin('convert', FILES)
    work.end()
    work.done(FILES[0])
    work.end()
    crash()
    assert not list(folder.iterdir()) and unfinished.left('convert') is None


def test_all_done_but_cut_off_before_the_end_offers_nothing(folder):
    work = unfinished.begin('convert', FILES)
    for file in FILES:
        work.done(file)
    crash()
    assert unfinished.left('convert') is None and not list(folder.iterdir())


def test_what_another_running_copy_works_on_is_left_alone(folder, tmp_path, monkeypatch):
    work = unfinished.begin('convert', FILES)
    data = json.loads(work.path.read_bytes().split(b'\n')[0])
    work.path.write_bytes(settings.as_json({**data, 'copy': 'abc123'}) + b'\n')
    crash()
    monkeypatch.setattr(running, 'is_running', lambda _folder, copy: copy == 'abc123')
    assert unfinished.left('convert') is None and work.path.is_file()
    monkeypatch.setattr(running, 'is_running', lambda _folder, copy: False)
    assert unfinished.left('convert').files == FILES


def test_a_noted_copy_that_runs_is_never_offered_its_own_work():
    assert running.start(settings.config_path().parent)
    unfinished.begin('convert', FILES)
    crash()
    assert unfinished.left('convert') is None
    running.stop()
    assert unfinished.left('convert').files == FILES


def test_only_the_newest_is_offered_and_older_ones_go(folder):
    import os
    old, new = unfinished.begin('convert', ['old.mp4']), unfinished.begin('convert', ['new.mp4'])
    os.utime(old.path, (1, 1))
    crash()
    assert unfinished.left('convert').files == ['new.mp4'] and list(folder.iterdir()) == [new.path]


@pytest.mark.parametrize('content', [b'', b'{', b'[1]', b'{"version": 9}', b'[' * 100_000,
                                     b'{"version": 1, "page": "convert", "copy": null, "files": [3], "choices": {}}\n',
                                     b'{"version": 1, "page": "join", "copy": null, "files": ["a"], "choices": {}}\n'])
def test_a_damaged_note_is_dropped(folder, content):
    folder.mkdir(parents=True)
    (folder / 'convert-0.json').write_bytes(content)
    assert unfinished.left('convert') is None and not list(folder.iterdir())


def test_a_line_that_was_cut_off_counts_as_not_done(folder):
    work = unfinished.begin('convert', [f'{number}.mp4' for number in range(20)])
    with open(work.path, 'ab') as out:
        out.write(b'3\nx\n99\n1')                   # "1" could have become "12"
    crash()
    assert unfinished.left('convert').files == [f'{number}.mp4' for number in range(20) if number != 3]


def test_a_folder_that_cannot_be_written_stops_no_job(folder):
    folder.write_bytes(b'a file is in the way')
    work = unfinished.begin('convert', FILES)
    work.done(FILES[0])
    work.end()
    assert unfinished.left('convert') is None


def test_a_note_that_cannot_be_read_for_a_moment_is_offered_the_next_time(folder, monkeypatch):
    """A virus scanner or a backup is at it just as the app starts."""
    work = unfinished.begin('convert', FILES)
    crash()

    def refuse(_path):
        raise PermissionError(13, 'in use')
    with monkeypatch.context() as held:
        held.setattr(unfinished.Path, 'read_bytes', refuse)
        assert unfinished.left('convert') is None
    assert work.path.is_file() and unfinished.left('convert').files == FILES
