"""Explorer's right-click menu: "Add to queue" on the video and sound files the Player takes and on folders, and a line for each page
("Trim with Video Multitool") on the kinds of files that page takes. Each is switched on by itself; switching off deletes this app's own
keys and nothing else. In the user's part of the registry only. Windows only. No Qt here; the registry is passed in (tests use a fake one,
``default_registry`` is replaced in conftest.py).

A page says in its ``ToolSpec`` what it takes (``accepts``, ``folders``) and how its line reads (``explorer``): no list is kept here.

What is written, below ``SystemFileAssociations\\.mp4\\shell`` and so on, and below ``Directory\\shell`` (Microsoft: "Creating Shortcut Menu
Handlers", "How to: Employ the Verb Selection Model"):

    VideoMultitool.Queue, VideoMultitool.To.trim ...            a line of its own: its words, Icon, MultiSelectModel, command
    VideoMultitool.Menu                                         one line "Video Multitool" with all of them in it (``grouped``)
        shell\\01.queue, 03.trim ...                             Explorer shows them in the order of these names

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

from . import launch, registry as pages
from .fileassoc import CLASSES, Value, WindowsRegistry, notify_shell, windows_paths
from .handover import QUEUE, TO

VERB = f'{identity.APP_ID}.Queue'
MENU = f'{identity.APP_ID}.Menu'
INSIDE = 'shell'
HOLDS = 'Entries'               # a value of this app's own beside the menu's: the keys in it
FLAG = QUEUE                    # run.pyw's argument for "only add this to the Player's queue"
QUEUE_ID = 'queue'
GROUP = 'right_click_group'     # settings.json: False: each line stands on its own, however many there are
ALONE = 2                       # so many lines stand on their own in any case
_writing = threading.RLock()    # Settings, setup and the look after the start each have their own thread


@dataclass(frozen=True)
class Entry:
    id: str                     # the page's, or ``QUEUE_ID``
    name: str                   # in the menu "Video Multitool"
    line: str                   # on its own
    kinds: tuple[str, ...]
    folders: bool

    @property
    def verb(self) -> str:
        return VERB if self.id == QUEUE_ID else f'{identity.APP_ID}.To.{self.id}'

    def places(self) -> list[str]:
        return _places(self.kinds, self.folders)


def _places(kinds=KINDS, folders: bool = True) -> list[str]:
    return ([rf'{CLASSES}SystemFileAssociations\{extension}\shell' for extension in sorted(media.suffixes_of(kinds))]
            + ([rf'{CLASSES}Directory\shell'] if folders else []))


def default_registry():
    return WindowsRegistry()


def entries(label: str | None = None) -> list[Entry]:
    """Everything that can be switched on: the queue, then the pages that take files, as they stand in the bar at the top and in Extras.
    ``label``: the queue's line, when it is to be in another language than the app's (setup)."""
    from .settings.computer import texts
    found = [Entry(QUEUE_ID, texts.RIGHT_CLICK_QUEUE, label or texts.RIGHT_CLICK_LABEL, ('video', 'audio'), True)]
    specs = [loaded.spec for loaded in pages.discover() if loaded.spec is not None and loaded.spec.accepts]
    return found + [Entry(spec.id, spec.title, spec.explorer or f'{spec.title} · {identity.APP_NAME}', spec.accepts, spec.folders)
                    for spec in sorted(specs, key=lambda spec: (spec.section == EXTRAS, spec.order))]


def _inside(offered) -> dict[str, str]:
    """An entry's id -> its key in the menu: two figures first, because Explorer goes by the names."""
    return {entry.id: f'{number:02}.{entry.id}' for number, entry in enumerate(offered, 1)}


def keys() -> list[str]:
    """Every key of this app's that can hold a command (in its ``command``): the lines on their own, the queue's first, then those in the menu."""
    offered = entries()
    names = _inside(offered)
    return ([rf'{place}\{entry.verb}' for entry in offered for place in entry.places()]
            + [rf'{place}\{MENU}\{INSIDE}\{names[entry.id]}' for entry in offered for place in entry.places()])


def this_command(entry: str = QUEUE_ID) -> str:
    asked = (FLAG,) if entry == QUEUE_ID else (TO, entry)
    return launch.command_line(*launch.program(), *asked, '"%1"')


def grouped(count: int) -> bool:
    """Do so many lines stand together in one menu?"""
    return count > ALONE and settings.current().get(GROUP) is not False


def _found(registry, offered) -> dict[str, set[str]]:
    """What is switched on: an entry's id -> the commands written for it ('' for one that is missing)."""
    found: dict[str, set[str]] = {}
    for entry in offered:
        for place in entry.places():
            command = registry.get(rf'{place}\{entry.verb}\command', '')
            if command is not None:
                found.setdefault(entry.id, set()).add(command)
    for place in _places():
        for name in (registry.get(rf'{place}\{MENU}', HOLDS) or '').split():
            command = registry.get(rf'{place}\{MENU}\{INSIDE}\{name}\command', '')
            found.setdefault(name.partition('.')[2], set()).add(command or '')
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
                line(rf'{place}\{entry.verb}', entry.line, this_command(entry.id))
        return values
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
    lines = [rf'{place}\{entry.verb}' for entry in offered for place in entry.places()]
    menus = [rf'{place}\{MENU}' for place in _places()]
    if not values:
        return lines + menus                            # whatever is left of them
    gone = [key for key in lines if (key, '') not in wanted and registry.get(rf'{key}\command', '') is not None]
    for menu in menus:
        held = registry.get(menu, HOLDS)
        if held is None:
            continue
        holds = wanted.get((menu, HOLDS), '').split()
        gone += [rf'{menu}\{INSIDE}\{name}' for name in held.split() if name not in holds] if holds else [menu]
    return gone


def _changes(registry, on, label, icon) -> tuple[list[str], list[Value]]:
    """What has to go and what has to be written so that exactly these entries are on, all of them for this copy of the app."""
    offered = entries(label)
    chosen = [entry for entry in offered if entry.id in on]
    values = _values(chosen, _inside(offered), icon or windows_paths()[2]) if chosen else []
    return _stale(registry, offered, values), [value for value in values if registry.get(value.key, value.name) != value.data]


def _write(registry, on, label=None, icon=None) -> bool:
    """Returns whether anything had to change."""
    stale, values = _changes(registry, on, label, icon)
    for key in stale:
        registry.delete_tree(key)
    for value in values:
        registry.set(value)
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
    """The app speaks another language since, or a page takes other files than before: what stands in the menu follows. Nothing is switched on,
    and nothing touched that belongs to a copy of the app in another folder. Returns whether it was written again."""
    registry = registry or default_registry()
    with _writing:
        found = _found(registry, entries())
        if not found or any(commands != {this_command(entry)} for entry, commands in found.items()):
            return False
        return _write(registry, set(found), label)


def keep_up_in_background():
    """A moment after the start (``app.main``): the window does not wait for it."""
    if not system.IS_WINDOWS:
        return

    def work():
        try:
            keep_up()
        except OSError as error:
            applog.write(f'The lines in Explorer could not follow: {error}')
    threading.Thread(target=work, name='right-click-words', daemon=True).start()


def under_more_options() -> bool:
    """Windows 11: the first menu has none of these lines."""
    return system.IS_WINDOWS and sys.getwindowsversion().build >= 22000
