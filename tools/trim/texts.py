"""Texts of Trim. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Trim'
DESCRIPTION = 'Save parts of a video'
EXPLORER = 'Trim with Video Multitool'

# ----- nothing open -----
DROP_HERE = 'Drop a video here'
CHOOSE_FILE = 'Choose file…'
CHOOSE_TITLE = 'Choose a video'
VIDEO_FILES = 'Videos'
ALL_FILES = 'All files'
OPENING = 'Opening…'
SOUND_ONLY = '{name} has only sound.'
LENGTH_UNKNOWN = 'Cannot read the length of {name}.'
ONE_AT_A_TIME = 'One video at a time: opened the first.'
OTHER_TITLE = 'Open another video?'
OTHER_QUESTION = 'Your unsaved marks will be lost.'
OTHER_YES = 'Open without saving'
OTHER_KEPT = 'Kept the open video.'
CLOSE_TITLE = 'Close without saving?'
CLOSE_YES = 'Close'
CLOSE_NO = 'Keep working'

# ----- left -----
RATE = '{rate} frames/s'
OPEN_ANOTHER = 'Open another…'
NOW = 'Time'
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

SPLIT = 'Split…'
SPLIT_TIP = 'Mark equal pieces'
STOPS = 'Ends at {time}'
STOPS_TIP = 'Incomplete file (stopped download?): nothing after {time}. Earlier parts can be saved.'

# ----- split into equal pieces -----
SPLIT_TITLE = 'Split into equal pieces'
SPLIT_HOW = 'How to split'
SPLIT_WAYS = {'every': 'By length', 'into': 'By number'}
SPLIT_EVERY = 'Piece length'
SPLIT_INTO = 'Pieces'
SPLIT_GIVES = Plural('{count} piece of {length}', '{count} pieces of {length}')
SPLIT_LAST = '{pieces}, the last one {last}'
SPLIT_TOO_MANY = '{count} pieces; {most} at most.'
SPLIT_SHORT = 'Pieces too short.'
SPLIT_REPLACES = 'Replaces your marks; Undo restores them.'
SPLIT_MARK = 'Mark pieces'
CANCEL = 'Cancel'

# ----- right -----
HOW = 'How to cut'
HOWS = {'exact': 'Exact', 'lossless': 'Fast'}
WAY = 'Save marked parts as'
WAYS = {'separate': 'Separate files', 'together': 'One video', 'cut_out': 'Cut out the marks'}
WAY_TIPS = {'separate': 'A file for each part', 'together': 'All marked parts, joined', 'cut_out': 'One video without the marked parts'}
LIMIT = 'Fit under'
LIMIT_HINT = 'no limit'
LIMIT_TIP = 'Most each file may weigh, e.g. 100 MB. E-mail: {email} MB. Empty: no limit.'
LIMIT_WRONG = 'Type a size like 20 MB, or leave empty.'
EXACT_NOTE = 'Cuts exactly at your marks.'
TOGETHER_NOTE = 'Marked parts, joined into one video.'
CUT_OUT_NOTE = 'One video without the marked parts.'
MADE_ANEW = 'Converted in high quality; takes a while.'
MADE_TO_FIT = 'Converted to the best quality {size} allows.'
ONLY_EXACT = 'Fast is for separate files; this is converted.'
NOTHING_LEFT = 'All is marked: nothing would be left.'
LOSSLESS_NOTE = 'Original quality, but a part may start earlier (amber).'
LOSSLESS_LOOKING = 'Finding cut points…'
LOSSLESS_NONE = 'No fast-cut points in this video. Use Exact.'
SAVE = Plural('Save {count} part', 'Save {count} parts')
SAVE_TOGETHER = 'Save one video'
SAVE_NONE = 'Save'
MARK_FIRST = 'Mark a part first'
MARK_HOW = 'Press “{start}” where a part begins, “{end}” where it ends.'
STOP = 'Stop'
STOPPING = 'Stopping…'
PROBLEM = 'Part {number}: {reason}'

# ----- the strip -----
STRIP = 'Video timeline'
STRIP_HELP = 'Click to seek; drag a part’s edge to move it.'
PART = 'Part {number}'
SECONDS = '{seconds} s'
TO = 'to'
WILL_START = 'Will start at {time}'
PART_START = 'Start of part {number}'
PART_END = 'End of part {number}'
TAKEN = 'Parts cannot overlap.'
REMOVE_PART = 'Remove part {number}'
REMOVE_HERE = 'Remove this part'
PART_TIP = 'Part {number}: {start} to {end}, {length}'

# ----- files, jobs and the bottom bar -----
FILE_ONE = '{name}, part'
FILE_MANY = '{name}, part {number}'
FILE_TOGETHER = '{name}, parts'
FILE_CUT_OUT = '{name}, shorter'
JOB = Plural('Save {count} part', 'Save {count} parts')
JOB_TOGETHER = 'Save one video'
STATUS_ONE = 'Saving part.'
STATUS_TOGETHER = 'Joining parts.'
STATUS_MANY = 'Saving part {number} of {count}.'
SAVED = Plural('{count} part saved.', '{count} parts saved.')
STOPPED = 'Stopped. Nothing was saved.'
SAVED_SOME = '{saved} saved, {failed} failed.'
SAVED_TOGETHER = 'Video saved: {length}.'

language.register(__name__)
