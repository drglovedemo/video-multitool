"""Texts of Settings that belong to no section: the sections' names, the overview and the search. English; the Spanish (Mexico) texts are
in ``texts_es_mx.py`` (``core.language``). Each section has its own texts in its folder."""
from core import language

GENERAL = 'General'
LOOK = 'Look'
PLAYER = 'Player'
FILES = 'Files'
WINDOWS, MAC, COMPUTER = 'Windows', 'Mac', 'This computer'
ADVANCED = 'Advanced'

ALL_SETTINGS = 'All settings'
FIND = 'Find a setting'
FIND_TIP = 'Any word of it, such as language or folder ({keys})'
FIND_CLEAR = 'Clear the search'
FIND_NONE = 'No setting has “{text}”. Try another word, or fewer.'
NOTHING_ON = 'Everything is off'

language.register(__name__)
