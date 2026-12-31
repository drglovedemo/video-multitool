"""The app's language: English and Spanish (Mexico) texts, the setup window's language step, Settings →
Language and Restart now. Hidden or off-screen windows only.

The 960×600 layout in Spanish is checked in tests/test_layout.py (its page tests run in both languages).
"""
import importlib
import re
import string
import sys
import types
from pathlib import Path

import pytest
from PySide6.QtCore import QLocale
from PySide6.QtGui import QRawFont
from PySide6.QtWidgets import QAbstractButton, QRadioButton, QApplication, QFileDialog

from app import registry
from core import fonts, language, programs
from core.language import Plural
from tests.test_setup import past_options

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ('core', 'app', 'tools')


def modules(pattern: str) -> list[str]:
    """The modules whose files are named like this, wherever they are: a new page's texts are covered by being there."""
    return sorted('.'.join(path.relative_to(ROOT).with_suffix('').parts) for folder in FOLDERS
                  for path in (ROOT / folder).rglob(pattern))


SPANISH_END = language.suffix(language.SPANISH)
TEXT_MODULES = [name.removesuffix(SPANISH_END) for name in modules(f'*texts{SPANISH_END}.py')]

# Words that are the same in both languages, and names. A text made only of these, of figures and signs, or of {fields}
# may read the same in Spanish; any other word means that the text is still in English.
SAME_WORDS = set("""video videos normal extras error fps s
    finder discord nitro tv webm general windows mac""".split())
NAMES = ('Nitro Basic', 'Martin Riedl', 'WebP')


def fields(text: str) -> set:
    """The {fields} of a text, with their formats (``{seconds:.1f}`` → ('seconds', '.1f'))."""
    return {(name, spec) for _, name, spec, _ in string.Formatter().parse(text) if name is not None}


def reads_the_same_in_both(text: str) -> bool:
    for name in NAMES:
        text = text.replace(name, '')
    words = re.findall(r'[^\W_]+', re.sub(r'\{[^}]*\}', ' ', text))
    technical = re.compile(r'[A-Z]*\d+[A-Z\d]*|[A-Z]{1,4}')               # MP4, H.264, AV1, MOV
    return all(word.casefold() in SAME_WORDS or technical.fullmatch(word) for word in words)


def single_texts(where: str, english, theirs):
    """(where, English text, Spanish text) for every single text in a value: tables, lists and plural forms, however deep."""
    if isinstance(english, dict):
        assert isinstance(theirs, dict) and set(theirs) == set(english), where
        inside = [(f'{where}[{key!r}]', english[key], theirs[key]) for key in english]
    elif isinstance(english, (tuple, list)):
        assert isinstance(theirs, type(english)) and len(theirs) == len(english), where
        inside = [(f'{where}[{place}]', *both) for place, both in enumerate(zip(english, theirs))]
    elif isinstance(english, Plural):
        assert isinstance(theirs, Plural), where
        inside = [(f'{where}.{form}', *both) for form, both in zip(('one', 'other'), zip(english.forms(), theirs.forms()))]
    else:
        yield where, english, theirs
        return
    for each in inside:
        yield from single_texts(*each)


def pairs(name: str):
    """(where, English text, Spanish text or None) for every single text of a module."""
    importlib.import_module(name)
    spanish = language.translation(name, language.SPANISH)
    for key, english in language.english(name).items():
        yield from single_texts(f'{name}.{key}', english, getattr(spanish, key, None))


def test_every_texts_module_has_its_spanish_twin():
    """Found on disk, so nothing has to be listed: each ``*texts.py`` beside its ``*texts_es_mx.py``, and both in use."""
    english = [name for name in modules('*texts.py')]
    assert english == TEXT_MODULES and 'app.window_texts' in english
    for name in english:
        importlib.import_module(name)
    assert set(english) <= set(language.registered())
    pages = {loaded.name for loaded in registry.discover()}
    assert {f'tools.{page}.texts' for page in pages} <= set(english)


@pytest.mark.parametrize('name', TEXT_MODULES)
def test_every_english_text_has_a_spanish_one_with_the_same_fields(name):
    for where, english, spanish in pairs(name):
        assert isinstance(spanish, str), f'{where}: no Spanish text'
        assert fields(spanish) == fields(english), where


@pytest.mark.parametrize('name', TEXT_MODULES)
def test_no_spanish_text_is_empty_or_left_in_english(name):
    for where, english, spanish in pairs(name):
        assert spanish and spanish.strip(), f'{where} is empty'
        assert spanish != english or reads_the_same_in_both(english), f'{where} is still English'


@pytest.mark.parametrize('name', TEXT_MODULES)
def test_the_apps_font_has_every_character_of_the_texts(name, qapp):
    """A character it lacks comes from another font, or shows as an empty box. ⌘ is in the Mac's own font, and only Macs show it."""
    font = QRawFont(str(fonts.FOLDER / 'SplineSans-Regular.ttf'), 16)
    lacking = {(where, sign) for where, *both in pairs(name) for text in both for sign in str(text or '')
               if sign.isprintable() and sign != '⌘' and not all(font.glyphIndexesForString(sign))}
    assert not lacking


def test_the_spanish_modules_have_no_texts_english_does_not_have():
    """A name only in Spanish would be a typo: it would never be shown."""
    for name in TEXT_MODULES:
        importlib.import_module(name)
        spanish = language.translation(name, language.SPANISH)
        extra = {key for key in vars(spanish) if language.is_text_name(key)} - set(language.english(name))
        assert extra == set(), name


def test_switching_the_language_changes_every_registered_text_and_back():
    from app import window_texts
    from app.setup import texts as setup_texts
    from core import errors
    language.use(language.SPANISH)
    assert window_texts.ACTIVITY == 'Actividad' and window_texts.SETTINGS == 'Configuración'
    assert setup_texts.LANGUAGE_TITLE == 'Idioma' and str(errors.Cancelled()) == 'Cancelado'
    language.use(language.ENGLISH)
    assert window_texts.ACTIVITY == 'Activity' and window_texts.SETTINGS == 'Settings'
    assert str(errors.Cancelled()) == 'Cancelled'


def test_a_missing_spanish_text_falls_back_to_english_and_is_noted_once(monkeypatch, capsys):
    monkeypatch.setattr(language, '_english', {})       # only the fake modules below, in this test
    monkeypatch.setattr(language, 'missing', set())
    english = types.ModuleType('fake_texts')
    english.HELLO, english.BYE, english.TABLE = 'Hello', 'Bye {name}', {'a': 'A', 'b': 'B'}
    spanish = types.ModuleType('fake_texts_es_mx')
    spanish.HELLO, spanish.TABLE = 'Hola', {'a': 'Á'}
    untranslated = types.ModuleType('fake_untranslated')
    untranslated.ONLY = 'Only English'
    for module in (english, spanish, untranslated):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    language.register('fake_texts')
    language.register('fake_untranslated')

    language.use(language.SPANISH)
    assert english.HELLO == 'Hola' and english.BYE.format(name='x') == 'Bye x'
    assert english.TABLE == {'a': 'Á', 'b': 'B'} and untranslated.ONLY == 'Only English'
    language.use(language.SPANISH)                       # again: nothing new is noted
    noted = capsys.readouterr().err
    assert noted.count('fake_texts.BYE') == 1 and noted.count("fake_texts.TABLE['b']") == 1
    assert noted.count('no fake_untranslated_es_mx module') == 1
    language.use(language.ENGLISH)
    assert (english.HELLO, english.TABLE, untranslated.ONLY) == ('Hello', {'a': 'A', 'b': 'B'}, 'Only English')


def test_plural_texts_pick_the_form_by_count():
    from app.settings.advanced import texts
    from app.settings.files import texts as files_texts
    assert files_texts.CREATED_COUNT.format(count=1) == '1 file'
    assert files_texts.CREATED_COUNT.format(count=3) == '3 files, newest first'
    language.use(language.SPANISH)
    assert files_texts.CREATED_COUNT.format(count=1) == '1 archivo'
    assert files_texts.CREATED_COUNT.format(count=0).startswith('0 archivos')
    assert texts.TESTS_FAILED_COUNT.format(count=2) == '2 fallaron'


@pytest.mark.parametrize('tags, expected', [
    (['es-MX', 'en-US'], language.SPANISH), (['es_ES'], language.SPANISH), (['es'], language.SPANISH),
    (['en-GB', 'es-MX'], language.ENGLISH), (['fr-FR', 'es-419'], language.SPANISH), (['fr-FR', 'de'], language.ENGLISH),
    ([], language.ENGLISH), (None, language.ENGLISH)])
def test_the_computers_language_picks_the_first_one_we_have(tags, expected):
    assert language.from_system(tags) == expected


def test_qts_own_language_list_is_understood():
    assert language.from_system(QLocale(QLocale.Language.Spanish, QLocale.Country.Mexico).uiLanguages()) == \
        language.SPANISH
    assert language.from_system(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates).uiLanguages()) == \
        language.ENGLISH


# ---------- start-up, the setup window, Settings ----------

@pytest.fixture
def window(qtbot, monkeypatch):
    from app.window import MainWindow

    def make():
        monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
        win = MainWindow()
        qtbot.addWidget(win)
        win.resize(1200, 800)
        return win
    return make


@pytest.mark.parametrize('in_language', ['es-MX'], indirect=True)
def test_the_saved_language_is_used_at_the_next_start(qapp, isolated_settings, window, in_language):
    """What app.main does before any widget is built: the saved choice wins over the computer's language. (``in_language``
    reads the pages' names again: here they were loaded long before.)"""
    from app.main import use_language
    language.use(language.ENGLISH)
    isolated_settings.set(language.SETTING, language.SPANISH)
    translator = use_language(qapp)
    try:
        assert language.current() == language.SPANISH
        win = window()
        spanish = [importlib.import_module(f'tools.{loaded.name}.texts_es_mx').TITLE for loaded in registry.discover()]
        assert [page.title for page in win.tabs.pages] == [*spanish, 'Configuración']
        assert [page.button.accessibleName() for page in win.tabs.pages if page.button] == \
            [page.title for page in win.tabs.pages if page.button]
        page = win.settings_page
        computer = page.computer.name()
        assert [row.title.text() for row in page.overview.rows.values()] == ['General', 'Apariencia', 'Reproductor', 'Archivos', computer, 'Avanzado']
        assert page.general.language.currentData() == language.SPANISH and page.general.restart_line.isHidden()
    finally:
        if translator is not None:
            qapp.removeTranslator(translator)


def test_qts_own_words_follow_the_language(qtbot, qapp, isolated_settings):
    from app.main import use_language
    isolated_settings.set(language.SETTING, language.SPANISH)
    translator = use_language(qapp)
    try:
        if translator is None:
            pytest.skip("PySide6's own Spanish texts are not installed here")
        assert QApplication.translate('QPlatformTheme', 'Cancel') == 'Cancelar'
    finally:
        if translator is not None:
            qapp.removeTranslator(translator)


def test_first_start_without_a_language_shows_the_language_step_first(qtbot, isolated_settings, window, monkeypatch):
    from app.setup import texts_es_mx as setup_es
    setup_en = language.english('app.setup.texts')
    isolated_settings.set(language.SETTING, None)
    monkeypatch.setattr(programs, 'missing', lambda *names: [])          # even when every program is found
    win = window()
    win.show()
    setup = win.offer_setup()
    assert setup is not None and setup.isVisible() and setup.windowTitle() == 'Welcome to Video Multitool'
    assert setup.language_step.isVisible() and not setup.programs_step.isVisible()
    choices = [button.text() for button in setup.language_choice.buttons.values()]
    assert choices == ['English', 'Español (México)']             # each in its own language
    assert setup.language_choice.value() == language.ENGLISH      # the computer's language (the tests use English)
    assert setup.language_continue.isDefault()

    setup.language_choice.set_value(language.SPANISH)
    setup.language_continue.click()
    setup.look_step.go_on.click()
    past_options(qtbot, setup)
    assert isolated_settings.get(language.SETTING) == language.SPANISH
    assert setup.language == language.SPANISH and language.current() == language.ENGLISH         # only setup, until the restart
    assert setup.language_step is None and setup.programs_step.isVisible() and setup.done_button.isDefault()
    assert setup.windowTitle() == setup_es.WINDOW_TITLE != setup_en['WINDOW_TITLE']
    assert setup.rows['ffmpeg'].name.text() == 'Motor de video (ffmpeg)'
    # the main window was built in English: a restart shows Spanish everywhere, and both places offer it
    assert setup.restart_button.isVisible() and 'Español (México)' in setup.restart_note.text()
    page = win.settings_page
    assert page.general.language.currentData() == language.SPANISH and not page.general.restart_line.isHidden()
    assert win.offer_setup() is None                              # chosen now, and nothing is missing


def test_the_language_step_starts_with_the_computers_language(qtbot, isolated_settings, window):
    isolated_settings.set(language.SETTING, None)
    language.use(language.SPANISH)                                # what app.main does on a Spanish computer
    win = window()
    setup = win.settings_page.open_setup()
    assert setup.language_choice.value() == language.SPANISH and setup.windowTitle() == 'Te damos la bienvenida a Video Multitool'
    setup.language_continue.click()                               # the same as the window: no restart needed
    setup.look_step.go_on.click()
    past_options(qtbot, setup)
    assert isolated_settings.get(language.SETTING) == language.SPANISH
    assert setup.programs_step.isVisible() and not setup.restart_button.isVisible()


def test_run_setup_again_shows_the_language_step_and_a_missing_program_does_not(qtbot, window, monkeypatch):
    win = window()
    win.show()
    setup = win.settings_page.open_setup()                         # Run setup again
    assert setup.language_step is not None and setup.language_step.isVisible()
    setup.language_continue.click()                                # English again: nothing to restart
    setup.look_step.go_on.click()
    past_options(qtbot, setup)
    assert setup.programs_step.isVisible() and not setup.restart_button.isVisible()
    setup.close()
    monkeypatch.setattr(programs, 'missing', lambda *names: ['ffmpeg'])
    assert win.offer_setup() is setup and setup.language_step is None and setup.programs_step.isVisible()


def test_a_hidden_start_asks_for_the_language_once_the_window_shows(qtbot, isolated_settings, window, monkeypatch):
    isolated_settings.set(language.SETTING, None)
    monkeypatch.setattr(programs, 'missing', lambda *names: [])
    win = window()
    win.ask_language_when_shown()                                 # app.main after a start hidden in the tray
    qtbot.wait(300)
    assert win.settings_page.setup_window is None                 # nothing while hidden
    win.show()
    qtbot.waitUntil(lambda: win.settings_page.setup_window is not None
                    and win.settings_page.setup_window.isVisible(), timeout=3000)
    assert win.settings_page.setup_window.language_step.isVisible()


def test_a_hidden_start_does_not_ask_when_a_language_was_chosen_meanwhile(qtbot, isolated_settings, window):
    isolated_settings.set(language.SETTING, None)
    win = window()
    win.ask_language_when_shown()
    isolated_settings.set(language.SETTING, language.ENGLISH)     # e.g. in Settings, opened from the tray
    win.show()
    qtbot.wait(400)
    assert win.settings_page.setup_window is None


def test_settings_language_saves_the_choice_and_offers_a_restart(qtbot, isolated_settings, window, monkeypatch):
    from app import launch
    win = window()
    win.show()
    page = win.settings_page
    row = page.general.language_row
    assert row.title.text() == 'Language' and page.general.language.count() == 2
    assert [page.general.language.itemText(i) for i in range(2)] == ['English', 'Español (México)']
    page.general.language.setCurrentIndex(page.general.language.findData(language.SPANISH))
    assert isolated_settings.get(language.SETTING) == language.SPANISH
    assert language.current() == language.ENGLISH                 # the window keeps its language until the restart
    assert not page.general.restart_line.isHidden()
    assert row.note_labels[0].text() == 'Restart Video Multitool to use Español (México).'
    page.general.language.setCurrentIndex(page.general.language.findData(language.ENGLISH))
    assert page.general.restart_line.isHidden() and isolated_settings.get(language.SETTING) == language.ENGLISH

    page.general.language.setCurrentIndex(page.general.language.findData(language.SPANISH))
    started, quit_ = [], []
    monkeypatch.setattr(launch, 'start_new_copy', lambda *_: started.append(True))
    monkeypatch.setattr(win, '_quit_application', lambda: quit_.append(True))
    listener = types.SimpleNamespace(stopped=False)
    listener.stop_listening = lambda: setattr(listener, 'stopped', True)
    win.listener = listener
    page.general.restart.click()
    assert started == quit_ == [True] and listener.stopped and not win.isVisible()


def test_restart_now_does_nothing_when_the_window_stays_open(qtbot, window, monkeypatch):
    from app import launch
    win = window()
    win.show()
    started = []
    monkeypatch.setattr(launch, 'start_new_copy', lambda *_: started.append(True))
    monkeypatch.setattr(win, 'close', lambda: None)               # e.g. "Cancel running jobs?" answered No
    assert win.restart_app() is False and started == []


def test_a_new_copy_is_started_the_way_this_one_was_started(monkeypatch):
    import subprocess
    from app import launch
    calls = []
    monkeypatch.setattr(subprocess, 'Popen', lambda args, **options: calls.append((args, options)))
    launch.start_new_copy()
    (args, options), = calls
    program, script = launch.program()
    assert args == [str(program)] + ([str(script)] if script else [])
    assert options['stdin'] == subprocess.DEVNULL and options['close_fds']


def test_the_setup_window_in_spanish_has_no_cut_off_buttons(qtbot, app_look, isolated_settings, window):
    from app.setup import texts
    isolated_settings.set(language.SETTING, language.SPANISH)
    language.use(language.SPANISH)
    win = window()
    win.show()
    setup = win.settings_page.open_setup()
    qtbot.waitExposed(setup)
    for step in ('language', 'look', 'options', 'programs'):
        visible = [b for b in setup.findChildren(QAbstractButton) if b.isVisible() and b.text().strip()]
        assert visible and all(b.width() >= b.minimumSizeHint().width() if isinstance(b, QRadioButton) else
                               b.width() >= b.sizeHint().width() for b in visible), step          # (a look card is as wide as it may be)
        assert setup.height() >= setup.layout().totalHeightForWidth(setup.width()) - 1, step
        if step == 'language':
            setup.language_continue.click()
        elif step == 'look':
            setup.look_step.go_on.click()
        elif step == 'options':
            past_options(qtbot, setup)
    assert setup.windowTitle() == texts.WINDOW_TITLE
