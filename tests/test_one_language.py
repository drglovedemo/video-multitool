"""Another language chosen in the setup: until the restart the window keeps to the one it was built in."""
import pytest
from PySide6.QtWidgets import QAbstractButton, QComboBox, QLabel, QLineEdit, QWidget

from app import texts, window_texts
from app.settings.advanced import texts as advanced_texts
from app.setup import texts as setup_texts
from core import language, theme
from tests.test_setup import empty_path, past_options, windows_recipes  # noqa: F401
from tests.test_setup_steps import new_here, start  # noqa: F401

pytestmark = pytest.mark.gui


def said(window, setup) -> dict:
    """Every text of the window, seen or not, without the setup's own."""
    found = {}
    for widget in window.findChildren(QWidget):
        if widget is setup or setup.isAncestorOf(widget):
            continue
        text = (widget.text() if isinstance(widget, (QLabel, QAbstractButton)) else widget.placeholderText() if isinstance(widget, QLineEdit)
                else widget.currentText() if isinstance(widget, QComboBox) else '')
        found[widget] = text, widget.toolTip(), widget.accessibleName()
    return found


def spanish(window, setup) -> list:
    """The texts of the window that are the Spanish ones of a sentence that is another in English."""
    english, other = set(), set()
    for name in language.registered():
        translated = language.translation(name)
        for key, value in language.english(name).items():
            theirs = getattr(translated, key, None)
            if isinstance(value, str) and isinstance(theirs, str) and value != theirs:
                english.add(value)
                other.add(theirs)
    return [text for texts in said(window, setup).values() for text in texts if text in other - english]


@pytest.mark.parametrize('leave', ['continue', 'close', 'escape'])
def test_the_window_stays_in_its_language_until_the_restart(qtbot, empty_path, windows_recipes, new_here, leave):  # noqa: F811
    window, setup = start(qtbot)
    window.build_all()
    setup.language_choice.set_value(language.SPANISH)
    setup.language_continue.click()
    setup.look_step.appearance.buttons['dark'].click()
    setup.look_step.go_on.click()
    assert spanish(window, setup) == []         # setup's options step is in Spanish, the window behind it is not
    past_options(qtbot, setup)
    assert setup.windowTitle() == setup_texts.WINDOW_TITLE != language.english('app.setup.texts')['WINDOW_TITLE']
    window.check_programs()                     # as after an install that ended meanwhile
    window.settings_page.advanced.check_programs()
    window.settings_page.installs.changed.emit()
    assert spanish(window, setup) == []         # behind the setup that is still open, too
    {'continue': setup.done_button.click, 'close': setup.close, 'escape': setup.reject}[leave]()
    assert not setup.isVisible() and language.current() == language.ENGLISH and new_here.get(language.SETTING) == language.SPANISH
    page = window.settings_page
    assert not page.general.restart_line.isHidden() and 'Español (México)' in page.general.language_row.note_labels[0].text()
    for widget in window.tool_widgets.values():
        window.stack.setCurrentWidget(widget)
    theme.apply('light')
    window.check_programs()
    qtbot.waitUntil(lambda: window.settings_page.advanced.programs_summary.text() != advanced_texts.CHECKING, timeout=10000)
    assert spanish(window, setup) == [] and window.bottom_bar.message() in (window_texts.READY, window_texts.BAR_MISSING)


def test_setup_opened_again_speaks_the_window_s_language_and_still_offers_the_restart(qtbot, empty_path, windows_recipes, new_here):  # noqa: F811
    window, setup = start(qtbot)
    setup.language_choice.set_value(language.SPANISH)
    setup.language_continue.click()
    setup.look_step.go_on.click()
    setup.close()
    assert window.offer_setup() is setup and setup.windowTitle() == language.english('app.setup.texts')['WINDOW_TITLE']
    assert setup.restart_button.isVisible() and 'Español (México)' in setup.restart_note.text()
    assert setup.done_button.text() == language.english('app.setup.texts')['BUTTON_CONTINUE']
    setup.close()
    window.settings_page.open_setup()
    assert setup.language_choice.value() == language.SPANISH        # what was chosen, to go on with or to take back


def test_a_page_opened_behind_the_setup_is_built_in_the_window_s_language(qtbot, empty_path, windows_recipes, new_here):  # noqa: F811
    window, setup = start(qtbot)
    setup.language_choice.set_value(language.SPANISH)
    setup.language_continue.click()
    window.build_all()
    setup.look_step.go_on.click()
    past_options(qtbot, setup)
    assert setup.programs_step.isVisible() and setup.windowTitle() == language.translation('app.setup.texts').WINDOW_TITLE
    assert setup.restart_button.text() == language.translation('app.texts').BUTTON_RESTART
    assert 'Reinicia' in setup.restart_note.text()
    for unit, extra in setup.extras.items():                    # a page's own download, in the words of that page
        shown, english = setup.rows[unit].detail.text(), extra.texts()[1]
        assert shown and shown != english
    assert spanish(window, setup) == [] and language.current() == language.ENGLISH
    setup.close()
    assert spanish(window, setup) == []


def test_only_the_modules_asked_for_change_their_language():
    before = window_texts.READY, setup_texts.WINDOW_TITLE
    with language.speaking(language.SPANISH, 'app.setup.texts'):
        assert window_texts.READY == before[0] and setup_texts.WINDOW_TITLE != before[1]
        with language.speaking(language.ENGLISH, 'app.setup.texts'):
            assert setup_texts.WINDOW_TITLE == before[1]
        assert setup_texts.WINDOW_TITLE != before[1]
    assert (window_texts.READY, setup_texts.WINDOW_TITLE) == before
    language.use_only(language.SPANISH, 'app.setup.texts')
    language.use(language.ENGLISH)
    assert setup_texts.WINDOW_TITLE == before[1]
