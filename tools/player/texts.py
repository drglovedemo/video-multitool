"""Texts of the Player. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Player'
DESCRIPTION = 'Watch videos and listen to music'

# ----- nothing open -----
DROP_HERE = 'Drop videos here'
CHOOSE_FILES = 'Choose files…'
CHOOSE_FOLDER = 'Choose folder…'
CHOOSE_TITLE = 'Choose videos or music'
CHOOSE_FOLDER_TITLE = 'Choose a folder with videos or music'
MEDIA_FILES = 'Videos and music'
ALL_FILES = 'All files'
ADDING = 'Adding files'

# ----- in the picture's place -----
OPENING = 'Opening…'
CHOOSE_ONE = 'Double-click a video in the queue to play it.'
ONLY_SOUND = 'This file has sound only.'
IN_SMALL_WINDOW = 'The picture is in the small window.'

# ----- what is wrong -----
GONE = '“{name}” is no longer where it was. Put it back, or remove it from the queue.'
UNREADABLE = '“{name}” could not be read. Check that the drive is connected.'
CANNOT_PLAY = '“{name}” cannot be played here: its format is too unusual. Convert it to a common one and it will play.'
TO_CONVERT = 'Send to Convert'
ROW_GONE = 'Not found'
ROW_PROBLEM = 'Cannot be played'

# ----- above the picture -----
SMALL_WINDOW = 'Small window'
SMALL_TIP = 'A small picture that stays on top of the other windows'
FULL_SCREEN = 'Full screen'
LEAVE_FULL_SCREEN = 'Leave full screen'
BACK_TO_APP = 'Back to the app'
CLOSE = 'Close'

# ----- the line of controls -----
NOW = 'Time played'
LENGTH = 'Length'
STRIP = 'The video from start to end'
STRIP_HELP = 'Click or drag to go to a moment.'
PLAY = 'Play'
PAUSE = 'Pause'
PREVIOUS = 'Previous file'
NEXT = 'Next file'
VOLUME = 'Volume'
MUTE = 'Sound off'
UNMUTE = 'Sound on'
MUTED = 'Muted'
SPEED = 'Speed'
SOUND = 'Sound'
SOUND_TIP = 'Which sound track you hear'
ONE_SOUND = 'This file has only one sound track'
NO_SOUND = 'This file has no sound'
SUBTITLES = 'Subtitles'
SUBTITLES_TIP = 'Subtitles that are in the file'
NO_SUBTITLES = 'This file has no subtitles in it'
SUBTITLES_OFF = 'Off'
PICTURE_SUBTITLES = 'These subtitles are pictures, not text, and cannot be shown here'
TRACK = 'Track {number}'
NOTHING_OPEN = 'Nothing is open'

# ----- the queue -----
QUEUE = 'Queue'
ADD = 'Add…'
MORE = 'More for the queue'
SHUFFLE = 'Shuffle'
REPEAT_ALL = 'Repeat the queue'
REPEAT_ONE = 'Repeat this file'
CLEAR = 'Clear the queue'
QUEUE_HELP = 'Double-click plays a file. Drag files to change their order.'
PLAYING = 'Playing'
PAUSED = 'Paused'
PLAY_NOW = 'Play'
PLAY_NEXT = 'Play next'
MOVE_UP = 'Move up'
MOVE_DOWN = 'Move down'
REMOVE = 'Remove from the queue'
SHOW_FILE = 'Show file'
ROW_NAME = '{name}, {state}'

# ----- the equalizer -----
EQUALIZER = 'Equalizer'
PRESET = 'Preset'
PRESETS = {'flat': 'Flat', 'voices': 'Clear voices', 'bass': 'More bass', 'treble': 'More treble', 'night': 'Quiet night',
           'own': 'Your own'}
BAND = 'Tones around {hertz} Hz'
EQUALIZER_NOTE = 'When you raise a band, the rest gets a little quieter, so nothing sounds distorted.'
NO_EQUALIZER = 'The equalizer cannot be used on this computer.'
BACK_TO_QUEUE = 'Show the queue'

# ----- keys -----
KEY_BACK = Plural('{count} second back', '{count} seconds back')
KEY_ON = Plural('{count} second on', '{count} seconds on')
KEY_FRAME_BACK = 'One frame back'
KEY_FRAME_ON = 'One frame on'
KEY_LOUDER = 'Louder'
KEY_QUIETER = 'Quieter'
KEY_FASTER = 'Faster'
KEY_SLOWER = 'Slower'
KEY_SUBTITLES = 'Next subtitles'
KEY_SOUND = 'Next sound track'
KEY_LEAVE = 'Leave full screen or the small window'

language.register(__name__)
