"""Texts of the colour palette. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled
in by the code."""
from core import language

TITLE = 'Colour palette'
DESCRIPTION = 'The main colours of a picture or a video frame'

# ----- the command line -----
CHOOSE = 'Choose file…'
COUNT_NAME = 'How many colours'
FORMATS = {'png': 'PNG', 'txt': 'Text'}
FORMAT_TIPS = {'png': 'The picture with its colours and their codes', 'txt': 'Only the codes, to paste elsewhere'}
SAVE = 'Save palette'
SAVING = 'Saving…'
NOTHING_YET = 'Choose a picture or a video first'

# ----- the picture -----
DROP = 'Drop a picture or a video here'
CHOOSE_TITLE = 'Choose a picture or a video'
PICTURES_AND_VIDEOS = 'Pictures and videos'
ALL_FILES = 'All files'
MOMENT = 'Moment of the video'
READING = 'Reading…'
ONE_AT_A_TIME = 'Colour palette works on one file at a time. The first one was opened.'
STATUS_READING = 'Reading the colours.'

# ----- the colours -----
SHARE = '{count} %'
COPY_ONE = 'Copy {code}'
COPY_ALL = 'Copy all codes'
COPIED = 'Copied {code}'
COPIED_ALL = 'Copied every code'
SAVED = 'Saved as {name}'

# ----- what went wrong -----
NOT_READABLE = '“{name}” could not be read as a picture.'
NOTHING_SEEN = '“{name}” is see-through everywhere: there are no colours to read.'
NO_PICTURE = '“{name}” has only sound, so there are no colours to read.'

# ----- saving -----
JOB_SAVE = 'Save a palette'
STATUS_SAVING = 'Saving the palette.'
FILE_NAME = '{name}, colours'

__getattr__ = language.register(__name__)
