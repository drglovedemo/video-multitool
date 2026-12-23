"""Texts of Trim. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Trim'
DESCRIPTION = 'Save one or more parts of a video'

# ----- nothing open -----
DROP_HERE = 'Drop a video here'
CHOOSE_FILE = 'Choose file…'
CHOOSE_TITLE = 'Choose a video'
VIDEO_FILES = 'Videos'
ALL_FILES = 'All files'
OPENING = 'Opening…'
SOUND_ONLY = 'There is no picture in {name}, only sound.'
LENGTH_UNKNOWN = 'The length of {name} cannot be read, so it cannot be trimmed.'
ONE_AT_A_TIME = 'Trim works on one video at a time. The first one was opened.'
OTHER_TITLE = 'Open another video?'
OTHER_QUESTION = 'The parts you marked are not saved yet and will be forgotten.'
OTHER_YES = 'Open it'
OTHER_KEPT = 'The video that was open stays open.'
CLOSE_TITLE = 'Close without saving the parts?'
CLOSE_YES = 'Close'
CLOSE_NO = 'Keep working'

# ----- left -----
RATE = '{rate} fps'
OPEN_ANOTHER = 'Open another…'
NOW = 'Where the video is'
MARK_BEFORE = 'Previous mark'
FRAME_BACK = 'One frame back'
PLAY = 'Play'
PAUSE = 'Pause'
FRAME_ON = 'One frame on'
MARK_AFTER = 'Next mark'
SECOND_BACK = 'One second back'
SECOND_ON = 'One second on'
START_HERE = 'Start part here'
END_HERE = 'End part here'

# ----- right -----
HOW = 'How to cut'
HOWS = {'exact': 'Exact', 'lossless': 'Lossless'}
EXACT_NOTE = 'Cuts exactly at your marks. The picture is made anew in high quality, which takes a while.'
LOSSLESS_NOTE = ('Keeps the original quality, but a part can only start at certain points. The amber piece is what comes along '
                 'before your mark.')
LOSSLESS_LOOKING = 'Looking for the points where a part can start…'
LOSSLESS_NONE = 'This video has no points where a lossless cut can start. Use Exact.'
SAVE = Plural('Save {count} part', 'Save {count} parts')
SAVE_NONE = 'Save'
MARK_FIRST = 'Mark a part first'
STOP = 'Stop'
STOPPING = 'Stopping…'
SHOW_FILES = Plural('Show file', 'Show files')
PROBLEM = 'Part {number}: {reason}'

# ----- the strip -----
STRIP = 'The video from start to end'
STRIP_HELP = 'Click or drag to go somewhere. Drag the edge of a part to move it.'
PART = 'Part {number}'
SECONDS = '{seconds} s'
TO = 'to'
WILL_START = 'Will start at {time}'
REMOVE_PART = 'Remove part {number}'
REMOVE_HERE = 'Remove the part at this place'
PART_TIP = 'Part {number}: {start} to {end}, {length}'

# ----- files, jobs and the bottom bar -----
FILE_ONE = '{name}, part'
FILE_MANY = '{name}, part {number}'
JOB = Plural('Save {count} part', 'Save {count} parts')
STATUS_ONE = 'Saving the part.'
STATUS_MANY = 'Saving part {number} of {count}.'
SAVED = Plural('{count} part saved.', '{count} parts saved.')
SAVED_SOME = '{saved} saved, {failed} failed.'

language.register(__name__)
