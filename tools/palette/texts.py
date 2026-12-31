"""Texts of the colour palette. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled
in by the code."""
from core import language

TITLE = 'Colour palette'
DESCRIPTION = 'Main colours of a picture or video'
EXPLORER = 'Get the colours with Video Multitool'

# ----- the command line -----
CHOOSE = 'Choose file…'
COUNT_NAME = 'Colours'
FORMATS = {'png': 'PNG', 'txt': 'Text'}
FORMAT_TIPS = {'png': 'Picture with its colours and codes', 'txt': 'Codes only'}
SAVE = 'Save palette'
SAVING = 'Saving…'
NOTHING_YET = 'Choose a picture or video'

# ----- the picture -----
DROP = 'Drop a picture or video here'
CHOOSE_TITLE = 'Choose a picture or video'
PICTURES_AND_VIDEOS = 'Pictures and videos'
ALL_FILES = 'All files'
MOMENT = 'Moment'
READING = 'Reading…'
ONE_AT_A_TIME = 'One file at a time: opened the first.'
STATUS_READING = 'Reading colours.'

# ----- the colours -----
SHARE = '{count} %'
COPY_ONE = 'Copy {code}'
COPY_ALL = 'Copy all codes'
COPIED = 'Copied {code}'
COPIED_ALL = 'Copied all codes'
SAVED = 'Saved as {name}'

# ----- what went wrong -----
NOT_READABLE = '“{name}” could not be read as a picture.'
NOTHING_SEEN = '“{name}” is fully see-through: no colours.'
NO_PICTURE = '“{name}” has only sound: no colours.'

# ----- saving -----
JOB_SAVE = 'Save palette'
STATUS_SAVING = 'Saving palette.'
FILE_NAME = '{name}, colours'

__getattr__ = language.register(__name__)
