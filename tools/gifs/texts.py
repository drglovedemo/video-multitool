"""Texts of GIFs & frames. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by
the code."""
from core import language
from core.language import Plural

TITLE = 'GIFs & frames'
DESCRIPTION = 'GIFs, pictures and picture sheets from a video'
EXPLORER = 'Make a GIF with Video Multitool'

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

# ----- left -----
FACTS = '{width}×{height}  {length}'
RATE = '{rate} frames/s'
OPEN_ANOTHER = 'Open another…'
STOPS = 'Ends at {time}'
STOPS_TIP = 'Incomplete file (stopped download?): nothing after {time}.'
NOW = 'Time'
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
CLEAR_MARK = 'Clear marks'

# ----- right -----
MODES = {'animation': 'Animation', 'stills': 'Pictures', 'sheet': 'Sheet'}
MODE_NAME = 'What to make'
MODE_TIPS = {'animation': 'GIF or WebP of the marked part', 'stills': 'Single PNG or JPG pictures',
             'sheet': 'Many small pictures on one page, with times'}
FORMAT = 'Format'
FORMAT_TIPS = {'gif': 'Plays everywhere, 256 colours', 'webp': 'Smaller, more colours; newer apps only'}
SIZE = 'Size'
SIZE_ORIGINAL = 'Full'
SIZE_TIP = 'Longer side; never larger than the video.'
FPS = 'Frames per second'
FPS_TIP = 'More: smoother, bigger file.'
LOOP = 'Repeat'
LOOPS = {'forever': 'Forever', 'once': 'Once'}
LIMIT = 'Fit under'
LIMIT_HINT = 'no limit'
LIMIT_TIP = 'E.g. 5 MB. The picture shrinks until it fits. Empty: no limit.'
LIMIT_WRONG = 'Type a size like 5 MB, or leave empty.'
WHICH = 'Save'
WHICHES = {'frame': 'This frame', 'every': 'Several'}
WHICH_TIPS = {'frame': 'The frame on screen', 'every': 'A picture every few seconds'}
EVERY = 'One every'
SECONDS_UNIT = 's'
ACROSS = 'Across'
DOWN = 'Down'
TYPE = 'Type'
TYPES = {'png': 'PNG', 'jpg': 'JPG'}

# what will come out
NOTE_ANIMATION = Plural('{width}×{height}, {count} frame', '{width}×{height}, {count} frames')
NOTE_FRAME = 'This frame, {width}×{height}.'
NOTE_STILLS = Plural('{count} picture from {what}.', '{count} pictures from {what}.')
NOTE_SHEET = Plural('{count} frame from {what}, {width}×{height} px.', '{count} frames from {what}, {width}×{height} px.')
THE_VIDEO = 'the whole video'
THE_PART = 'the marked part'
TOO_LONG = 'Animations: {most} at most. Mark a shorter part.'
TOO_MANY = '{count} pictures; {most} at most. Use more seconds.'
TOO_SHORT = 'Part too short; mark a longer one.'

# ----- buttons -----
MAKE_GIF = 'Make GIF'
MAKE_WEBP = 'Make WebP'
SAVE_FRAME = 'Save frame'
SAVE_STILLS = Plural('Save {count} picture', 'Save {count} pictures')
MAKE_SHEET = 'Make sheet'
MAKE_KEY = 'Make or save'
STOP = 'Stop'
STOPPING = 'Stopping…'

# ----- the strip -----
STRIP = 'Video timeline'
STRIP_HELP = 'Click to seek; drag an edge of the part. Ticks mark the pictures.'
TO = 'to'
PART_START = 'Part start'
PART_END = 'Part end'
NO_ROOM = 'No room for a part there.'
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
STATUS_SHEET = 'Reading frame {number} of {count}.'
DONE_ANIMATION = 'Saved: {size}, {width}×{height}, {length}.'
DONE_STILLS = Plural('{count} picture saved.', '{count} pictures saved.')
DONE_SHEET = 'Sheet saved: {size}.'
STOPPED = 'Stopped. Nothing was saved.'
MADE_SMALLER = 'Shrunk to {width}×{height}, {rate} frames/s.'
SMALL_DAMAGE = 'A small damaged spot may show.'
NOTHING_MOVES = 'Nothing moves: a still picture.'
CANNOT_FIT = 'Even {width}×{height} at {rate} frames/s is over {limit}. Allow {smallest} or more.'
CANNOT_FIT_PART = 'Or mark about {seconds} s.'
CHECK_TOO_BIG = 'Not saved: it came out at {made}, over {limit}.'
CHECK_UNREADABLE = 'Not saved: the finished file cannot be read.'
CHECK_WRONG = 'Not saved: wrong length or size. The video may be damaged.'
CANNOT_MAKE = 'Nothing could be made. The video may be damaged or incomplete.'
NO_GIF = 'This video engine cannot make GIFs. Reinstall it in Settings › Advanced.'
NO_WEBP = 'This video engine cannot make WebP. Choose GIF, or reinstall it in Settings › Advanced.'
NO_HDR = 'This video engine cannot convert HDR colours. Reinstall it in Settings › Advanced.'
NOT_WRITTEN = 'Picture not written. Check the output folder in Settings.'
SHEET_TOO_BIG = 'Sheet too big. Choose fewer frames.'

# ----- file names -----
FILE_STILL = '{name}, {time}'
FILE_SHEET = '{name}, picture sheet'
FOLDER_STILLS = '{name}, pictures'
SHEET_PART = 'part {start} to {end}'

language.register(__name__)
