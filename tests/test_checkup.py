"""Settings → Advanced → Check the app (app/checkup.py), in the downloaded app."""
import pytest

from app import checkup, registry, startcheck
from app.settings.advanced import texts as advanced_texts
from core import proc, safety, settings
from core.errors import Cancelled, ProcessFailed, ToolMissing
from core.proc import CancelToken


class Job:
    def __init__(self):
        self.token, self.said, self.reports = CancelToken(), [], []

    def log(self, text):
        self.said.append(text)

    def report(self, percent, message=''):
        self.reports.append((percent, message))


def only(monkeypatch, *keys):
    monkeypatch.setattr(checkup, 'CHECKS', {key: checkup.CHECKS[key] for key in keys})


def test_here_everything_works_and_nothing_is_left_behind():
    result = checkup.run(job := Job())
    assert result.problems == [], result.text()
    assert result.summary() == advanced_texts.CHECK_ALL_GOOD and len(result.findings) == len(advanced_texts.CHECK_TITLES) == 5
    assert result.text().count('✓') == 5 and len(job.reports) == 5
    root = safety.output_folder()
    assert not root.exists() or not [path for path in root.iterdir() if path.name.startswith(safety.WORKSPACE_PREFIX)
                                     and path.is_dir()]


def test_each_problem_is_a_sentence_and_the_rest_is_still_checked(monkeypatch):
    def broken(*_args, **_options):
        raise ProcessFailed(r'ffmpeg failed: D:\Secret folder\check.mp4: Unknown encoder')
    monkeypatch.setattr(proc, 'run', broken)
    monkeypatch.setattr(startcheck, 'module_names', lambda: ['core.not_there'])
    monkeypatch.setattr(registry, 'discover', lambda: [registry.LoadedTool('trim', None, 'Traceback: broken')])
    monkeypatch.setattr(safety.OutputGuard, 'check_room', lambda self, size: 1 / 0)
    result = checkup.run(Job())
    assert [one.problem for one in result.findings] == [advanced_texts.CHECK_PAGES_BROKEN, '', advanced_texts.CHECK_MAKING_BROKEN, advanced_texts.CHECK_FAILED, '']
    assert result.summary().splitlines()[0] == '3 problems:'
    said = result.text()
    assert 'core.not_there' in said and 'Unknown encoder' in said and 'ZeroDivisionError' in said and 'Traceback: broken' in said
    assert 'Secret' not in said and 'Unknown encoder' not in result.summary()


def test_a_missing_program_keeps_its_own_words(monkeypatch):
    only(monkeypatch, 'making')

    def missing(_name):
        raise ToolMissing('ffmpeg is not there')
    monkeypatch.setattr(proc, 'exe', missing)
    assert checkup.run(Job()).problems[0].problem == 'ffmpeg is not there'


def test_settings_that_cannot_be_saved_are_told(monkeypatch):
    only(monkeypatch, 'saving')
    monkeypatch.setattr(settings.Settings, 'flush', lambda self, *a, **k: False)
    assert checkup.run(Job()).problems[0].problem == advanced_texts.CHECK_SAVING_BROKEN


def test_it_can_be_cancelled(monkeypatch):
    only(monkeypatch, 'pages')
    job = Job()
    job.token.cancel()
    with pytest.raises(Cancelled):
        checkup.run(job)
