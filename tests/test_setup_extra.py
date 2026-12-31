"""The setup window's optional row (Whisper, offered by the Subtitles page through ``core.toolkit.Extra``), the welcome, the
size of the window, and plain words on screen. Every download is imitated."""
import json
import re
import time
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from app.setup import window as setup_window
from app.setup import install, sources, texts, texts_es_mx
from core import language, programs
from core.errors import MultitoolError
from core.toolkit import Extra
from tests.test_setup import cut_off, empty_path, fake_install, finished, make_program, own, past_options, window_with, windows_recipes  # noqa: F401
from tests.pages import need

speech_texts, speech_texts_es_mx = need('subtitles.texts'), need('subtitles.texts_es_mx')
EXTRA = need('subtitles.extra').EXTRA

pytestmark = pytest.mark.gui


@pytest.fixture
def whisper(monkeypatch):
    """Whisper on a pretended internet. ``state.here``; ``state.action``: 'wait' (until it is stopped) or an error to raise."""
    state = SimpleNamespace(here=False, action=None, offered=True, fetched=0)

    def fetch(*, progress, cancel, log):
        state.fetched += 1
        progress(49)
        while state.action == 'wait':
            cancel.check()
            time.sleep(0.01)
        if isinstance(state.action, Exception):
            raise state.action
        state.here = True
    monkeypatch.setattr(EXTRA, 'here', lambda: state.here, raising=False)
    monkeypatch.setattr(EXTRA, 'offered', lambda: state.offered, raising=False)
    monkeypatch.setattr(EXTRA, 'size', lambda: 200_000_000, raising=False)
    monkeypatch.setattr(EXTRA, 'fetch', fetch, raising=False)
    return state


@pytest.fixture
def setup(qtbot, empty_path, windows_recipes, fake_install, whisper):  # noqa: F811
    """The programs step with the video engine there."""
    return window_with(qtbot, *programs.NEEDED).settings_page.open_setup(language_step=False)


def test_whisper_is_optional_and_installed_only_after_a_click(qtbot, setup, whisper):
    row = setup.rows['whisper']
    assert (row.name.text(), row.kind.text()) == ('Subtitles from speech (Whisper)', 'Optional, about 200 MB')
    assert row.status.text() == speech_texts.EXTRA_LATER and row.status.property('role') == 'dim'       # no problem
    assert setup.summary.text() == texts.APP_READY and setup.done_button.isDefault() and whisper.fetched == 0
    row.action.click()
    finished(qtbot, setup.installs, 'whisper')
    assert row.status.text() == texts.STATUS_INSTALLED and row.kind.text() == 'Optional' and not row.action.isVisible()
    assert whisper.fetched == 1 and setup.summary.text() == texts.ALL_READY


def test_whisper_can_be_cancelled(qtbot, setup, whisper):
    whisper.action, row = 'wait', setup.rows['whisper']
    row.action.click()
    qtbot.waitUntil(lambda: row.bar.isVisible() and row.status.text() == 'Downloading… 100 of 200 MB', timeout=5000)
    assert row.action.text() == texts.BUTTON_CANCEL and setup.summary.text() == texts.GOES_ON
    row.action.click()
    finished(qtbot, setup.installs, 'whisper')
    assert row.status.text() == texts.STATUS_CANCELLED and row.action.text() == texts.BUTTON_INSTALL


@pytest.mark.parametrize('error, said', [(MultitoolError('The download broke off.'), 'The download broke off.'),
                                         (KeyError('strange'), texts.UNEXPECTED)])
def test_when_whisper_fails_the_window_says_why_and_the_app_is_still_ready(qtbot, setup, whisper, error, said):
    whisper.action, row = error, setup.rows['whisper']
    row.action.click()
    finished(qtbot, setup.installs, 'whisper')
    assert row.status.text() == said and row.action.text() == texts.BUTTON_TRY_AGAIN
    assert setup.summary.text() == texts.APP_READY and setup.done_button.isDefault()
    assert row.details.isVisible()                          # why, in a technician's words
    dialog = setup.show_why('whisper')
    qtbot.addWidget(dialog)
    assert str(error).strip("'") in dialog.text()
    dialog.reject()
    whisper.action = None
    row.action.click()
    finished(qtbot, setup.installs, 'whisper')
    assert row.status.text() == texts.STATUS_INSTALLED and not row.details.isVisible()


def test_a_missing_whisper_never_opens_the_window_or_counts_as_missing(qtbot, empty_path, windows_recipes, whisper):  # noqa: F811
    window = window_with(qtbot, *programs.NEEDED)
    window.check_programs()
    assert window.offer_setup() is None and window.bottom_bar.text.text() == 'Ready'


def test_run_setup_again_shows_what_is_there(qtbot, setup, whisper):
    whisper.here = True
    page = setup.parent().settings_page
    assert page.open_setup() is setup and setup.windowTitle() == texts.LANGUAGE_TITLE      # no welcome a second time
    setup.language_continue.click()
    setup.look_step.go_on.click()
    past_options(qtbot, setup)
    assert [row.status.text() for row in setup.rows.values()] == [texts.STATUS_INSTALLED] * 2
    assert setup.summary.text() == texts.ALL_READY


def test_no_row_where_there_is_no_whisper_or_no_subtitles_page(qtbot, empty_path, windows_recipes, whisper):  # noqa: F811
    window = window_with(qtbot, *programs.NEEDED)
    installs = window.settings_page.installs
    assert list(installs.extras()) == ['whisper']
    whisper.offered = False                                 # a Mac app that came without its programs
    assert installs.extras() == {}
    whisper.offered = True
    window.bus.tools = [spec for spec in window.bus.tools if spec.id != 'subtitles']
    assert installs.extras() == {}
    window.bus.tools = [SimpleNamespace(extra='tools.no_such_page.extra:EXTRA')]
    assert installs.extras() == {}                          # a broken page does not take the window along
    assert list(window.settings_page.open_setup(language_step=False).rows) == ['ffmpeg']


def test_whisper_is_offered_as_the_page_fetches_it():
    assert isinstance(EXTRA, Extra) and EXTRA.id not in sources.UNITS
    assert EXTRA.offered() in (True, False) and not EXTRA.here() and 150e6 < EXTRA.size() < 250e6


def test_the_first_start_says_welcome(qtbot, empty_path, windows_recipes, whisper, isolated_settings):  # noqa: F811
    window = window_with(qtbot)
    isolated_settings.set(language.SETTING, None)
    setup = window.offer_setup()
    assert setup.windowTitle() == texts.WELCOME_TITLE
    assert any(not shown.pixmap().isNull() for shown in setup.language_step.findChildren(QLabel))
    setup.language_continue.click()
    setup.look_step.go_on.click()
    past_options(qtbot, setup)
    assert setup.windowTitle() == texts.WINDOW_TITLE and setup.rows['ffmpeg'].action.isDefault()


@pytest.mark.parametrize('keys', [False, True])
def test_enter_always_takes_the_next_step(qtbot, monkeypatch, empty_path, windows_recipes, fake_install, whisper, keys):  # noqa: F811
    """Also after the button that was pressed has gone: Enter must not land on Whisper's Install. The ring is for the keyboard."""
    monkeypatch.setattr(setup_window, 'on_keyboard', lambda: keys)
    setup = window_with(qtbot).settings_page.open_setup(language_step=False)
    row = setup.rows['ffmpeg']

    def ring_on(expected):
        return setup.focusWidget() is (expected if keys else setup)
    qtbot.waitUntil(lambda: ring_on(row.action), timeout=5000)
    qtbot.keyClick(setup.focusWidget(), Qt.Key.Key_Return)
    finished(qtbot, setup.installs, 'ffmpeg')
    assert row.status.text() == texts.STATUS_INSTALLED and not row.action.isVisible() and ring_on(setup.done_button)
    qtbot.keyClick(setup.focusWidget(), Qt.Key.Key_Return)
    assert not setup.isVisible() and whisper.fetched == 0


def test_no_letters_are_cut_off_when_a_row_says_more(qtbot, empty_path, windows_recipes, fake_install, whisper):  # noqa: F811
    """The window was as tall as the words before needed: the lower edge of the letters was missing during a download."""
    behaviour, _calls = fake_install
    behaviour['ffmpeg'] = whisper.action = 'wait'
    setup = window_with(qtbot).settings_page.open_setup(language_step=False)
    for row in setup.rows.values():
        row.action.click()
        qtbot.waitUntil(lambda row=row: row.bar.isVisible(), timeout=5000)
        assert cut_off(setup) == []
    behaviour['ffmpeg'] = 'fail'
    setup.installs.cancel('ffmpeg')
    finished(qtbot, setup.installs, 'ffmpeg')
    setup.rows['ffmpeg'].action.click()
    finished(qtbot, setup.installs, 'ffmpeg')
    assert setup.rows['ffmpeg'].action.text() == texts.BUTTON_TRY_AGAIN and cut_off(setup) == []
    setup.installs.cancel('whisper')
    finished(qtbot, setup.installs, 'whisper')


JARGON = re.compile(r'ffprobe|checksum|suma de verificaci|certific|archive|archivo comprimido|https?\b|signed|firmad|release|SHA|'
                    r'\{(host|code|file|pattern|output|program|folder)\}', re.IGNORECASE)


@pytest.mark.parametrize('module', [texts, texts_es_mx, speech_texts, speech_texts_es_mx])
def test_what_people_read_in_setup_has_no_technical_words(module):
    said = {name: value for name, value in vars(module).items() if name.isupper() and not name.startswith('LOG_')
            and name not in ('PUBLISHERS', 'REASON_HTTP', 'REASON_CERTIFICATE', 'REASON_CUT_OFF')}         # (for the log)
    if module in (speech_texts, speech_texts_es_mx):
        said = {name: said[name] for name in ('EXTRA_NAME', 'EXTRA_ABOUT', 'EXTRA_PUBLISHER', 'EXTRA_LATER', 'WRONG_FILE', 'REFUSED',
                                              'NOT_REACHED', 'DOES_NOT_START', 'NO_ROOM', 'FETCHING_NOW')}
    assert {name: value for name, value in said.items() if JARGON.search(json.dumps(value, ensure_ascii=False))} == {}


def test_the_technical_reason_is_in_the_log(monkeypatch, empty_path, windows_recipes):  # noqa: F811
    lines = []

    def refuse(*_args):
        raise install.SetupFailed(texts.BAD_CHECKSUM, detail='tools.zip: checksum 12, published 34')
    monkeypatch.setattr(install, '_fetch_all', refuse)
    with pytest.raises(install.SetupFailed, match='damaged or changed'):
        install.install('ffmpeg', web=object(), log=lines.append)
    assert lines == ['Why: tools.zip: checksum 12, published 34']
