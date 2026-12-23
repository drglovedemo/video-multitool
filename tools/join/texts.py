"""Texts of Join. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Join'
DESCRIPTION = 'Put clips one after the other into one video'

# ----- the command line -----
JOIN = 'Join'
JOIN_WORDS = 'Clips one after the other, as one video'
STOP = 'Stop'
STOPPING = 'Stopping…'
WHOLE = Plural('{count} clip, {length}', '{count} clips, {length}')
AS = 'as'
PICTURE = 'Picture size'
SIZE = '{width} × {height}'
SIZE_USUAL = '{width} × {height}, the biggest'
ADD_TWO = 'Add at least two videos'
STILL_READING = 'The clips are still being read'
NOT_READABLE = 'Take the clips that cannot be read off the list first'

# ----- what will happen, and why -----
COPIED = 'The clips match, so they are joined as they are. Nothing loses quality.'
SOUND_ANEW = 'The pictures match and stay exactly as they are. Only the sound is made anew, because {why}.'
WHY_SOUND = 'it differs'
WHY_VORBIS = 'Vorbis sound cannot be joined exactly'
WHY_SHORT = 'in some clips it ends before the picture'
CONVERTED = 'Every clip is converted once, in high quality, because {why}.'
WHY_SIZE = 'their picture sizes differ'
WHY_COLOURS = 'only some are HDR'
WHY_TURNED = 'some are stored turned'
WHY_CODEC = 'they are of different kinds'
WHY_RATE = 'their frame rates differ'
WHY_STORED = 'their pictures are stored differently'
WHY_CHOSEN = 'you chose another picture size'
WHY_NOT_COPIED = 'joining them as they are did not work out'
ENLARGED = 'enlarged'
REDUCED = 'made smaller'
BLACK_SIDES = 'black at the sides'
BLACK_ABOVE = 'black above and below'
NEW_RATE = '{before} to {after} frames per second'
NORMAL_COLOURS = 'HDR to normal colours'
SILENT = 'silent'
SUBTITLES_LEFT = 'Subtitles are left out.'
ONE_SOUND = 'Of clips with several sound tracks, only the main one is used.'

# ----- the list -----
ADD_FILES = 'Add files…'
ADD_FOLDER = 'Add folder…'
CLEAR = 'Clear'
CLEAR_TIP = 'Empty the list. The files stay where they are.'
CHOOSE_TITLE = 'Choose videos'
CHOOSE_FOLDER_TITLE = 'Choose a folder with videos'
VIDEO_FILES = 'Videos'
ALL_FILES = 'All files'
DROP_HERE = 'Drop videos here'
DROP_ORDER = 'They become one video, in the order of the list.'
CHOOSE_FILES = 'Choose files…'
CHOOSE_FOLDER = 'Choose folder…'
READING = 'Reading'
FAILED = 'failed'
EARLIER = 'Move up'
LATER = 'Move down'
TAKE_OFF = 'Take off the list'
TWICE = 'Add it once more'
SHOW_ORIGINAL = 'Show the original'
ROW_NAME = 'Clip {number}: {name}, {state}'
READY = 'ready'
PERCENT = '{percent}%'
BUSY = 'Join is working. Add more clips when it is done.'

# ----- the result -----
SAVED = 'Saved: {name} ({facts})'
SHOW_FILE = 'Show file'
SEND_TO = 'Send to'
STOPPED = 'Stopped. Nothing was saved.'
PROBLEM_AT = 'Clip {number}: {problem}'
SOUND_ONLY = 'There is no picture in this file, only sound.'
DOLBY_ONLY = 'This kind of Dolby Vision video (profile 5) cannot be converted.'
CHANGED = 'This file has changed or is gone. Take it off the list and add it again.'
DAMAGED = 'Damaged at {time}. Nothing was saved.'
UNREADABLE = 'This clip could not be read to its end. Nothing was saved.'
NOT_THE_SAME = ('Joined as they are, the clips did not come out identical to the originals, so nothing was saved. '
                'Join them again to convert them instead.')
TOO_FEW = 'Joining needs at least two videos.'
FILE = '{name}, joined'

# ----- jobs and the bottom bar -----
JOB_ADD = 'Add videos'
JOB_JOIN = Plural('Join {count} clip', 'Join {count} clips')
STATUS = 'Joining {count} clips.'
SUMMARY = Plural('{count} clip joined.', '{count} clips joined.')

language.register(__name__)
