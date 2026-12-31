"""Explorer's right-click menu: "Add to Video Multitool's queue" on the video and sound files the Player takes, and on folders. One
verb of this app's own under each of those, in the user's part of the registry only; switching off deletes those keys and nothing else.
Explorer starts the app once for every chosen file, with ``--queue``. Windows only. No Qt here; the registry is passed in (tests use a
fake one, ``default_registry`` is replaced in conftest.py)."""
from __future__ import annotations

from core import identity, media

from . import launch
from .fileassoc import CLASSES, Value, WindowsRegistry, notify_shell, windows_paths

VERB = f'{identity.APP_ID}.Queue'
FLAG = '--queue'                    # run.pyw's argument for "only add this to the Player's queue"


def default_registry():
    return WindowsRegistry()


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


def turn_off(registry=None) -> None:
    registry = registry or default_registry()
    for key in keys():
        registry.delete_tree(key)
    if registry.__class__ is WindowsRegistry:
        notify_shell()
