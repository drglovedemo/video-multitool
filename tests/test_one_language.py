"""Another language chosen in the setup: until the restart the window keeps to the one it was built in."""
import pytest
from PySide6.QtWidgets import QAbstractButton, QComboBox, QLabel, QLineEdit, QWidget

from app import texts, window_texts
from app.setup import texts as setup_texts
from core import language, looks, theme
from tests.test_setup import empty_path, windows_recipes  # noqa: F401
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
    setup.look_step.cards.cards[looks.MONITORS].click()
    setup.look_step.go_on.click()
    assert setup.windowTitle() == setup_texts.WINDOW_TITLE != language.english('app.setup.texts')['WINDOW_TITLE']
    window.check_programs()                     # as after an install that ended meanwhile
    window.settings_page.check_programs()
    {'continue': setup.done_button.click, 'close': setup.close, 'escape': setup.reject}[leave]()
    assert not setup.isVisible() and language.current() == language.ENGLISH and new_here.get(language.SETTING) == language.SPANISH
    page = window.settings_page
    assert not page.language_restart.isHidden() and 'Español (México)' in page.language_row.note_labels[0].text()
    for widget in window.tool_widgets.values():
        window.stack.setCurrentWidget(widget)
    theme.apply('light', look=looks.MONOCHROME)
    window.check_programs()
    qtbot.waitUntil(lambda: window.settings_page.programs_summary.text() != texts.CHECKING, timeout=10000)
    assert spanish(window, setup) == [] and window.bottom_bar.message() in (window_texts.READY, setup_texts.BAR_MISSING)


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
