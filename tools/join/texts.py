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
STILL_READING = 'The clips are still being read.'
NOT_READABLE = 'A clip cannot be read. Remove it from the list to go on.'

# ----- what will happen, and why -----
COPIED = 'The clips match, so they are joined as they are. Nothing loses quality.'
SOUND_ANEW = 'The pictures match and stay exactly as they are. Only the sound is converted, because {why}.'
WHY_SOUND = 'it differs'
WHY_VORBIS = 'this kind of sound (Vorbis) cannot be joined exactly'
WHY_SHORT = 'in some clips it ends before the picture'
CONVERTED = 'Every clip is converted once, in high quality, because {why}.'
WHY_SIZE = 'their picture sizes differ'
WHY_COLOURS = 'only some have the bright HDR colours'
WHY_TURNED = 'some were filmed sideways'
WHY_CODEC = 'they are of different video types'
WHY_RATE = 'some have more frames per second than others'
WHY_STORED = 'their pictures are stored differently'
WHY_CHOSEN = 'you chose another picture size'
WHY_NOT_COPIED = 'they could not be joined as they are'
ENLARGED = 'enlarged'
REDUCED = 'made smaller'
BLACK_SIDES = 'black at the sides'
BLACK_ABOVE = 'black above and below'
NEW_RATE = '{before} to {after} frames per second'
NORMAL_COLOURS = 'HDR colours to normal ones'
SILENT = 'silent'
SUBTITLES_LEFT = 'Subtitles are left out.'
PLACE_LEFT = 'The place where the clips were taken is left out.'
ONE_SOUND = 'Of clips with several sound tracks, only the main one is used.'

# ----- the list -----
ADD_FILES = 'Add files…'
ADD_FOLDER = 'Add folder…'
CLEAR = 'Clear list'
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
FAILED = 'Failed'
EARLIER = 'Move up'
LATER = 'Move down'
EARLIER_NAME = 'Move clip {number} up: {name}'
LATER_NAME = 'Move clip {number} down: {name}'
TAKE_OFF_NAME = 'Remove clip {number} from the list: {name}'
TAKE_OFF = 'Remove from the list'
REMOVE_KEY = 'Remove the selected clip from the list'
TWICE = 'Add it once more'
SHOW_ORIGINAL = 'Show the original'
ROW_NAME = 'Clip {number}: {name}, {state}'
READY = 'ready'
PERCENT = '{percent}%'
BUSY = 'Join is working. Add more clips when it is done.'

# ----- after a crash -----
LEFT = Plural('Last time {count} clip was not joined to its end.', 'Last time joining {count} clips was not finished.')
PUT_BACK = 'Bring them back'
PUT_BACK_TIP = 'Back on the list, in the same order. Nothing starts until you press Join'
FORGET = 'No, thanks'

# ----- the result -----
SAVED = 'Saved: {name} ({facts})'
STOPPED = 'Stopped. Nothing was saved.'
PROBLEM_AT = 'Clip {number}: {problem}'
SOUND_ONLY = 'There is no picture in this file, only sound.'
DOLBY_ONLY = 'The colours of this kind of Dolby Vision video cannot be converted.'
CHANGED = 'This file has changed or is gone. Remove it from the list and add it again.'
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
