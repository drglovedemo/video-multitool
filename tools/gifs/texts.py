"""Texts of GIFs & frames. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by
the code."""
from core import language
from core.language import Plural

TITLE = 'GIFs & frames'
DESCRIPTION = 'Make a GIF, save still pictures or a contact sheet from a video'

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
RATE = '{rate} fps'
OPEN_ANOTHER = 'Open another…'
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
MODES = {'animation': 'Animation', 'stills': 'Stills', 'sheet': 'Sheet'}
MODE_NAME = 'What to make'
MODE_TIPS = {'animation': 'A GIF or an animated WebP of the marked part', 'stills': 'Still pictures as PNG or JPG',
             'sheet': 'One picture with a grid of frames and their times'}
FORMAT = 'Format'
FORMAT_TIPS = {'gif': 'Plays everywhere, 256 colours', 'webp': 'Smaller and with more colours; newer apps only'}
SIZE = 'Size'
SIZE_ORIGINAL = 'Full'
SIZE_TIP = 'The longer side of the picture. It is never made bigger than the video.'
FPS = 'Frames a second'
FPS_TIP = 'Only rates that play at the right speed are offered.'
LOOP = 'Repeat'
LOOPS = {'forever': 'Forever', 'once': 'Once'}
LIMIT = 'Fit under, MB'
LIMIT_HINT = 'no limit'
LIMIT_TIP = 'For example 5 MB or 500 KB. The picture gets smaller until the file fits; empty means no limit.'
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
STOP = 'Stop'
STOPPING = 'Stopping…'
SHOW_FILE = 'Show file'
SHOW_FILES = 'Show files'

# ----- the strip -----
STRIP = 'The video from start to end'
STRIP_HELP = 'Click or drag to go somewhere. Drag an edge of the part to move it. Small lines show where pictures are taken.'
RANGE = '{start} to {end}'
SECONDS = '{seconds} s'
PART_TIP = 'The part: {start} to {end}, {length}'

# ----- jobs, results and the bottom bar -----
JOB_GIF = 'Make a GIF'
JOB_WEBP = 'Make a WebP'
JOB_STILLS = Plural('Save {count} picture', 'Save {count} pictures')
JOB_SHEET = 'Make a contact sheet'
STATUS_ANIMATION = 'Making the {kind}.'
STATUS_AGAIN = 'Too big, making it smaller (try {number}).'
STATUS_STILLS = 'Saving picture {number} of {count}.'
STATUS_SHEET = 'Reading frame {number} of {count} for the sheet.'
DONE_ANIMATION = 'Saved: {size}, {width}×{height}, {length}.'
DONE_STILLS = Plural('{count} picture saved.', '{count} pictures saved.')
DONE_SHEET = 'Contact sheet saved: {size}.'
STOPPED = 'Stopped. Nothing was saved.'
MADE_SMALLER = 'Shrunk to {width}×{height}, {rate} frames a second.'
SMALL_DAMAGE = 'A small damaged spot may show.'
NOTHING_MOVES = 'Nothing moves: a still picture.'
CANNOT_FIT = ('Even at {width}×{height} and {rate} frames a second this is bigger than {limit}. Ask for {smallest} or more.')
CANNOT_FIT_PART = 'Or mark a part of about {seconds} s.'
CHECK_TOO_BIG = 'The file came out at {made}, over the {limit} asked for, so it was not saved.'
CHECK_UNREADABLE = 'The finished file cannot be read back, so it was not saved.'
CHECK_WRONG = 'The finished file is not as long or as big as it should be, so it was not saved. The video may be damaged.'
CANNOT_MAKE = 'Nothing could be made from this part. The video may be damaged or incomplete.'
NO_GIF = 'This copy of ffmpeg cannot make GIFs. Install it again in Settings › Programs.'
NO_WEBP = 'This copy of ffmpeg cannot make WebP. Choose GIF, or install ffmpeg again in Settings › Programs.'
NO_HDR = 'This video is HDR and this copy of ffmpeg cannot turn it into normal colours. Install it again in Settings › Programs.'
NOT_WRITTEN = 'The picture could not be written. Check the output folder in Settings.'
SHEET_TOO_BIG = 'That sheet would be too big to draw. Choose fewer frames.'

# ----- file names -----
FILE_STILL = '{name}, {time}'
FILE_SHEET = '{name}, contact sheet'
FOLDER_STILLS = '{name}, stills'
SHEET_PART = 'part {start} to {end}'

language.register(__name__)
