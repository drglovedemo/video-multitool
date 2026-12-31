"""Texts of GIFs & frames. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by
the code."""
from core import language
from core.language import Plural

TITLE = 'GIFs & frames'
DESCRIPTION = 'Make a GIF, or save pictures or a picture sheet from a video'

# ----- nothing open -----
DROP_HERE = 'Drop a video here'
CHOOSE_FILE = 'Choose file…'
CHOOSE_TITLE = 'Choose a video'
VIDEO_FILES = 'Videos'
ALL_FILES = 'All files'
OPENING = 'Opening…'
SOUND_ONLY = 'There is no picture in {name}, only sound.'
LENGTH_UNKNOWN = 'The length of {name} cannot be read, so it cannot be used here.'
ONE_AT_A_TIME = 'GIFs & frames works on one video at a time. The first one was opened.'

# ----- left -----
FACTS = '{width}×{height}  {length}'
RATE = '{rate} frames/s'
OPEN_ANOTHER = 'Open another…'
STOPS = 'Ends at {time}'
STOPS_TIP = 'This file is not complete, as when a download stopped: there is nothing to see after {time}.'
NOW = 'Where the video is'
MARK_BEFORE = 'Start of the part'
FRAME_BACK = 'One frame back'
PLAY = 'Play'
PAUSE = 'Pause'
FRAME_ON = 'One frame on'
MARK_AFTER = 'End of the part'
SECOND_BACK = 'One second back'
SECOND_ON = 'One second on'
START_HERE = 'Start part here'
END_HERE = 'End part here'
CLEAR_MARK = 'Clear the marks'

# ----- right -----
MODES = {'animation': 'Animation', 'stills': 'Pictures', 'sheet': 'Sheet'}
MODE_NAME = 'What to make'
MODE_TIPS = {'animation': 'A GIF or an animated WebP of the marked part', 'stills': 'Single pictures as PNG or JPG',
             'sheet': 'Many small pictures on one page, each with its time'}
FORMAT = 'Format'
FORMAT_TIPS = {'gif': 'Plays everywhere, 256 colours', 'webp': 'Smaller and with more colours; newer apps only'}
SIZE = 'Size'
SIZE_ORIGINAL = 'Full'
SIZE_TIP = 'The longer side of the picture. It is never made bigger than the video.'
FPS = 'Frames per second'
FPS_TIP = 'More frames look smoother and make a bigger file.'
LOOP = 'Repeat'
LOOPS = {'forever': 'Forever', 'once': 'Once'}
LIMIT = 'Fit under'
LIMIT_HINT = 'no limit'
LIMIT_TIP = 'For example 5 MB or 500 KB; a number alone is MB. The picture gets smaller until the file fits; empty means no limit.'
LIMIT_WRONG = 'Type a size such as 5 MB or 500 KB, or leave it empty.'
WHICH = 'Save'
WHICHES = {'frame': 'This frame', 'every': 'Several'}
WHICH_TIPS = {'frame': 'The frame on the screen now', 'every': 'One picture every few seconds'}
EVERY = 'One every'
SECONDS_UNIT = 's'
ACROSS = 'Across'
DOWN = 'Down'
TYPE = 'Type'
TYPES = {'png': 'PNG', 'jpg': 'JPG'}

# what will come out
NOTE_ANIMATION = Plural('{width}×{height}, {count} frame', '{width}×{height}, {count} frames')
NOTE_FRAME = 'Saves the frame you see, {width}×{height}.'
NOTE_STILLS = Plural('Makes {count} picture from {what}.', 'Makes {count} pictures from {what}.')
NOTE_SHEET = Plural('{count} frame from {what}, {width}×{height} px.', '{count} frames from {what}, {width}×{height} px.')
THE_VIDEO = 'the whole video'
THE_PART = 'the marked part'
TOO_LONG = 'An animation can be {most} at most. Mark a shorter part.'
TOO_MANY = 'That would be {count} pictures; {most} at most. Choose more seconds between them.'
TOO_SHORT = 'The part is too short. Mark a longer one.'

# ----- buttons -----
MAKE_GIF = 'Make GIF'
MAKE_WEBP = 'Make WebP'
SAVE_FRAME = 'Save frame'
SAVE_STILLS = Plural('Save {count} picture', 'Save {count} pictures')
MAKE_SHEET = 'Make sheet'
MAKE_KEY = 'Make or save it'
STOP = 'Stop'
STOPPING = 'Stopping…'

# ----- the strip -----
STRIP = 'The video from start to end'
STRIP_HELP = 'Click or drag to go somewhere. Drag an edge of the part to move it. Small lines show where pictures are taken.'
TO = 'to'
PART_START = 'Start of the part to use'
PART_END = 'End of the part to use'
NO_ROOM = 'There is no room for a part there.'
SECONDS = '{seconds} s'
PART_TIP = 'The part: {start} to {end}, {length}'

# ----- jobs, results and the bottom bar -----
JOB_GIF = 'Make a GIF'
JOB_WEBP = 'Make a WebP'
JOB_STILLS = Plural('Save {count} picture', 'Save {count} pictures')
JOB_SHEET = 'Make a picture sheet'
STATUS_ANIMATION = 'Making the {kind}.'
STATUS_AGAIN = 'Too big, making it smaller (try {number}).'
STATUS_STILLS = 'Saving picture {number} of {count}.'
STATUS_SHEET = 'Reading frame {number} of {count} for the sheet.'
DONE_ANIMATION = 'Saved: {size}, {width}×{height}, {length}.'
DONE_STILLS = Plural('{count} picture saved.', '{count} pictures saved.')
DONE_SHEET = 'Picture sheet saved: {size}.'
STOPPED = 'Stopped. Nothing was saved.'
MADE_SMALLER = 'Shrunk to {width}×{height}, {rate} frames/s.'
SMALL_DAMAGE = 'A small damaged spot may show.'
NOTHING_MOVES = 'Nothing moves: a still picture.'
CANNOT_FIT = 'Even at {width}×{height} and {rate} frames per second this is bigger than {limit}. Ask for {smallest} or more.'
CANNOT_FIT_PART = 'Or mark a part of about {seconds} s.'
CHECK_TOO_BIG = 'The file came out at {made}, over the {limit} asked for, so it was not saved.'
CHECK_UNREADABLE = 'The finished file cannot be read, so it was not saved.'
CHECK_WRONG = 'The finished file is not as long or as big as it should be, so it was not saved. The video may be damaged.'
CANNOT_MAKE = 'Nothing could be made from this part. The video may be damaged or incomplete.'
NO_GIF = 'The video engine on this computer cannot make GIFs. Install it again in Settings › Advanced.'
NO_WEBP = 'The video engine on this computer cannot make WebP. Choose GIF, or install it again in Settings › Advanced.'
NO_HDR = ('This video has HDR colours, and the video engine on this computer cannot turn them into normal ones. Install it '
          'again in Settings › Advanced.')
NOT_WRITTEN = 'The picture could not be written. Check the output folder in Settings.'
SHEET_TOO_BIG = 'That sheet would be too big to draw. Choose fewer frames.'

# ----- file names -----
FILE_STILL = '{name}, {time}'
FILE_SHEET = '{name}, picture sheet'
FOLDER_STILLS = '{name}, pictures'
SHEET_PART = 'part {start} to {end}'

language.register(__name__)
