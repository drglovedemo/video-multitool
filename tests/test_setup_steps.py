"""The setup window's three steps: language, look, downloads."""
import pytest
from PySide6.QtWidgets import QLabel

from app.setup import texts
from core import language, looks, motion, moves, programs, settings, theme
from tests.test_setup import empty_path, window_with, windows_recipes  # noqa: F401
from tests.test_setup import cut_off

pytestmark = pytest.mark.gui


@pytest.fixture
def new_here(isolated_settings, app_look):
    """A computer the app was never used on: nothing saved but the folder the test may write into."""
    folder = isolated_settings.get('output_root')
    isolated_settings.path.unlink()
    settings.reset()
    settings.current().set('output_root', folder)
    theme.apply('dark', look=settings.current().get(looks.SETTING))         # as app.main does
    return settings.current()


def start(qtbot, *there):
    window = window_with(qtbot, *there)
    return window, window.offer_setup()


@pytest.mark.parametrize('there', [(), programs.NEEDED])
def test_the_first_start_has_three_steps_in_monochrome(qtbot, empty_path, windows_recipes, new_here, there):  # noqa: F811
    """Also when the video engine is there already."""
    _window, setup = start(qtbot, *there)
    assert setup.windowTitle() == texts.WELCOME_TITLE and theme.look().key == looks.MONOCHROME
    setup.language_continue.click()
    step = setup.look_step
    assert setup.windowTitle() == texts.LOOK_TITLE and step.isVisible() and setup.language_step is None
    assert not setup.programs_step.isVisible() and step.go_on.isDefault()
    assert step.cards.value() == looks.MONOCHROME == next(iter(step.cards.cards))       # chosen, and the first one
    step.go_on.click()
    assert setup.windowTitle() == texts.WINDOW_TITLE and setup.look_step is None and setup.programs_step.isVisible()
    assert new_here.get(looks.SETTING) == looks.MONOCHROME


@pytest.mark.parametrize('app_look', ['monitors', 'monochrome'], indirect=True)
@pytest.mark.parametrize('in_language', ['en', 'es-MX'], indirect=True)
def test_all_steps_say_which_one_they_are_and_have_one_size(qtbot, empty_path, windows_recipes, new_here, in_language,  # noqa: F811
                                                            monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    _window, setup = start(qtbot)
    sizes = []

    def look(number):
        qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=8000)
        qtbot.wait(20)
        sizes.append((setup.width(), setup.height()))
        words = [each.text() for each in setup.findChildren(QLabel) if each.isVisible()]
        assert texts.STEP.format(number=number, count=3) in words
        assert texts.STEP.startswith('Paso' if in_language == 'es-MX' else 'Step')
    look(1)
    for step, press in ((2, lambda: setup.language_continue.click()), (3, lambda: setup.look_step.go_on.click()),
                        (2, lambda: setup.back_button.click()), (1, lambda: setup.look_step.back.click())):
        press()
        assert id(setup) in moves._sheets           # one goes over into the other
        look(step)
    assert len(set(sizes)) == 1 and not cut_off(setup)


def test_quick_clicks_through_the_steps(qtbot, empty_path, windows_recipes, new_here, monkeypatch):  # noqa: F811
    monkeypatch.setenv(motion.ENV, 'on')
    _window, setup = start(qtbot)
    height = setup.height()
    setup.language_continue.click()
    setup.look_step.go_on.click()
    qtbot.wait(40)
    setup.back_button.click()
    setup.look_step.go_on.click()
    qtbot.waitUntil(lambda: motion.at_rest() and not moves._sheets, timeout=8000)
    assert setup.programs_step.isVisible() and setup.look_step is None and setup.height() == height


def test_who_closes_setup_stays_in_monochrome(qtbot, empty_path, windows_recipes, new_here):  # noqa: F811
    _window, setup = start(qtbot)
    setup.close()
    assert new_here.flush()
    assert settings.Settings(new_here.path).get(looks.SETTING) == looks.MONOCHROME


def test_a_click_changes_the_whole_app_at_once_and_settings_follows(qtbot, empty_path, windows_recipes, new_here):  # noqa: F811
    window, setup = start(qtbot)
    setup.language_continue.click()
    step, page = setup.look_step, window.settings_page
    step.cards.cards[looks.MONITORS].click()
    assert theme.look().key == new_here.get(looks.SETTING) == page.look.value() == step.cards.value() == looks.MONITORS
    for mode in ('light', 'dark', 'system'):
        step.appearance.set_value(mode)
        step.appearance_picked.emit(mode)
        assert new_here.get('appearance') == page.appearance.currentData() == mode
        assert mode == 'system' or theme.current() == mode
        assert theme.look().key == looks.MONITORS and cut_off(setup) == []
    step.go_on.click()
    assert new_here.get(looks.SETTING) == looks.MONITORS


def test_back_leads_through_the_steps_and_keeps_every_choice(qtbot, empty_path, windows_recipes, new_here):  # noqa: F811
    _window, setup = start(qtbot)
    setup.language_choice.set_value(language.SPANISH)
    setup.language_continue.click()
    setup.look_step.cards.cards[looks.MONITORS].click()
    setup.look_step.go_on.click()
    assert setup.back_button.isVisible() and setup.back_button.text() == 'Atrás'
    setup.back_button.click()
    assert setup.look_step.cards.value() == looks.MONITORS and not setup.programs_step.isVisible()
    setup.look_step.back.click()
    assert setup.look_step is None and setup.language_choice.value() == language.SPANISH
    assert setup.windowTitle() == texts.WELCOME_TITLE == 'Te damos la bienvenida a Video Multitool'     # still the first start
    assert setup.language_continue.isDefault() and not setup.done_button.isDefault()


@pytest.mark.parametrize('key', looks.KEYS)
def test_who_used_the_app_before_keeps_their_look(qtbot, empty_path, windows_recipes, isolated_settings, app_look, key):  # noqa: F811
    """Run setup again, and a first language step after an update from a version without one."""
    isolated_settings.set(looks.SETTING, key)
    theme.apply('dark', look=key)
    window = window_with(qtbot, *programs.NEEDED)
    setup = window.settings_page.open_setup()
    setup.language_continue.click()
    assert setup.look_step.cards.value() == key
    setup.look_step.go_on.click()
    assert isolated_settings.get(looks.SETTING) == theme.look().key == key


def test_only_the_downloads_when_a_program_is_missing(qtbot, empty_path, windows_recipes):  # noqa: F811
    """And then there is no "Step 3 of 3"."""
    _window, setup = start(qtbot)
    assert setup.windowTitle() == texts.WINDOW_TITLE and setup.look_step is None and not setup.back_button.isVisible()
    assert not setup.where.isVisible()


@pytest.mark.parametrize('code', list(language.LANGUAGES))
@pytest.mark.parametrize('app_look', looks.KEYS, indirect=True)
def test_nothing_is_cut_off_on_the_look_step(qtbot, empty_path, windows_recipes, isolated_settings, app_look, code):  # noqa: F811
    setup = window_with(qtbot, *programs.NEEDED).settings_page.open_setup()
    setup.language_choice.set_value(code)
    setup.language_continue.click()
    step = setup.look_step
    assert cut_off(setup) == [] and step.appearance.width() >= step.appearance.sizeHint().width()
    cards = step.cards
    assert cards.height() >= cards.heightForWidth(cards.width()) and cards.geometry().right() <= step.width()
    assert cards.cards[looks.MONITORS].y() == cards.cards[looks.MONOCHROME].y()         # beside each other
