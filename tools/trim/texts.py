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
OTHER_YES = 'Open without saving'
OTHER_KEPT = 'The video that was open stays open.'
CLOSE_TITLE = 'Close without saving the parts?'
CLOSE_YES = 'Close'
CLOSE_NO = 'Keep working'

# ----- left -----
RATE = '{rate} frames/s'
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

SPLIT = 'Split…'
SPLIT_TIP = 'Mark the whole video in pieces of the same length'
STOPS = 'Ends at {time}'
STOPS_TIP = 'This file is not complete, as when a download stopped: there is nothing to see after {time}. You can save parts from before that.'

# ----- split into equal pieces -----
SPLIT_TITLE = 'Split into equal pieces'
SPLIT_HOW = 'How to split'
SPLIT_WAYS = {'every': 'By length', 'into': 'By number'}
SPLIT_EVERY = 'Length of each piece'
SPLIT_INTO = 'Number of pieces'
SPLIT_GIVES = Plural('{count} piece of {length}', '{count} pieces of {length}')
SPLIT_LAST = '{pieces}, the last one {last}'
SPLIT_TOO_MANY = 'That would be {count} pieces. Up to {most} work.'
SPLIT_SHORT = 'The pieces would be too short.'
SPLIT_REPLACES = 'This replaces the marks you have now. Undo brings them back.'
SPLIT_MARK = 'Mark the pieces'
CANCEL = 'Cancel'

# ----- right -----
HOW = 'How to cut'
HOWS = {'exact': 'Exact', 'lossless': 'Fast'}
WAY = 'What the marked parts become'
WAYS = {'separate': 'Separate files', 'together': 'One video', 'cut_out': 'Cut out the marks'}
WAY_TIPS = {'separate': 'Every marked part becomes a file of its own', 'together': 'The marked parts become one video, one after the other',
            'cut_out': 'What you marked is removed. Everything else becomes one video'}
LIMIT = 'Fit under'
LIMIT_HINT = 'no limit'
LIMIT_TIP = 'For example 100 MB or 1.5 GB; {email} MB fits in an e-mail, and a number alone is MB. Empty means no limit. With several files it counts for each one.'
LIMIT_WRONG = 'Type a size such as 20 MB or 1.5 GB, or leave it empty.'
EXACT_NOTE = 'Cuts exactly at your marks.'
TOGETHER_NOTE = 'The marked parts become one video, one after the other.'
CUT_OUT_NOTE = 'What you marked is removed; the rest becomes one video.'
MADE_ANEW = 'The video is converted in high quality, which takes a while.'
MADE_TO_FIT = 'The video is converted, as good as {size} allows.'
ONLY_EXACT = 'One video is always converted. Fast works for separate files only.'
NOTHING_LEFT = 'Everything is marked, so nothing would be left.'
LOSSLESS_NOTE = ('Keeps the original quality, but a part can only start at certain points. The amber piece is added before '
                 'your mark.')
LOSSLESS_LOOKING = 'Looking for the points where a part can start…'
LOSSLESS_NONE = 'This video has no points where a fast cut can start. Use Exact.'
SAVE = Plural('Save {count} part', 'Save {count} parts')
SAVE_TOGETHER = 'Save one video'
SAVE_NONE = 'Save'
MARK_FIRST = 'Mark a part first'
MARK_HOW = 'Go to where the part begins and press “{start}”. Then go to its end and press “{end}”.'
STOP = 'Stop'
STOPPING = 'Stopping…'
PROBLEM = 'Part {number}: {reason}'

# ----- the strip -----
STRIP = 'The video from start to end'
STRIP_HELP = 'Click or drag to go somewhere. Drag the edge of a part to move it.'
PART = 'Part {number}'
SECONDS = '{seconds} s'
TO = 'to'
WILL_START = 'Will start at {time}'
PART_START = 'Start of part {number}'
PART_END = 'End of part {number}'
TAKEN = 'Another part is at that time. Parts cannot overlap.'
REMOVE_PART = 'Remove part {number}'
REMOVE_HERE = 'Remove the part at this place'
PART_TIP = 'Part {number}: {start} to {end}, {length}'

# ----- files, jobs and the bottom bar -----
FILE_ONE = '{name}, part'
FILE_MANY = '{name}, part {number}'
FILE_TOGETHER = '{name}, parts'
FILE_CUT_OUT = '{name}, shorter'
JOB = Plural('Save {count} part', 'Save {count} parts')
JOB_TOGETHER = 'Save one video'
STATUS_ONE = 'Saving the part.'
STATUS_TOGETHER = 'Making one video of the parts.'
STATUS_MANY = 'Saving part {number} of {count}.'
SAVED = Plural('{count} part saved.', '{count} parts saved.')
STOPPED = 'Stopped. Nothing was saved.'
SAVED_SOME = '{saved} saved, {failed} failed.'
SAVED_TOGETHER = 'One video saved, {length} long.'

language.register(__name__)
