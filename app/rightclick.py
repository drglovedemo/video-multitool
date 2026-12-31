"""Explorer's right-click menu: "Add to queue" on the video and sound files the Player takes and on folders, and a line for each page
("Trim with Video Multitool") on the kinds of files that page takes. Each is switched on by itself; switching off deletes this app's own
keys and nothing else. In the user's part of the registry only. Windows only. No Qt here; the registry is passed in (tests use a fake one,
``default_registry`` is replaced in conftest.py).

A page says in its ``ToolSpec`` what it takes (``accepts``, ``folders``) and how its line reads (``explorer``): no list is kept here.

What is written, below ``SystemFileAssociations\\.mp4\\shell`` and so on, and below ``Directory\\shell`` (Microsoft: "Creating Shortcut Menu
Handlers", "How to: Employ the Verb Selection Model"):

    VideoMultitool.Queue, VideoMultitool.To.03.trim ...         a line of its own: its words, Icon, MultiSelectModel, command
    VideoMultitool.Menu                                         one line "Video Multitool" with all of them in it (``grouped``)
        shell\\01.queue, 03.trim ...

Explorer shows them in the order of these names, so the figures are the place of the page (``order``). They change when the pages change
places: what is written now stands in ``Entries``, a value of the app's own, in each menu and (for the pages' own lines) in ``RECORD``.

The menu's value ``ExtendedSubCommandsKey`` names the menu's own key, as Windows' own menus of this kind do. The subkey of that name in
Microsoft's example, tried on Windows 11 without the value, gave a line that opened to nothing.

Explorer starts the app once for every chosen file, 100 at most (``MultiSelectModel`` Player): ``--queue "file"`` or ``--to trim "file"``.
Windows 11 shows all of this under "Show more options": its first menu is for apps with a package identity only."""
from __future__ import annotations

import sys
import threading
from dataclasses import dataclass

from core import applog, identity, media, settings, system
from core.toolkit import EXTRAS, KINDS

from . import fileassoc, launch, pageorder, registry as pages
from .fileassoc import CLASSES, Value, WindowsRegistry, notify_shell, windows_paths
from .handover import QUEUE, TO

VERB = f'{identity.APP_ID}.Queue'
MENU = f'{identity.APP_ID}.Menu'
INSIDE = 'shell'
HOLDS = 'Entries'               # a value of this app's own: the names, "01.queue 03.trim", in a menu or in RECORD
GOING = 'Going'                 # in RECORD, while lines are taken away: whose. A switch-off that is cut short is finished, not undone
RECORD = rf'{CLASSES}{identity.APP_ID}.RightClick'       # which pages have a line of their own; not there when none has
FLAG = QUEUE                    # run.pyw's argument for "only add this to the Player's queue"
QUEUE_ID = 'queue'
GROUP = 'right_click_group'     # settings.json: True: all in one menu, also a single one; False: each on its own; nobody chose: more than ALONE
ALONE = 2
ORDER = settings.TAB_ORDER      # settings.json: the person's own order of the pages; when it changes, the menu follows (``follow``)
_writing = threading.RLock()    # Settings, setup and the look after the start each have their own thread


@dataclass(frozen=True)
class Entry:
    id: str                     # the page's, or ``QUEUE_ID``
    name: str                   # in the menu "Video Multitool"
    line: str                   # on its own
    kinds: tuple[str, ...]
    folders: bool

    def places(self) -> list[str]:
        return _places(self.kinds, self.folders)


def _places(kinds=KINDS, folders: bool = True) -> list[str]:
    return ([rf'{CLASSES}SystemFileAssociations\{extension}\shell' for extension in sorted(media.suffixes_of(kinds))]
            + ([rf'{CLASSES}Directory\shell'] if folders else []))


def default_registry():
    return fileassoc.default_registry()


def order(specs) -> list[str]:
    """The pages' ids as they stand in the app: those in the bar, in the person's own order, then those under Extras. The one place that decides it."""
    standard = sorted(specs, key=lambda spec: spec.order)
    now = pageorder.from_saved([pageorder.Place(spec.id, spec.section != EXTRAS) for spec in standard], settings.current().get(ORDER))
    return [*now.bar, *now.extras]


def entries(label: str | None = None) -> list[Entry]:
    """Everything that can be switched on: the queue, then the pages that take files, in the order of the app's tabs.
    ``label``: the queue's line, when it is to be in another language than the app's (setup)."""
    from .settings.computer import texts
    found = [Entry(QUEUE_ID, texts.RIGHT_CLICK_QUEUE, label or texts.RIGHT_CLICK_LABEL, ('video', 'audio'), True)]
    specs = {loaded.spec.id: loaded.spec for loaded in pages.discover() if loaded.spec is not None}
    return found + [Entry(spec.id, spec.title, spec.explorer or f'{spec.title} · {identity.APP_NAME}', spec.accepts, spec.folders)
                    for spec in map(specs.get, order(specs.values())) if spec.accepts]


def _names(offered) -> dict[str, str]:
    """An entry's id -> its name in the registry: its place first."""
    return {entry.id: f'{number:02}.{entry.id}' for number, entry in enumerate(offered, 1)}


def _id(name: str) -> str:
    return name.partition('.')[2]


def _alone(name: str) -> str:
    """The key of a line of its own. The queue's is the one of earlier versions, and comes before all others by its name."""
    return VERB if _id(name) == QUEUE_ID else f'{identity.APP_ID}.To.{name}'


def _recorded(registry) -> list[str]:
    return (registry.get(RECORD, HOLDS) or '').split()


def keys(registry=None) -> list[str]:
    """Every key of this app's that can hold a command (in its ``command``): the lines on their own, the queue's first, then those in a menu."""
    registry, offered = registry or default_registry(), entries()
    names = _names(offered)
    found = [rf'{place}\{_alone(names[entry.id])}' for entry in offered for place in entry.places()]
    found += [rf'{place}\{_alone(name)}' for name in _recorded(registry) for place in _places()]
    found += [rf'{place}\{MENU}\{INSIDE}\{names[entry.id]}' for entry in offered for place in entry.places()]
    found += [rf'{place}\{MENU}\{INSIDE}\{name}' for place in _places() for name in (registry.get(rf'{place}\{MENU}', HOLDS) or '').split()]
    return list(dict.fromkeys(found))


def this_command(entry: str = QUEUE_ID) -> str:
    asked = (FLAG,) if entry == QUEUE_ID else (TO, entry)
    return launch.command_line(*launch.program(), *asked, '"%1"')


def grouped(count: int) -> bool:
    """Do so many lines stand together in one menu? As it was chosen, else only when there would be many."""
    chosen = settings.current().get(GROUP)
    return chosen if isinstance(chosen, bool) else count > ALONE


def _found(registry, offered) -> dict[str, set[str]]:
    """What is switched on: an entry's id -> the commands written for it ('' for one that is missing)."""
    going = _going(registry)
    return {entry: commands for entry, commands in _written(registry, offered).items() if entry not in going}


def _going(registry) -> set[str]:
    return set((registry.get(RECORD, GOING) or '').split())


def _written(registry, offered) -> dict[str, set[str]]:
    """The same, with those that are just being switched off."""
    found: dict[str, set[str]] = {}
    for name in (_names(offered)[QUEUE_ID], *_recorded(registry)):
        for place in _places():
            command = registry.get(rf'{place}\{_alone(name)}\command', '')
            if command is not None:
                found.setdefault(_id(name), set()).add(command)
    for place in _places():
        for name in (registry.get(rf'{place}\{MENU}', HOLDS) or '').split():
            command = registry.get(rf'{place}\{MENU}\{INSIDE}\{name}\command', '')
            found.setdefault(_id(name), set()).add(command or '')
    return found


def states(registry=None) -> dict[str, str]:
    """Of each entry: 'off', 'on', or 'moved' (set up for the app where it was before; ``write_again`` puts that right)."""
    offered = entries()
    found = _found(registry or default_registry(), offered)
    return {entry.id: 'off' if entry.id not in found else 'on' if found[entry.id] == {this_command(entry.id)} else 'moved' for entry in offered}


def state(registry=None, entry: str | None = None) -> str:
    """The same for one entry, or for all of them together: 'moved' as soon as one of those that are on is."""
    found = states(registry)
    return found[entry] if entry else next((one for one in ('moved', 'on') if one in found.values()), 'off')


def _values(chosen, names, icon) -> list[Value]:
    """All that stands in the registry while these entries are on."""
    values, icon = [], str(icon)

    def line(key, words, command):
        values.extend((Value(key, '', words.replace('&', '&&')),            # one alone marks a letter in a menu
                       Value(key, 'Icon', icon), Value(key, 'MultiSelectModel', 'Player'), Value(rf'{key}\command', '', command)))
    if not grouped(len(chosen)):
        for entry in chosen:
            for place in entry.places():
                line(rf'{place}\{_alone(names[entry.id])}', entry.line, this_command(entry.id))
        own = [names[entry.id] for entry in chosen if entry.id != QUEUE_ID]
        return values + ([Value(RECORD, HOLDS, ' '.join(own))] if own else [])
    inside: dict[str, list[Entry]] = {}
    for entry in chosen:
        for place in entry.places():
            inside.setdefault(place, []).append(entry)
    for place, there in inside.items():
        menu = rf'{place}\{MENU}'
        for entry in there:
            line(rf'{menu}\{INSIDE}\{names[entry.id]}', entry.name, this_command(entry.id))
        values += [Value(menu, 'MUIVerb', identity.APP_NAME), Value(menu, 'ExtendedSubCommandsKey', menu.removeprefix(CLASSES)),
                   Value(menu, 'Icon', icon), Value(menu, 'MultiSelectModel', 'Player'), Value(menu, HOLDS, ' '.join(names[entry.id] for entry in there))]
    return values


def _stale(registry, offered, values) -> list[str]:
    """This app's keys that are no part of ``values``: lines that go, menus, and lines inside a menu that stays."""
    wanted = {(value.key, value.name): value.data for value in values}
    known, there = _names(offered), _recorded(registry)
    names = dict.fromkeys([known[QUEUE_ID], *there] if values else [*known.values(), *there])
    lines = [rf'{place}\{_alone(name)}' for name in names for place in _places()]
    menus = [rf'{place}\{MENU}' for place in _places()]
    if not values:
        return [*lines, *menus, RECORD]                 # whatever is left of them
    gone = [key for key in lines if (key, '') not in wanted and (registry.get(rf'{key}\command', '') is not None or registry.get(key, '') is not None)]
    for menu in menus:
        held = registry.get(menu, HOLDS)
        if held is None:
            continue
        holds = wanted.get((menu, HOLDS), '').split()
        gone += [rf'{menu}\{INSIDE}\{name}' for name in held.split() if name not in holds] if holds else [menu]
    return gone + ([RECORD] if (RECORD, HOLDS) not in wanted and _recorded(registry) else [])


def _changes(registry, on, label, icon) -> tuple[list[str], list[Value]]:
    """What has to go and what has to be written so that exactly these entries are on, all of them for this copy of the app. A page that could not be
    loaded this time keeps its lines as they are."""
    offered = entries(label)
    chosen = [entry for entry in offered if entry.id in on]
    values = _values(chosen, _names(offered), icon or windows_paths()[2]) if chosen else []
    broken = {loaded.name for loaded in pages.discover() if loaded.spec is None and loaded.error} & set(on)
    if broken:
        values = _with_broken(registry, values, broken)
    return _stale(registry, offered, values), [value for value in values if registry.get(value.key, value.name) != value.data]


def _with_broken(registry, values, broken: set[str]) -> list[Value]:
    """``values``, and with them what stands there for these pages."""
    listed = {(value.key, value.name): value for value in values}
    for key in (RECORD, *(rf'{place}\{MENU}' for place in _places())):
        kept = [name for name in (registry.get(key, HOLDS) or '').split() if _id(name) in broken]
        if not kept:
            continue
        there = listed.get((key, HOLDS))
        listed[key, HOLDS] = Value(key, HOLDS, ' '.join(dict.fromkeys([*(there.data.split() if there else []), *kept])))
        lines = [rf'{place}\{_alone(name)}' for name in kept for place in _places()] if key == RECORD else [rf'{key}\{INSIDE}\{name}' for name in kept]
        for line in lines:
            for where, name in ((line, ''), (line, 'Icon'), (line, 'MultiSelectModel'), (rf'{line}\command', '')):
                if (data := registry.get(where, name)) is not None:
                    data = this_command(_id(line.rpartition('\\')[2].removeprefix(f'{identity.APP_ID}.To.'))) if where != line else data      # (it may have moved)
                    listed.setdefault((where, name), Value(where, name, data))
        for name in ('MUIVerb', 'ExtendedSubCommandsKey', 'Icon', 'MultiSelectModel') if key != RECORD else ():
            if (data := registry.get(key, name)) is not None:
                listed.setdefault((key, name), Value(key, name, data))
    return list(listed.values())


def _write(registry, on, label=None, icon=None) -> bool:
    """Returns whether anything had to change. It can be cut short at any moment (the app is closed, the power goes): first the names of the old and
    the new lines are noted together, then the new ones are written, then the old ones go, and only then the names of the new ones stand alone. So
    nothing is left behind that nobody knows, and ``keep_up`` finishes it at the next start with everything that was on."""
    stale, values = _changes(registry, on, label, icon)
    going = set(_written(registry, entries())) - set(on)
    if going and going != _going(registry):
        registry.set(Value(RECORD, GOING, ' '.join(sorted(going))))
    elif not going and _going(registry):        # switched on again after all
        registry.delete_value(RECORD, GOING)
    if RECORD in stale:                         # last of all: it says what is going
        stale = [*(key for key in stale if key != RECORD), RECORD]
    names = [value for value in values if value.name == HOLDS]
    for value in names:
        before = (registry.get(value.key, HOLDS) or '').split()
        both = list(dict.fromkeys([*before, *value.data.split()]))
        if both != before:
            registry.set(Value(value.key, HOLDS, ' '.join(both)))
    for value in values:
        if value.name != HOLDS:
            registry.set(value)
    for key in stale:
        registry.delete_tree(key)
    for value in names:
        registry.set(value)
    if _going(registry):
        registry.delete_value(RECORD, GOING) if _recorded(registry) else registry.delete_tree(RECORD)
    for place in _places() if stale else ():            # what is left of a type nobody else has an entry for
        registry.delete_if_empty(place)
        registry.delete_if_empty(place.rpartition('\\')[0])
    if (stale or values) and registry.__class__ is WindowsRegistry:
        notify_shell()
    return bool(stale or values)


def turn_on(label: str | None = None, registry=None, icon=None, entry: str | None = None) -> None:
    """Switch ``entry`` on. Those that are on already are written again with it: for this copy of the app, in its language, in the menu or on
    their own. Without ``entry``: only that, or the queue when nothing is on. ``label``: see ``entries``."""
    registry = registry or default_registry()
    with _writing:
        on = set(_found(registry, entries()))
        _write(registry, on | {entry} if entry else on or {QUEUE_ID}, label, icon)


def turn_all_on(registry=None) -> None:
    registry = registry or default_registry()
    with _writing:
        _write(registry, {entry.id for entry in entries()})


def turn_off(registry=None, entry: str | None = None) -> None:
    """Switch ``entry`` off, or all of them."""
    registry = registry or default_registry()
    with _writing:
        _write(registry, set(_found(registry, entries())) - {entry} if entry else set())


def write_again(registry=None) -> None:
    """After a move, or when they are to stand together or no longer: what is on stays on."""
    registry = registry or default_registry()
    with _writing:
        _write(registry, set(_found(registry, entries())))


def keep_up(label: str | None = None, registry=None) -> bool:
    """The app speaks another language since, the pages stand in another order, or a page takes other files: the menu follows. Nothing is switched on,
    and nothing touched that belongs to a copy of the app in another folder. Returns whether it was written again."""
    registry = registry or default_registry()
    with _writing:
        found = _found(registry, entries())
        if not found and not _going(registry) or any(commands - {'', this_command(entry)} for entry, commands in found.items()):
            return False                                # ('' and GOING: a change that was cut short, which is finished here)
        return _write(registry, set(found), label)


def keep_up_in_background():
    """A moment after the start (``app.main``), and after a change of the order: the window does not wait for it."""
    if not system.IS_WINDOWS:
        return

    def work():
        try:
            keep_up()
        except OSError as error:
            applog.write(f'The lines in Explorer could not follow: {error}')
    threading.Thread(target=work, name='right-click-words').start()         # no daemon: the app ends when it is done, well under a second


def follow(saved) -> None:
    """From now on the menu goes with the order of the tabs. ``saved``: the app's settings."""
    saved.on_change(lambda key: keep_up_in_background() if key == ORDER else None)


def under_more_options() -> bool:
    """Windows 11: the first menu has none of these lines."""
    asked = getattr(sys, 'getwindowsversion', None)     # (tests pretend to be on Windows)
    return system.IS_WINDOWS and asked is not None and asked().build >= 22000
