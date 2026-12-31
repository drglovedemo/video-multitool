"""The keys that steer the player: the same on the page, in the full screen and in the small window."""
from __future__ import annotations

from core import page_texts
from core.widgets import add_shortcut

from . import logic, texts

PAGE, FULL, SMALL = 'page', 'full', 'small'


def rows_of(session, keys_of: str, slots: dict) -> list[tuple]:
    """(key, what it calls, what that is called, the name of its button) of each. ``slots``: what the page or the window does itself."""
    rows = [
        ('Space', session.toggle, texts.PLAY, 'play'),
        ('Left', lambda: session.hop(-logic.SKIP), texts.KEY_BACK.format(count=logic.SKIP), ''),
        ('Right', lambda: session.hop(logic.SKIP), texts.KEY_ON.format(count=logic.SKIP), ''),
        ('Shift+Left', lambda: session.hop(-logic.LEAP), texts.KEY_BACK.format(count=logic.LEAP), ''),
        ('Shift+Right', lambda: session.hop(logic.LEAP), texts.KEY_ON.format(count=logic.LEAP), ''),
        (',', lambda: session.step(-1), texts.KEY_FRAME_BACK, ''),
        ('.', lambda: session.step(1), texts.KEY_FRAME_ON, ''),
        ('Ctrl+Left', lambda: session.hop_file(-1), texts.PREVIOUS, 'before'),
        ('Ctrl+Right', lambda: session.hop_file(1), texts.NEXT, 'next'),
        ('Up', lambda: session.louder(1), texts.KEY_LOUDER, ''),
        ('Down', lambda: session.louder(-1), texts.KEY_QUIETER, ''),
        ('M', session.toggle_sound, page_texts.MUTE, 'speaker'),
        (']', lambda: session.faster(1), texts.KEY_FASTER, ''),
        ('[', lambda: session.faster(-1), texts.KEY_SLOWER, ''),
        ('S', lambda: session.next_track('subtitles'), texts.KEY_SUBTITLES, ''),
        ('A', lambda: session.next_track('audio'), texts.KEY_SOUND, ''),
        ('Home', lambda: session.hop_to(0.0), texts.KEY_START, ''),
        ('End', session.hop_to_end, texts.KEY_END, ''),
        *((str(tenth), lambda tenth=tenth: session.hop_to(tenth / 10), texts.KEY_PART, '') for tenth in range(10)),
        ('PgUp', lambda: session.go_chapter(-1), texts.KEY_CHAPTER_BACK, ''),
        ('PgDown', lambda: session.go_chapter(1), texts.KEY_CHAPTER_ON, ''),
        ('Ctrl+C', session.copy_picture, texts.COPY_PICTURE, ''),
    ]
    if keys_of == PAGE:
        rows += [(keys, slots[name], what, name) for keys, name, what in (
            ('F', 'full', texts.FULL_SCREEN), ('I', 'small', texts.SMALL_WINDOW), ('E', 'equalizer', texts.EQUALIZER),
            ('Delete', 'remove', texts.REMOVE), ('Ctrl+O', 'choose', texts.CHOOSE_TITLE), ('Ctrl+F', 'find', texts.FIND),
            ('Ctrl+L', 'locate', texts.LOCATE), ('Ctrl+I', 'info', texts.FILE_INFO))]
        rows += [('Ctrl+Z', session.undo, texts.UNDO, ''), ('Ctrl+Y', lambda: session.undo(1), texts.REDO, ''),
                 ('Ctrl+Shift+Z', lambda: session.undo(1), texts.REDO, '')]
    else:
        what = texts.LEAVE_FULL_SCREEN if keys_of == FULL else texts.LEAVE_SMALL
        rows += [(keys, slots['leave'], what, '') for keys in ('Esc', 'F' if keys_of == FULL else 'I')]
    return rows


def add(widget, session, *, keys_of: str, shown_on=None, **slots) -> dict:
    """``shown_on``: name of a key's action -> the button that gets the key in its tooltip. Gives back key -> shortcut."""
    on = shown_on or {}
    return {keys: add_shortcut(widget, keys, slot, shown_on=on.get(button), what=what)
            for keys, slot, what, button in rows_of(session, keys_of, slots)}


def elsewhere(session) -> list[tuple[str, str]]:
    """(key, what it does) in the full screen and the small window, for the list of all keys (F1): both are only there while they are open."""
    both = [rows_of(session, window, {'leave': None}) for window in (FULL, SMALL)]
    return list(dict.fromkeys((keys, what) for rows in both for keys, _slot, what, _button in rows))
