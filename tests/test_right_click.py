"""Explorer's right-click menu (app/rightclick.py) and its row in Settings. The registry is a fake one in every test (conftest.py): the real
one is never read or written."""
from pathlib import Path

import pytest

from app import launch, registry as pages, rightclick
from app.fileassoc import CLASSES, Value
from app.settings.computer import texts
from app.window import MainWindow
from conftest import FakeRegistry
from core import language, media, system
from core.toolkit import EXTRAS
from tests.pages import using

PROGRAM = Path(r'C:\Some where\Video Multitool.exe')
DIRECTORY = rf'{CLASSES}Directory\shell'
PAGES = [loaded.spec for loaded in pages.discover() if loaded.spec and loaded.spec.accepts]
windows = pytest.mark.skipif(not system.IS_WINDOWS, reason='the row is there on Windows only')


def of(extension: str) -> str:
    return rf'{CLASSES}SystemFileAssociations\{extension}\shell'


@pytest.fixture
def reg(monkeypatch):
    monkeypatch.setattr(launch, 'packaged', lambda: True)
    monkeypatch.setattr(launch, 'program', lambda: (PROGRAM, None))
    monkeypatch.setattr(rightclick, 'windows_paths', lambda: (PROGRAM, None, PROGRAM))
    return FakeRegistry()


def moved(monkeypatch, name='elsewhere.exe'):
    monkeypatch.setattr(launch, 'program', lambda: (PROGRAM.with_name(name), None))


def switch_on(reg, *ids):
    for key in ids:
        rightclick.turn_on(registry=reg, entry=key)


def menu_on(reg, place) -> dict:
    """What Explorer shows there: a line's words -> its command, or the lines inside it."""
    inside = [key for key, name in reg.values if key.startswith(place + '\\') and name == '' and not key.endswith('\\command')]
    shown = {}
    for key in sorted(inside):
        head, *rest = key.removeprefix(place + '\\').split('\\')
        line = {reg.get(key, ''): reg.get(rf'{key}\command', '')}
        if rest:
            shown.setdefault(reg.get(rf'{place}\{head}', 'MUIVerb'), {}).update(line)
        else:
            shown |= line
    return shown


def test_the_queue_alone_is_written_exactly_as_before(reg):
    """So the entry somebody has from an earlier version is this one, not a second."""
    rightclick.turn_on('Add it', reg)
    where = [of(extension) for extension in media.VIDEO | media.AUDIO] + [DIRECTORY]
    expected = {}
    for place in where:
        key = rf'{place}\VideoMultitool.Queue'
        expected |= {(key, ''): 'Add it', (key, 'Icon'): str(PROGRAM), (key, 'MultiSelectModel'): 'Player',
                     (rf'{key}\command', ''): f'"{PROGRAM}" --queue "%1"'}
    assert reg.values == expected and rightclick.keys()[0].endswith('VideoMultitool.Queue')


def test_the_entry_of_an_earlier_version_stays_on_and_no_second_one_appears(reg):
    for place in [of(extension) for extension in media.VIDEO | media.AUDIO] + [DIRECTORY]:          # what v.0.13.0 wrote
        key = rf'{place}\VideoMultitool.Queue'
        for value in (Value(key, '', texts.RIGHT_CLICK_LABEL), Value(key, 'Icon', str(PROGRAM)), Value(key, 'MultiSelectModel', 'Player'),
                      Value(rf'{key}\command', '', f'"{PROGRAM}" --queue "%1"')):
            reg.set(value)
    before = dict(reg.values)
    assert rightclick.state(reg) == 'on' and [key for key, one in rightclick.states(reg).items() if one != 'off'] == ['queue']
    assert not rightclick.keep_up(registry=reg) and reg.values == before
    switch_on(reg, *[spec.id for spec in PAGES])                # into the menu: the old line does not stay beside it
    assert not [key for key, _ in reg.values if 'VideoMultitool.Queue' in key]
    assert list(menu_on(reg, of('.mp4'))) == ['Video Multitool'] and texts.RIGHT_CLICK_QUEUE in menu_on(reg, of('.mp4'))['Video Multitool']


def test_from_source_it_starts_run_pyw(monkeypatch):
    monkeypatch.setattr(launch, 'program', lambda: (Path(r'C:\py\pythonw.exe'), Path(r'C:\app\run.pyw')))
    assert rightclick.this_command() == r'"C:\py\pythonw.exe" "C:\app\run.pyw" --queue "%1"'
    assert rightclick.this_command('trim') == r'"C:\py\pythonw.exe" "C:\app\run.pyw" --to trim "%1"'


@pytest.mark.parametrize('spec', PAGES, ids=lambda spec: spec.id)
def test_each_page_has_its_line_on_the_files_it_takes_and_nowhere_else(reg, spec):
    assert spec.explorer, 'tool.py: explorer=texts.EXPLORER'
    switch_on(reg, spec.id)
    for kind in ('video', 'audio', 'image'):
        for extension in media.suffixes_of((kind,)):
            expected = {spec.explorer: f'"{PROGRAM}" --to {spec.id} "%1"'} if kind in spec.accepts else {}
            assert menu_on(reg, of(extension)) == expected, extension
    assert bool(menu_on(reg, DIRECTORY)) == spec.folders
    assert {data for (_, name), data in reg.values.items() if name == 'MultiSelectModel'} == {'Player'}        # up to 100 files
    assert rightclick.states(reg)[spec.id] == 'on' and rightclick.states(reg)['queue'] == 'off'
    rightclick.turn_off(reg, spec.id)
    assert reg.values == {}


def test_the_entries_are_the_queue_and_the_pages_that_take_files_in_their_order():
    order = [entry.id for entry in rightclick.entries()]
    first, extras = [[spec.id for spec in PAGES if (spec.section == EXTRAS) == there] for there in (False, True)]
    assert order == ['queue', *first, *extras] and not {'qr', 'size_calc'} & set(order)


def test_a_new_page_gets_its_line_without_a_list(reg, monkeypatch):
    from core.toolkit import ToolSpec
    new = ToolSpec(id='brand_new', title='New & odd', order=15, widget='x:Y', accepts=('image',))
    found = [*pages.discover(), pages.LoadedTool('brand_new', new)]
    monkeypatch.setattr(pages, 'discover', lambda: found)
    switch_on(reg, 'brand_new')
    assert menu_on(reg, of('.png')) == {'New && odd · Video Multitool': f'"{PROGRAM}" --to brand_new "%1"'}


@using('trim', 'convert', 'images', 'gifs')
def test_more_than_two_stand_together_under_one_line_with_short_names(reg, isolated_settings):
    switch_on(reg, 'queue', 'trim')
    assert set(menu_on(reg, of('.mp4'))) == {texts.RIGHT_CLICK_LABEL, 'Trim with Video Multitool'}
    switch_on(reg, 'convert', 'images', 'gifs')
    run = f'"{PROGRAM}" '
    assert menu_on(reg, of('.mp4')) == {'Video Multitool': {'Add to queue': run + '--queue "%1"', 'Convert': run + '--to convert "%1"',
                                                            'Trim': run + '--to trim "%1"', 'GIFs && frames': run + '--to gifs "%1"'}}
    assert list(menu_on(reg, of('.mp4'))['Video Multitool']) == ['Add to queue', 'Convert', 'Trim', 'GIFs && frames']      # Explorer sorts so too
    assert menu_on(reg, of('.mp3')) == {'Video Multitool': {'Add to queue': run + '--queue "%1"'}}
    assert menu_on(reg, of('.jpg')) == {'Video Multitool': {'Image converter': run + '--to images "%1"'}}
    assert list(menu_on(reg, DIRECTORY)['Video Multitool']) == ['Add to queue', 'Convert', 'Image converter']
    menu = rf"{of('.mp4')}\VideoMultitool.Menu"
    assert reg.get(menu, '') is None and reg.get(menu, 'Icon') == str(PROGRAM) and reg.get(menu, 'MultiSelectModel') == 'Player'
    assert reg.get(menu, 'ExtendedSubCommandsKey') == r'SystemFileAssociations\.mp4\shell\VideoMultitool.Menu'       # else it opens to nothing
    assert set(rightclick.states(reg).values()) == {'on', 'off'}

    isolated_settings.set(rightclick.GROUP, False)
    rightclick.write_again(reg)
    assert set(menu_on(reg, of('.mp4'))) == {texts.RIGHT_CLICK_LABEL, 'Trim with Video Multitool', 'Convert with Video Multitool',
                                            'Make a GIF with Video Multitool'}
    assert not [key for key, _ in reg.values if 'VideoMultitool.Menu' in key]
    isolated_settings.set(rightclick.GROUP, True)
    rightclick.write_again(reg)
    assert list(menu_on(reg, of('.mp4'))) == ['Video Multitool']
    isolated_settings.set(rightclick.GROUP, None)                                # nobody chose
    for key in ('convert', 'images', 'gifs'):                                    # two are left: each on its own again
        rightclick.turn_off(reg, key)
    assert set(menu_on(reg, of('.mp4'))) == {texts.RIGHT_CLICK_LABEL, 'Trim with Video Multitool'} and menu_on(reg, of('.jpg')) == {}


@pytest.mark.parametrize('together', [True, False])
def test_switching_off_removes_only_its_own_entries(reg, isolated_settings, together):
    isolated_settings.set(rightclick.GROUP, together)
    others = {(rf"{of('.mp4')}\Other\command", ''): 'x', (rf'{CLASSES}SystemFileAssociations\.mp4', 'PerceivedType'): 'video',
              (rf'{DIRECTORY}\VideoMultitool.QueueNot', ''): 'y', (rf'{DIRECTORY}\VideoMultitool.Menus', ''): 'z',
              (r'Software\VideoMultitool\Capabilities', 'ApplicationName'): 'Video Multitool'}
    reg.values.update(others)
    switch_on(reg, *[entry.id for entry in rightclick.entries()])
    assert len(reg.values) > 1000 and rightclick.state(reg) == 'on'
    rightclick.turn_off(reg)
    assert reg.values == others
    switch_on(reg, *[entry.id for entry in rightclick.entries()])
    for entry in rightclick.entries():                              # one after the other
        rightclick.turn_off(reg, entry.id)
    assert reg.values == others and rightclick.state(reg) == 'off'


def settle_on(reg, on) -> None:
    rightclick.turn_off(reg)
    switch_on(reg, *on)


@pytest.mark.parametrize('chosen', [None, True, False])
def test_any_combination_works_also_one_or_none_and_leaves_nothing(reg, isolated_settings, chosen):
    """Every switch on its own, together or not as the person wants it at any number."""
    import random
    every = rightclick.entries()
    ids = [entry.id for entry in every]
    draw = random.Random(7)
    isolated_settings.set(rightclick.GROUP, chosen)
    for on in ([], *[[one] for one in ids], *[draw.sample(ids, draw.randint(2, len(ids))) for _ in range(12)], ids):
        settle_on(reg, on)
        assert {key for key, state in rightclick.states(reg).items() if state == 'on'} == set(on)
        together = bool(on) and (chosen if chosen is not None else len(on) > 2)
        for place, kind in ((of('.mp4'), 'video'), (of('.mp3'), 'audio'), (of('.jpg'), 'image'), (DIRECTORY, None)):
            here = [entry for entry in every if entry.id in on and (entry.folders if kind is None else kind in entry.kinds)]
            lines = [(entry.name if together else entry.line).replace('&', '&&') for entry in here]
            seen = menu_on(reg, place)
            assert list(seen.get('Video Multitool', {}) if together else seen) == lines, (on, place)            # and in the tabs' order
            assert not together or list(seen) == ['Video Multitool'] * bool(here)
        for one in draw.sample(on, len(on)):
            rightclick.turn_off(reg, one)
        assert reg.values == {}, on


@using('trim', 'convert', 'gifs')
@pytest.mark.parametrize('together', [True, False])
def test_the_menu_goes_with_the_order_of_the_tabs(reg, isolated_settings, monkeypatch, together):
    isolated_settings.set(rightclick.GROUP, together)

    def lines():
        seen = menu_on(reg, of('.mp4'))
        return [word.split()[0] for word in (seen['Video Multitool'] if together else seen)]
    switch_on(reg, 'queue', 'gifs', 'trim', 'convert')
    assert lines() == (['Add', 'Convert', 'Trim', 'GIFs'] if together else ['Add', 'Convert', 'Trim', 'Make'])
    size, standard = len(reg.values), rightclick.order
    monkeypatch.setattr(rightclick, 'order', lambda specs: ['gifs', 'trim', *[one for one in standard(specs) if one not in ('gifs', 'trim')]])
    assert rightclick.state(reg) == 'on'                                # nothing is lost before it has followed
    old = {reg.get(rf'{key}\command', '') for key in rightclick.keys(reg)} - {None}
    assert len(old) == 4                                                # a move in between finds all of them
    assert rightclick.keep_up(registry=reg) and not rightclick.keep_up(registry=reg)
    assert lines() == (['Add', 'GIFs', 'Trim', 'Convert'] if together else ['Add', 'Make', 'Trim', 'Convert']) and len(reg.values) == size
    monkeypatch.setattr(rightclick, 'order', standard)                  # switched off in an order other than the one they were written in
    rightclick.turn_off(reg)
    assert reg.values == {}


@windows
@pytest.mark.gui
def test_a_new_order_in_the_settings_is_followed_at_once(qtbot, reg, isolated_settings, monkeypatch, fake_run_registry):
    switch_on(fake_run_registry, 'queue', *[spec.id for spec in PAGES])
    before = list(menu_on(fake_run_registry, of('.mp4'))['Video Multitool'])
    rightclick.follow(isolated_settings)
    standard = rightclick.order
    monkeypatch.setattr(rightclick, 'order', lambda specs: standard(specs)[::-1])
    isolated_settings.set('something_else', 1)
    qtbot.wait(100)
    assert list(menu_on(fake_run_registry, of('.mp4'))['Video Multitool']) == before
    isolated_settings.set(rightclick.ORDER, {'bar': [], 'extras': []})
    qtbot.waitUntil(lambda: not rightclick.keep_up() and list(menu_on(fake_run_registry, of('.mp4'))['Video Multitool'])
                    == [before[0], *before[:0:-1]], timeout=5000)


@pytest.mark.parametrize('together', [True, False])
def test_what_was_cut_short_can_still_be_taken_away(reg, isolated_settings, monkeypatch, together):
    isolated_settings.set(rightclick.GROUP, together)
    real, left = FakeRegistry.set, [150]

    def full(self, value):
        left[0] -= 1
        if left[0] < 0:
            raise OSError('no more')
        real(self, value)
    monkeypatch.setattr(FakeRegistry, 'set', full)
    with pytest.raises(OSError):
        rightclick.turn_all_on(reg)
    monkeypatch.setattr(FakeRegistry, 'set', real)
    assert reg.values
    rightclick.turn_off(reg)
    assert reg.values == {}


class Cut(BaseException):
    """The app was closed, or the power went: nothing more is written."""


@pytest.mark.parametrize('together', [True, False])
@pytest.mark.parametrize('what', ['another order', 'grouped or not', 'one off', 'all off', 'one on'])
def test_a_change_that_is_cut_short_anywhere_is_finished_at_the_next_start(reg, isolated_settings, monkeypatch, together, what):
    """What was on is on again, in the new order; what was switched off is off; and nothing of the old lines is left."""
    chosen = [entry.id for entry in rightclick.entries()][:4]
    isolated_settings.set(rightclick.GROUP, together)
    switch_on(reg, *chosen)
    before = dict(reg.values)

    if what == 'another order':
        line = [entry.id for entry in rightclick.entries() if entry.id != 'queue']
        isolated_settings.set(rightclick.ORDER, {'bar': line[::-1], 'extras': []})
    elif what == 'grouped or not':
        isolated_settings.set(rightclick.GROUP, not together)
    change = {'one off': lambda: rightclick.turn_off(reg, chosen[1]), 'all off': lambda: rightclick.turn_off(reg),
              'one on': lambda: rightclick.turn_on(registry=reg, entry='join')}.get(what, lambda: rightclick.write_again(reg))
    change()
    after, real = dict(reg.values), {name: getattr(FakeRegistry, name) for name in ('set', 'delete_tree', 'delete_value')}
    assert after == {} if what == 'all off' else after and not any(name == rightclick.GOING for _key, name in after)
    steps, number = 1, 0
    while number < steps:
        reg.values = dict(before)
        done = [0]

        def counted(function):
            def step(self, *args):
                if done[0] >= number:
                    raise Cut
                done[0] += 1
                function(self, *args)
            return step
        with monkeypatch.context() as power:
            for name, function in real.items():
                power.setattr(FakeRegistry, name, counted(function))
            try:
                change()
                break
            except Cut:
                pass
        rightclick.keep_up(registry=reg)
        if what == 'one on' and reg.values != after:    # cut before it was noted: it was not switched on, and all others are
            assert reg.values == before, number
        elif what in ('one off', 'all off') and number == 0:
            assert reg.values == before
        else:
            assert reg.values == after, number
        number += 1 if number < 12 else 7               # (about five hundred steps: the first ones, then every seventh)
        steps = number + 1
    assert number > 20 or what in ('one off', 'all off') and number > 5


@using('trim', 'convert', 'join')
@pytest.mark.parametrize('together', [True, False])
def test_a_page_that_does_not_load_once_keeps_its_line(reg, isolated_settings, monkeypatch, together):
    isolated_settings.set(rightclick.GROUP, together)
    switch_on(reg, 'trim', 'convert')
    before, found = dict(reg.values), pages.discover()
    with monkeypatch.context() as broken:
        broken.setattr(pages, 'discover', lambda: [pages.LoadedTool('trim', None, 'it broke') if one.name == 'trim' else one for one in found])
        rightclick.keep_up(registry=reg)
        switch_on(reg, 'join')
        moved(broken, 'new.exe')
        rightclick.write_again(reg)
        assert any('--to trim' in str(value) and 'new.exe' in str(value) for value in reg.values.values())
        assert not any(str(PROGRAM) in str(value) for (key, _name), value in reg.values.items() if key.endswith('\\command'))
    rightclick.write_again(reg)
    assert {entry for entry, state in rightclick.states(reg).items() if state == 'on'} == {'trim', 'convert', 'join'}
    rightclick.turn_off(reg, 'join')
    assert reg.values == before
    rightclick.turn_off(reg)
    assert reg.values == {}


@using('trim', 'convert')
@pytest.mark.parametrize('on', [('trim',), ('queue', 'trim', 'convert')])
def test_after_a_move_the_same_call_puts_all_of_them_right(reg, monkeypatch, on):
    """What the app does after it has moved itself: it asks ``state()``, looks at the commands behind ``keys()``, and calls ``turn_on(label)``."""
    assert rightclick.state(reg) == 'off'
    switch_on(reg, *on)
    moved(monkeypatch)
    assert rightclick.state(reg) == 'moved' and rightclick.states(reg)['trim'] == 'moved'
    assert not rightclick.keep_up(registry=reg)                     # by itself it leaves them to the app in the other folder
    commands = {reg.get(rf'{key}\command', '') for key in rightclick.keys()} - {None}
    assert len(commands) == len(on) and all(command.startswith(f'"{PROGRAM}"') for command in commands)
    rightclick.turn_on(texts.RIGHT_CLICK_LABEL, reg)
    assert [key for key, one in rightclick.states(reg).items() if one == 'on'] == list(dict.fromkeys(e.id for e in rightclick.entries() if e.id in on))
    assert rightclick.state(reg) == 'on' and not [data for data in reg.values.values() if f'"{PROGRAM}"' in data]


@windows
@pytest.mark.parametrize('together', [True, False])
def test_the_apps_own_move_takes_every_entry_along(reg, isolated_settings, monkeypatch, fake_run_registry, together):
    """app/moving/entries.py, as it runs in the new copy: all entries that led to the old place, in the submenu or not."""
    from app.moving import entries as follows
    isolated_settings.set(rightclick.GROUP, together)
    on = [entry.id for entry in rightclick.entries()][1:]               # all but "Add to queue"
    switch_on(fake_run_registry, *on)
    moved(monkeypatch)
    assert follows.follow(str(PROGRAM)) == ['right click']
    assert [key for key, state in rightclick.states().items() if state == 'on'] == on and rightclick.state() == 'on'
    assert not [data for data in fake_run_registry.values.values() if f'"{PROGRAM}"' in data]
    assert ('Video Multitool' in menu_on(fake_run_registry, of('.mp4'))) == together
    assert follows.follow(str(PROGRAM)) == []


def test_a_command_that_is_missing_counts_as_wrong_and_is_put_right(reg):
    switch_on(reg, *[spec.id for spec in PAGES][:3])
    key = next(key for key, name in reg.values if key.endswith('\\command'))
    del reg.values[key, '']
    assert rightclick.state(reg) == 'moved'
    rightclick.write_again(reg)
    assert rightclick.state(reg) == 'on'


@pytest.mark.gui
def test_a_changed_language_changes_the_words_and_nothing_is_switched_on(reg, in_language):
    in_spanish = in_language == language.SPANISH
    assert not rightclick.keep_up(registry=reg) and reg.values == {}            # off stays off
    switch_on(reg, 'queue', *[spec.id for spec in PAGES])
    words = set(menu_on(reg, of('.mp4'))['Video Multitool'])
    assert ('Agregar a la cola' in words) == in_spanish and ('Add to queue' in words) != in_spanish
    before, keys = dict(reg.values), set(reg.values)
    assert not rightclick.keep_up(registry=reg) and reg.values == before
    for (key, name) in keys:
        if name == '' and not key.endswith('\\command'):
            reg.values[key, name] = 'in another language'
    assert rightclick.keep_up(registry=reg) and reg.values == before


def test_lines_on_their_own_follow_the_language_too(reg):
    rightclick.turn_on('Add it', reg)
    assert not rightclick.keep_up('Add it', reg) and rightclick.keep_up('Agregar', reg)
    assert reg.get(rightclick.keys()[0], '') == 'Agregar'


@pytest.mark.gui
def test_no_two_lines_read_alike_in_either_language(in_language):
    entries = rightclick.entries()
    assert len({entry.line for entry in entries}) == len({entry.name for entry in entries}) == len(entries)
    assert all('Video Multitool' in entry.line and '&' not in entry.line and len(entry.line) <= 60 for entry in entries)


# ---------- the row in Settings ----------

@pytest.fixture
def row(qtbot, app_look, reg, monkeypatch, fake_run_registry):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show_tool('settings')
    return window.settings_page.computer.right_click_row


def shown(row):
    row.window().settings_page.computer.shown()


@windows
@pytest.mark.gui
@using('trim', 'convert')
def test_the_row_says_how_many_are_on_and_opens_to_a_switch_for_each(row, fake_run_registry, isolated_settings):
    assert not row.is_open() and row.summary.text() == texts.RIGHT_CLICK_OFF and rightclick.state() == 'off'       # off until somebody asks
    assert list(row.switches) == [entry.id for entry in rightclick.entries()] and not row.group.isChecked()
    assert row.switches['queue'].accessibleName() == 'Add to queue' and row.switches['trim'].accessibleName() == 'Trim with Video Multitool'
    assert row.switches['trim'].toolTip() == 'On videos' and row.switches['convert'].toolTip() == 'On videos, and on folders'
    for number, key in enumerate(('queue', 'trim', 'convert'), 1):
        row.switches[key].click()
        assert row.summary.text() == f'{number} on' and rightclick.states()[key] == 'on'
        assert row.group.isChecked() == (number == 3)               # by itself, as long as nobody chose
    assert texts.NOW_RIGHT_CLICK in row.window().settings_page.computer.now()[0].lower()
    assert list(menu_on(fake_run_registry, of('.mp4'))) == ['Video Multitool']
    row.group.click()
    assert isolated_settings.get(rightclick.GROUP) is False and len(menu_on(fake_run_registry, of('.mp4'))) == 3
    for key in ('queue', 'trim', 'convert'):
        row.switches[key].click()
    assert fake_run_registry.values == {} and row.summary.text() == texts.RIGHT_CLICK_OFF


@windows
@pytest.mark.gui
def test_all_on_all_off_and_one_alone_in_a_submenu(row, fake_run_registry, isolated_settings):
    row.window().settings_page.overview.open('computer')
    assert row.all_on.isHidden() and row.all_off.isHidden()                         # only in the open row
    row.toggle()
    assert not row.all_on.isHidden() and row.all_on.isEnabled() and not row.all_off.isEnabled()
    row.all_on.click()
    assert len(row.on()) == len(row.switches) and set(rightclick.states().values()) == {'on'} and not row.all_on.isEnabled()
    row.all_off.click()
    assert fake_run_registry.values == {} and row.on() == [] and not row.all_off.isEnabled()
    row.switches['queue'].click()
    row.group.click()                                                               # one, and yet in the submenu
    assert row.group.isChecked() and menu_on(fake_run_registry, of('.mp4')) == {'Video Multitool': {'Add to queue': rightclick.this_command()}}
    row.all_on.click()
    row.group.click()                                                               # all, and yet each on its own
    assert not row.group.isChecked() and len(menu_on(fake_run_registry, of('.mp4'))) > 5
    row.toggle()
    assert row.all_on.isHidden() and row.all_off.isHidden()


@windows
@pytest.mark.gui
def test_the_switches_stand_in_the_order_of_the_tabs(row, monkeypatch):
    standard = rightclick.order
    monkeypatch.setattr(rightclick, 'order', lambda specs: standard(specs)[::-1])
    before = list(row.switches)
    shown(row)
    assert list(row.switches) == ['queue', *before[:0:-1]]
    seen = [row.body_layout.itemAt(at).widget().title.text() for at in range(row.body_layout.count())]
    assert seen == [switch.accessibleName() for switch in row.switches.values()] + [texts.RIGHT_CLICK_GROUP]


@windows
@pytest.mark.gui
def test_after_a_move_the_row_says_so_and_one_press_puts_them_right(row, monkeypatch):
    for key in row.switches:
        row.switches[key].click()
    assert row.again.isHidden() and row.note.isHidden()
    moved(monkeypatch)
    shown(row)
    assert row.note.text() == texts.RIGHT_CLICK_MOVED and not row.again.isHidden() and not row.note.isHidden()
    computer = row.window().settings_page.computer
    assert computer.now() == ('The right-click menu must be put right', 'warning') and len(row.on()) == len(row.switches)
    row.again.click()
    assert rightclick.state() == 'on' and row.again.isHidden() and not row.note.text() and len(row.on()) == len(row.switches)


@windows
@pytest.mark.gui
def test_what_windows_refuses_is_said_and_the_switch_shows_how_it_is(row, monkeypatch):
    def refuse(*_):
        raise OSError('Access is denied')
    monkeypatch.setattr(FakeRegistry, 'set', refuse)
    row.switches['queue'].click()
    assert not row.switches['queue'].isChecked() and 'Access is denied' in row.note.text() and row.note.property('role') == 'error'
    monkeypatch.undo()


@windows
@pytest.mark.gui
def test_the_line_about_windows_11_is_there_only_on_windows_11(qtbot, reg, isolated_settings, monkeypatch):
    from app.settings.computer.right_click import RightClickRow
    for eleven in (True, False):
        monkeypatch.setattr(rightclick, 'under_more_options', lambda eleven=eleven: eleven)
        row = RightClickRow(isolated_settings, lambda: None, True)
        qtbot.addWidget(row)
        assert (texts.RIGHT_CLICK_MORE in [note.text() for note in row.note_labels]) == eleven


@windows
@pytest.mark.gui
@pytest.mark.parametrize('code', list(language.LANGUAGES))
def test_the_search_finds_every_line_in_both_languages(qtbot, app_look, reg, code):
    language.use(code)
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.settings_page.advanced.check_programs = lambda **_: None
    window.show_tool('settings')
    view, row = window.settings_page.overview, window.settings_page.computer.right_click_row
    names = [getattr(module, name) for module in (texts, language.translation(texts.__name__))
             for name in ('RIGHT_CLICK_LABEL', 'RIGHT_CLICK_QUEUE', 'RIGHT_CLICK_GROUP')]
    names += [language.english(texts.__name__)['RIGHT_CLICK_LABEL']]
    for spec in PAGES:
        names += [language.english(f'tools.{spec.id}.texts')['EXPLORER'], language.translation(f'tools.{spec.id}.texts').EXPLORER]
    for asked in names:
        view.box.setText(asked)
        assert row.isVisible(), asked
