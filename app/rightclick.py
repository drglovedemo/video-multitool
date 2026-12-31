"""Explorer's right-click menu: "Add to Video Multitool's queue" on the video and sound files the Player takes, and on folders. One
verb of this app's own under each of those, in the user's part of the registry only; switching off deletes those keys and nothing else.
Explorer starts the app once for every chosen file, with ``--queue``. Windows only. No Qt here; the registry is passed in (tests use a
fake one, ``default_registry`` is replaced in conftest.py)."""
from __future__ import annotations

import threading

from core import applog, identity, media, system

from . import fileassoc, launch
from .fileassoc import CLASSES, Value, WindowsRegistry, notify_shell, windows_paths
from .handover import QUEUE

VERB = f'{identity.APP_ID}.Queue'
FLAG = QUEUE                    # run.pyw's argument for "only add this to the Player's queue"


def default_registry():
    return fileassoc.default_registry()


def keys() -> list[str]:
    """This app's keys: one for each kind of file, one for folders."""
    types = sorted(media.VIDEO | media.AUDIO)
    return [rf'{CLASSES}SystemFileAssociations\{extension}\shell\{VERB}' for extension in types] + [rf'{CLASSES}Directory\shell\{VERB}']


def this_command() -> str:
    return launch.command_line(*launch.program(), FLAG, '"%1"')


def state(registry=None) -> str:
    """'off', 'on', or 'moved' (set up for the app where it was before: switching it on again puts that right)."""
    registry = registry or default_registry()
    found = {registry.get(rf'{key}\command', '') for key in keys()} - {None}
    if not found:
        return 'off'
    return 'on' if found == {this_command()} else 'moved'


def turn_on(label: str, registry=None, icon=None) -> None:
    """``label``: the menu's line, in the app's language. ``MultiSelectModel``: Explorer offers it for up to 100 chosen files."""
    registry = registry or default_registry()
    icon = icon or windows_paths()[2]
    command = this_command()
    for key in keys():
        for value in (Value(key, '', label), Value(key, 'Icon', str(icon)), Value(key, 'MultiSelectModel', 'Player'),
                      Value(rf'{key}\command', '', command)):
            registry.set(value)
    if registry.__class__ is WindowsRegistry:
        notify_shell()


def keep_up(label: str, registry=None) -> bool:
    """The app speaks another language since: the menu's line follows. Returns whether it was written again."""
    registry = registry or default_registry()
    if state(registry) != 'on' or {registry.get(key, '') for key in keys()} == {label}:
        return False
    turn_on(label, registry)
    return True


def keep_up_in_background():
    """A moment after the start (``app.main``): the window does not wait for it."""
    if not system.IS_WINDOWS:
        return
    from .settings.computer import texts

    def work():
        try:
            keep_up(texts.RIGHT_CLICK_LABEL)
        except OSError as error:
            applog.write(f'The line in Explorer could not follow the language: {error}')
    threading.Thread(target=work, name='right-click-words', daemon=True).start()


def turn_off(registry=None) -> None:
    registry = registry or default_registry()
    for key in keys():
        registry.delete_tree(key)
    if registry.__class__ is WindowsRegistry:
        notify_shell()
