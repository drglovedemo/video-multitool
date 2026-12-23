"""The keys that steer the player: the same on the page, in the full screen and in the small window."""
from __future__ import annotations

from core.widgets import add_shortcut

from . import logic, texts

PAGE, FULL, SMALL = 'page', 'full', 'small'


def add(widget, session, *, keys_of: str, leave=None, full=None, small=None, equalizer=None, remove=None, shown_on=None):
    """``shown_on``: name of a key's action -> the button that gets the key in its tooltip."""
    on = shown_on or {}
    rows = [
        ('Space', session.toggle, texts.PLAY, 'play'),
        ('Left', lambda: session.skip(-logic.SKIP), texts.KEY_BACK.format(count=logic.SKIP), ''),
        ('Right', lambda: session.skip(logic.SKIP), texts.KEY_ON.format(count=logic.SKIP), ''),
        ('Shift+Left', lambda: session.skip(-logic.LEAP), texts.KEY_BACK.format(count=logic.LEAP), ''),
        ('Shift+Right', lambda: session.skip(logic.LEAP), texts.KEY_ON.format(count=logic.LEAP), ''),
        (',', lambda: session.step(-1), texts.KEY_FRAME_BACK, ''),
        ('.', lambda: session.step(1), texts.KEY_FRAME_ON, ''),
        ('Ctrl+Left', lambda: session.go(-1), texts.PREVIOUS, 'before'),
        ('Ctrl+Right', lambda: session.go(1), texts.NEXT, 'next'),
        ('Up', lambda: session.set_volume(session.volume + logic.LOUDER), texts.KEY_LOUDER, ''),
        ('Down', lambda: session.set_volume(session.volume - logic.LOUDER), texts.KEY_QUIETER, ''),
        ('M', lambda: session.set_muted(not session.muted), texts.MUTE, 'speaker'),
        (']', lambda: session.change_speed(1), texts.KEY_FASTER, ''),
        ('[', lambda: session.change_speed(-1), texts.KEY_SLOWER, ''),
        ('S', lambda: session.next_track('subtitles'), texts.KEY_SUBTITLES, ''),
        ('A', lambda: session.next_track('audio'), texts.KEY_SOUND, ''),
    ]
    if keys_of == PAGE:
        rows += [('F', full, texts.FULL_SCREEN, 'full'), ('I', small, texts.SMALL_WINDOW, 'small'),
                 ('E', equalizer, texts.EQUALIZER, 'equalizer'), ('Delete', remove, texts.REMOVE, '')]
    else:
        rows += [('Esc', leave, texts.KEY_LEAVE, ''),
                 ('F' if keys_of == FULL else 'I', leave, texts.KEY_LEAVE, '')]
    for keys, slot, what, button in rows:
        add_shortcut(widget, keys, slot, shown_on=on.get(button), what=what)
