"""Texts of Join. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Join'
DESCRIPTION = 'Put clips together into one video'
EXPLORER = 'Join with Video Multitool'

# ----- the command line -----
JOIN = 'Join'
JOIN_WORDS = 'Clips in a row, one video'
STOP = 'Stop'
STOPPING = 'Stopping…'
WHOLE = Plural('{count} clip, {length}', '{count} clips, {length}')
AS = 'as'
PICTURE = 'Picture size'
SIZE = '{width} × {height}'
SIZE_USUAL = '{width} × {height}, the biggest'
ADD_TWO = 'Add at least two videos'
STILL_READING = 'Still reading.'
NOT_READABLE = 'Remove the clip that cannot be read to go on.'
GONE = 'This file is gone: moved, renamed or deleted.'
SOME_GONE = 'A file is gone. Remove its clip to go on.'

# ----- what will happen, and why -----
COPIED = 'Clips match: joined as they are, no quality lost.'
SOUND_ANEW = 'Pictures stay exactly; only the sound is converted: {why}.'
WHY_SOUND = 'it differs'
WHY_VORBIS = 'Vorbis sound cannot be joined exactly'
WHY_SHORT = 'it ends early in some clips'
CONVERTED = 'All clips are converted once, in high quality: {why}.'
WHY_SIZE = 'picture sizes differ'
WHY_COLOURS = 'only some are HDR'
WHY_TURNED = 'some were filmed sideways'
WHY_CODEC = 'video types differ'
WHY_RATE = 'frame rates differ'
WHY_STORED = 'they are stored differently'
WHY_CHOSEN = 'you chose another size'
WHY_NOT_COPIED = 'they cannot be joined as they are'
ENLARGED = 'enlarged'
REDUCED = 'made smaller'
BLACK_SIDES = 'black at the sides'
BLACK_ABOVE = 'black above and below'
NEW_RATE = '{before} to {after} frames per second'
NORMAL_COLOURS = 'HDR colours to normal ones'
SILENT = 'silent'
SUBTITLES_LEFT = 'Subtitles are left out.'
PLACE_LEFT = 'Where the clips were filmed is left out.'
ONE_SOUND = 'Only the main sound track of each clip is used.'

# ----- the list -----
ADD_FILES = 'Add files…'
ADD_FOLDER = 'Add folder…'
CLEAR = 'Clear list'
CLEAR_TIP = 'Empty the list. Files stay.'
CHOOSE_TITLE = 'Choose videos'
CHOOSE_FOLDER_TITLE = 'Choose a folder with videos'
VIDEO_FILES = 'Videos'
ALL_FILES = 'All files'
DROP_HERE = 'Drop videos here'
DROP_ORDER = 'One video, in the order of the list.'
CHOOSE_FILES = 'Choose files…'
CHOOSE_FOLDER = 'Choose folder…'
READING = 'Reading'
FAILED = 'Failed'
EARLIER = 'Move up'
LATER = 'Move down'
EARLIER_NAME = 'Move clip {number} up: {name}'
LATER_NAME = 'Move clip {number} down: {name}'
TAKE_OFF_NAME = 'Remove clip {number} from the list: {name}'
TAKE_OFF = 'Remove from the list'
REMOVE_KEY = 'Remove the selected clip from the list'
CLEARED = 'List cleared. {keys} brings it back.'
TWICE = 'Add it once more'
SHOW_ORIGINAL = 'Show the original'
ROW_NAME = 'Clip {number}: {name}, {state}'
READY = 'ready'
PERCENT = '{percent}%'
BUSY = 'Join is busy. Add clips when it is done.'

# ----- after a crash -----
LEFT = Plural('{count} clip was not joined last time.', '{count} clips were not joined last time.')
PUT_BACK = 'Bring them back'
PUT_BACK_TIP = 'Nothing starts until you press Join'
FORGET = 'No, thanks'

# ----- the result -----
SAVED = 'Saved: {name} ({facts})'
STOPPED = 'Stopped. Nothing was saved.'
PROBLEM_AT = 'Clip {number}: {problem}'
SOUND_ONLY = 'There is no picture in this file, only sound.'
DOLBY_ONLY = 'This kind of Dolby Vision colour cannot be converted.'
CHANGED = 'This file changed or is gone. Remove it and add it again.'
DAMAGED = 'Damaged at {time}. Nothing was saved.'
UNREADABLE = 'This clip could not be read to its end. Nothing was saved.'
NOT_THE_SAME = ('Joined as they are, the clips did not match the originals, so nothing was saved. '
                'Join again to convert them.')
TOO_FEW = 'Joining needs at least two videos.'
FILE = '{name}, joined'

# ----- jobs and the bottom bar -----
JOB_ADD = 'Add videos'
JOB_JOIN = Plural('Join {count} clip', 'Join {count} clips')
STATUS = 'Joining {count} clips.'
SUMMARY = Plural('{count} clip joined.', '{count} clips joined.')

language.register(__name__)
