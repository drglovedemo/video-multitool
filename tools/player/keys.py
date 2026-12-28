"""The keys that steer the player: the same on the page, in the full screen and in the small window."""
from __future__ import annotations

from core.widgets import add_shortcut

from . import logic, texts

PAGE, FULL, SMALL = 'page', 'full', 'small'


def add(widget, session, *, keys_of: str, leave=None, full=None, small=None, equalizer=None, remove=None, shown_on=None, choose=None, find=None):
    """``shown_on``: name of a key's action -> the button that gets the key in its tooltip."""
    on = shown_on or {}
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
        ('M', session.toggle_sound, texts.MUTE, 'speaker'),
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
        rows += [('F', full, texts.FULL_SCREEN, 'full'), ('I', small, texts.SMALL_WINDOW, 'small'),
                 ('E', equalizer, texts.EQUALIZER, 'equalizer'), ('Delete', remove, texts.REMOVE, ''),
                 ('Ctrl+O', choose, texts.CHOOSE_TITLE, ''), ('Ctrl+F', find, texts.FIND, ''),
                 ('Ctrl+Z', session.undo, texts.UNDO, ''), ('Ctrl+Y', lambda: session.undo(1), texts.REDO, ''),
                 ('Ctrl+Shift+Z', lambda: session.undo(1), texts.REDO, '')]
    else:
        rows += [('Esc', leave, texts.KEY_LEAVE, ''),
                 ('F' if keys_of == FULL else 'I', leave, texts.KEY_LEAVE, '')]
    for keys, slot, what, button in rows:
        add_shortcut(widget, keys, slot, shown_on=on.get(button), what=what)
