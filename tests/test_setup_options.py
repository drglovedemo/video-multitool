"""The setup window's options step (app/setup/options_step.py). conftest.py gives every test its own registry and Start menu folder:
nothing of this computer's is read or written."""
import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from app import autostart, fileassoc, launch, rightclick, startmenu, tray
from app.moving import place
from app.settings.computer import texts as computer_texts
from app.setup import options_step, texts
from core import language, programs, system
from core.settings import REOPEN_LIST
from tests.test_setup import cut_off, empty_path, window_with, windows_recipes  # noqa: F401

pytestmark = pytest.mark.gui
windows = pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')
ALL = ['start_menu', 'tray', 'start', 'open_with', 'right_click', 'reopen_list']


@pytest.fixture
def made(monkeypatch, fake_start_menu):
    """The downloaded app, a tray, and a Start menu shortcut that is only noted (test_start_menu.py makes real ones)."""
    monkeypatch.setattr(launch, 'packaged', lambda: True)
    monkeypatch.setattr(launch, 'program', lambda: (Path(sys.executable), None))
    monkeypatch.setattr(tray, 'available', lambda: True)
    monkeypatch.setattr(place, 'standing', lambda copy: place.THERE)            # it is where programs belong (else: test_moving_window.py)
    there = {'start_menu': 'off', 'calls': []}

    def switch(on):
        there['calls'].append(on)
        there['start_menu'] = 'on' if on else 'off'
    monkeypatch.setattr(startmenu, 'turn_on', lambda: switch(True))
    monkeypatch.setattr(startmenu, 'turn_off', lambda: switch(False))
    monkeypatch.setattr(startmenu, 'state', lambda: there['start_menu'])
    return there


def reach(qtbot, code=None, new=False):
    """The options step of setup, opened as from Settings (``new``: as on the first start of a new installation)."""
    window = window_with(qtbot, *programs.NEEDED)
    if new:
        window.settings.set(language.SETTING, None)
    setup = window.settings_page.open_setup()
    if code:
        setup.language_choice.set_value(code)
    setup.language_continue.click()
    setup.look_step.go_on.click()
    return window, setup, setup.options_step


def switched(step) -> list:
    return [key for key, switch in step.switches.items() if switch.isChecked()]


def carried_on(qtbot, setup, step):
    step.go_on.click()
    qtbot.waitUntil(lambda: setup.options_step is None, timeout=30000)


@windows
def test_a_new_installation_starts_with_the_start_menu_on_and_nothing_changes_until_continue(qtbot, made, fake_run_registry,
                                                                                           empty_path, windows_recipes):  # noqa: F811
    window, setup, step = reach(qtbot, new=True)
    assert setup.windowTitle() == texts.OPTIONS_TITLE and step.go_on.isDefault()
    assert list(step.switches) == ALL and switched(step) == ['start_menu', 'reopen_list']
    assert [switch.accessibleName() for switch in step.switches.values()] == [
        texts.OPTION_START_MENU, texts.OPTION_TRAY, texts.OPTION_START, texts.OPTION_OPEN_WITH, texts.OPTION_RIGHT_CLICK,
        texts.OPTION_REOPEN]
    step.switches['right_click'].click()
    step.switches['tray'].click()
    assert made['calls'] == [] and fake_run_registry.values == {} and window.settings.get(tray.SETTING) is not True
    setup.close()                                           # closed without Continue: nothing happened
    assert made['calls'] == [] and fake_run_registry.values == {} and window.settings.get(tray.SETTING) is not True


@windows
def test_back_from_the_downloads_shows_what_was_chosen(qtbot, made, fake_run_registry, empty_path, windows_recipes):  # noqa: F811
    _window, setup, step = reach(qtbot, new=True)
    step.switches['start_menu'].click()                     # not wanted
    carried_on(qtbot, setup, step)
    setup.back_button.click()
    assert switched(setup.options_step) == ['reopen_list']
    carried_on(qtbot, setup, setup.options_step)
    assert made['calls'] == []


@windows
def test_continue_does_what_was_chosen_and_settings_shows_it(qtbot, made, fake_run_registry, empty_path, windows_recipes):  # noqa: F811
    window, setup, step = reach(qtbot, new=True)
    for key in ('tray', 'start', 'open_with', 'right_click', 'reopen_list'):
        step.switches[key].click()
    carried_on(qtbot, setup, step)
    assert setup.programs_step.isVisible()
    assert made['calls'] == [True] and autostart.state() == 'on' and rightclick.state() == 'on'
    assert fileassoc.windows_state() == 'on'
    assert window.settings.get(tray.SETTING) is True and window.settings.get(REOPEN_LIST) is False
    setup.done_button.click()
    page = window.settings_page
    assert all(switch.isChecked() for switch in (page.computer.start_menu, page.computer.right_click, page.computer.close_to_tray,
                                                 page.computer.start_with_windows))
    assert not page.player.reopen_list.isChecked() and page.computer.open_with_state == 'on'

    setup = page.open_setup()                               # run again: it shows how things are now
    setup.language_continue.click()
    setup.look_step.go_on.click()
    step = setup.options_step
    assert switched(step) == ['start_menu', 'tray', 'start', 'open_with', 'right_click']
    made['calls'].clear()
    before = dict(fake_run_registry.values)
    step.go_on.click()                                      # nothing changed: nothing is written again
    assert setup.options_step is None and made['calls'] == [] and fake_run_registry.values == before

    setup.back_button.click()
    step = setup.options_step
    for key in ('start_menu', 'tray', 'start', 'open_with', 'right_click'):
        step.switches[key].click()
    carried_on(qtbot, setup, step)
    assert made['calls'] == [False] and autostart.state() == rightclick.state() == fileassoc.windows_state() == 'off'
    assert window.settings.get(tray.SETTING) is False


@windows
def test_an_app_that_was_moved_is_put_right_by_continue(qtbot, made, empty_path, windows_recipes, monkeypatch):  # noqa: F811
    made['start_menu'] = 'moved'
    autostart.turn_on()
    monkeypatch.setattr(launch, 'program', lambda: (Path(sys.executable).with_name('new place.exe'), None))
    assert autostart.state() == 'moved'
    _window, setup, step = reach(qtbot)
    assert step.switches['start_menu'].isChecked() and step.switches['start'].isChecked()
    carried_on(qtbot, setup, step)
    assert made['calls'] == [True] and autostart.state() == 'on'


@windows
def test_what_cannot_be_done_is_said_in_one_line_and_the_next_continue_goes_on(qtbot, made, fake_run_registry, empty_path,
                                                                              windows_recipes, monkeypatch):  # noqa: F811
    def refused():
        raise OSError('no')
    monkeypatch.setattr(startmenu, 'turn_on', refused)
    _window, setup, step = reach(qtbot, new=True)
    step.switches['right_click'].click()
    height = setup.height()
    step.go_on.click()
    qtbot.waitUntil(step.go_on.isEnabled, timeout=30000)
    assert setup.options_step is step and step.said.text() == texts.OPTIONS_FAILED.format(what=texts.NOT_DONE['start_menu'])
    assert setup.height() == height and cut_off(setup) == []
    assert rightclick.state() == 'on'                       # one failing does not stop the others
    assert not step.switches['start_menu'].isChecked() and step.switches['right_click'].isChecked()
    step.go_on.click()
    assert setup.options_step is None and setup.programs_step.isVisible()


@windows
def test_the_menu_line_is_in_the_language_chosen_in_setup(qtbot, made, fake_run_registry, empty_path, windows_recipes):  # noqa: F811
    _window, setup, step = reach(qtbot, code=language.SPANISH)
    assert step.switches['reopen_list'].accessibleName() == 'Volver a abrir la última lista en el reproductor'
    step.switches['right_click'].click()
    carried_on(qtbot, setup, step)
    assert fake_run_registry.values[(rightclick.keys()[0], '')] == 'Agregar a la cola de Video Multitool'
    assert computer_texts.RIGHT_CLICK_LABEL == 'Add to Video Multitool’s queue'           # the window keeps its language


@windows
def test_its_right_click_switch_is_the_queues_alone(qtbot, made, fake_run_registry, empty_path, windows_recipes):  # noqa: F811
    """What was switched on in Settings for the pages stays, and is not shown here as "Add to queue"."""
    pages = [entry.id for entry in rightclick.entries() if entry.id != 'queue'][:3]
    for page in pages:
        rightclick.turn_on(entry=page)

    def on():
        return [key for key, state in rightclick.states().items() if state == 'on']
    _window, setup, step = reach(qtbot)
    assert 'right_click' not in switched(step)
    step.switches['right_click'].click()
    carried_on(qtbot, setup, step)
    assert on() == ['queue', *pages]
    setup.back_button.click()
    step = setup.options_step
    assert 'right_click' in switched(step)
    step.switches['right_click'].click()
    carried_on(qtbot, setup, step)
    assert on() == pages


def test_a_mac_shows_only_what_it_has(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(options_step.system, 'IS_WINDOWS', False)
    monkeypatch.setattr(options_step.system, 'IS_MAC', True)
    monkeypatch.setattr(tray, 'available', lambda: True)
    assert [option.key for option in options_step.options(isolated_settings, new=True)] == ['tray', 'open_with', 'reopen_list']
    monkeypatch.setattr(tray, 'available', lambda: False)
    assert [option.key for option in options_step.options(isolated_settings, new=True)] == ['open_with', 'reopen_list']


@pytest.mark.parametrize('code', list(language.LANGUAGES))
def test_tab_goes_through_the_step_in_reading_order(qtbot, made, empty_path, windows_recipes, app_look, code):  # noqa: F811
    window, setup, step = reach(qtbot, code=code)
    window.resize(960, 600)
    assert cut_off(setup) == [] and setup.height() <= 600
    expected = [*step.switches.values(), step.back, step.go_on]
    expected[0].setFocus()
    seen = [QApplication.focusWidget() or setup.focusWidget()]
    for _ in expected[1:]:
        setup.focusNextChild()
        seen.append(setup.focusWidget())
    assert seen == expected
