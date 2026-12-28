"""Texts about subtitle files. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language

NOT_SUBTITLES = '{name} cannot be read as subtitles. SRT, VTT and ASS files can be opened.'
EMPTY_FILE = '{name} is empty.'

language.register(__name__)
