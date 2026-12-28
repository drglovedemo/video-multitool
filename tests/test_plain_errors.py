"""What the user reads when something fails: what happened and what to do. A program's own words are only in Details and the log."""
import pytest

from core import language, texts
from core.details import job_text
from core.errors import ConversionError, MultitoolError, ProcessFailed, TooSlow, ToolMissing, plain_failure, technical
from core.jobs import FAILED, JobManager

FFMPEG = '[in#0 @ 000001] [error] Error opening input: Invalid data found when processing input'


@pytest.fixture(params=[language.ENGLISH, language.SPANISH])
def spoken(request):
    language.use(request.param)
    yield request.param
    language.use(language.ENGLISH)


def failed(qtbot, error) -> tuple:
    def work(_job):
        raise error
    said = []
    manager = JobManager()
    job = manager.submit('Convert 1 video', 'Convert', work, on_failed=said.append)
    qtbot.waitUntil(lambda: bool(said), timeout=5000)
    assert job.state == FAILED and said == [job.error]
    return job, manager


def test_an_unexpected_error_is_a_sentence_and_its_details_are_in_details(qtbot, spoken):
    job, _manager = failed(qtbot, KeyError('width of D:\\\\V\\\\Secret.mp4'))
    assert job.error == job.message == texts.UNEXPECTED
    assert 'KeyError' in job.details and 'Secret' not in job.details
    summary, details = job_text(job)
    assert details.startswith(texts.UNEXPECTED) and 'KeyError' in details and 'KeyError' not in summary


def test_a_programs_own_words_are_never_the_sentence(qtbot, spoken):
    job, _manager = failed(qtbot, ProcessFailed(FFMPEG))
    assert job.error == texts.SOURCE_DAMAGED and isinstance(job.problem, ConversionError)
    assert 'Invalid data' in job.details and 'Invalid data' in job_text(job)[1]


@pytest.mark.parametrize('said, sentence', [(FFMPEG, 'SOURCE_DAMAGED'), ('moov atom not found', 'SOURCE_DAMAGED'),
                                            ('Error while opening encoder', 'NOT_MADE'), ('', 'NOT_MADE')])
def test_the_common_reasons_have_words_of_their_own(said, sentence):
    problem = plain_failure(ProcessFailed(said))
    assert str(problem) == getattr(texts, sentence) and problem.details == said


def test_a_program_that_is_too_slow_keeps_its_own_sentence(qtbot):
    assert failed(qtbot, TooSlow('ffprobe took too long'))[0].error == 'ffprobe took too long'


def test_the_technical_part_of_an_error():
    assert technical(MultitoolError('plain', details='code 5')) == 'code 5'
    assert technical(MultitoolError('plain')) == 'plain'
    assert technical(KeyError('x')) == "KeyError: 'x'"


def test_a_damaged_program_says_how_to_get_it_again(tmp_path, spoken):
    from core import proc
    program = tmp_path / 'ffmpeg.exe'
    program.write_bytes(b'half a program')
    with pytest.raises(ToolMissing) as problem:
        proc.run([program])
    assert str(problem.value) == texts.CANNOT_START.format(program='ffmpeg') and str(tmp_path) in problem.value.details


def test_an_error_outside_a_job_is_a_sentence_too(qtbot, monkeypatch):
    import sys

    from app import window_texts
    from app.window import MainWindow, install_excepthook
    window = MainWindow()
    qtbot.addWidget(window)
    monkeypatch.setattr(sys, 'excepthook', sys.excepthook)
    monkeypatch.setattr('threading.excepthook', None)
    install_excepthook(window)
    sys.excepthook(KeyError, KeyError('width'), None)
    assert window.bottom_bar.message() == window_texts.UNEXPECTED_ERROR and 'width' not in window.bottom_bar.message()
