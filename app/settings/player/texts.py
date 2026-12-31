"""Texts of Settings, Player. The WORDS are what else people may type to find a row; they are never shown."""
from core import language

PLAY_OPENED = 'Play at once when I double-click a video'
PLAY_OPENED_NOTE = 'Off: it opens paused.'
PLAY_OPENED_WORDS = 'autoplay start open explorer finder paused opened'
MEDIA_KEYS = 'Use the keyboard’s media keys'
MEDIA_KEYS_NOTE = 'Also while you use another app.'
MEDIA_KEYS_WORDS = 'play pause next previous multimedia headphones'
REOPEN_LIST = 'Reopen the last list when the app starts'
REOPEN_LIST_WORDS = 'queue remember resume continue playlist last videos'
COMPACT = 'Compact rows in the list'
COMPACT_WORDS = 'small dense height queue lines pictures roomy size'
NOW_PLAY_OPENED = 'plays at once'
NOW_MEDIA_KEYS = 'media keys'
NOW_REOPEN_LIST = 'reopens the last list'
NOW_COMPACT = 'compact rows'

language.register(__name__)
