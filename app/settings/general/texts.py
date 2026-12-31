"""Texts of Settings, General. (Updates have theirs in ``app/update/texts.py``, what a new language says in ``app/texts.py``: setup shows
it too.) The WORDS are what else people may type to find a row; they are never shown."""
from core import language

LANGUAGE = 'Language'
LANGUAGE_WORDS = 'english spanish español idioma translation'
UPDATES_WORDS = 'check for look version new release upgrade download newest'
SHORTCUTS_NOTE = '{key} opens the list from anywhere.'
SHORTCUTS_SHOW = 'Show'
SHORTCUTS_WORDS = 'keys hotkeys keyboard help'
SETUP = 'Run setup again'
SETUP_START = 'Start'
SETUP_WORDS = 'first start welcome install download language light dark whisper ffmpeg'

language.register(__name__)
