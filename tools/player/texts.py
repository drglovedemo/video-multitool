"""Texts of the Player. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Player'
DESCRIPTION = 'Watch videos and listen to music'

# ----- nothing open -----
DROP_HERE = 'Drop videos or music here'
CHOOSE_FILES = 'Choose files…'
CHOOSE_FOLDER = 'Choose folder…'
CHOOSE_TITLE = 'Choose videos or music'
CHOOSE_FOLDER_TITLE = 'Choose a folder with videos or music'
MEDIA_FILES = 'Videos and music'
ALL_FILES = 'All files'
ADDING = 'Adding files'
BRING_BACK = 'Bring the queue back'
NO_PHOTOS = 'Photos cannot be played here.'
LIST_LEFT_OUT = Plural('{count} line of the playlist was left out: only files on this computer can be played.',
                       '{count} lines of the playlist were left out: only files on this computer can be played.')
LIST_MISSING = Plural('{count} file of the playlist is no longer where it was.', '{count} files of the playlist are no longer where they were.')

# ----- in the picture's place -----
OPENING = 'Opening…'
CHOOSE_ONE = 'Double-click a video in the queue to play it.'
ONLY_SOUND = 'This file has sound only.'
IN_SMALL_WINDOW = 'The picture is in the small window.'

# ----- what is wrong -----
GONE = '“{name}” is no longer where it was. Put it back, or remove it from the queue.'
UNREADABLE = '“{name}” could not be read. Check that the drive is connected.'
CANNOT_PLAY = '“{name}” cannot be played here: its format is too unusual. Convert it to a common one and it will play.'
CANNOT_PLAY_AV1 = 'This computer cannot play AV1 videos. Convert makes a copy that plays.'
TO_CONVERT = 'Send to Convert'
ROW_GONE = 'Not found'
ROW_PROBLEM = 'Cannot be played'

# ----- above the picture -----
SMALL_WINDOW = 'Small window'
SMALL_TIP = 'A small picture that stays on top of the other windows'
FULL_SCREEN = 'Full screen'
LEAVE_FULL_SCREEN = 'Leave full screen'
LEAVE_TIP = 'Leave full screen (Esc)'
BACK_TO_APP = 'Back to the app'
CLOSE = 'Close'
FROM_START = 'From the start'
FROM_START_TIP = 'It started where you stopped last time, at {time}'
FROM = 'From {time}'
COPY_PICTURE = 'Copy picture'
COPIED = 'The picture was copied.'
NOT_COPIED = 'The picture could not be copied.'
CHAPTERS = 'Chapters'
CHAPTER = 'Chapter {number}'
CHAPTER_LINE = '{time}  {name}'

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
SPEED_KEPT = 'Playing at {speed}, as last time.'
SAID_VOLUME = 'Volume {percent}%'
SAID_TRACK = '{what}: {name}'
SOUND = 'Sound'
SOUND_TIP = 'Which sound track you hear'
ONE_SOUND = 'This file has only one sound track'
NO_SOUND = 'This file has no sound'
SUBTITLES = 'Subtitles'
SUBTITLES_TIP = 'Subtitles in the video, or in a file next to it'
NO_SUBTITLES = 'There are none in this video or next to it. You can choose a subtitle file.'
SOUND_HAS_NONE = 'A file with only sound has no subtitles'
CHOOSE_WORDS = 'Subtitle file…'
CHOOSE_WORDS_TITLE = 'Choose a subtitle file'
WORDS_FILES = 'Subtitles'
WORDS_FILE = '{language} (file)'
WORDS_ADDED = 'Subtitles added: {name}'
WORDS_ADDED_MANY = Plural('{count} subtitle file added.', '{count} subtitle files added.')
WORDS_FIT_NONE = 'The subtitles were not added: no video has the same name.'
WORDS_NEED_VIDEO = 'Open a video first. Then drop its subtitles here.'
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
CLEARED = 'The queue is empty. {keys} brings it back.'
UNDO = 'Undo a change of the queue'
REDO = 'Redo it'
SORT = 'Sort by name'
FIND = 'Search the queue'
NOT_FOUND = 'No file with this name.'
FOLDER = 'Go on with the rest of the folder'
FOLDER_TIP = 'After the last file, play the next one of its folder'
MEDIA_KEYS = 'Use the keyboard’s media keys'
MEDIA_KEYS_TIP = 'The Play, Next and Previous keys work here, also while you use another app'
SLEEP = 'Sleep timer'
SLEEP_MINUTES = Plural('{count} minute', '{count} minutes')
SLEEP_FILE = 'After this file'
SLEEP_OFF = 'Off'
STOPS_IN = Plural('Stops in {count} minute', 'Stops in {count} minutes')
STOPS_AFTER = 'Stops after this file'
KEEPS = 'Next time you open the app, only the {count} files around the open one are still here'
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
KEEP_PRESET = 'Save as…'
PRESET_NAME = 'Name for these settings'
SAVE = 'Save'
REMOVE_PRESET = 'Remove “{name}”'
PRESET_TAKEN = '“{name}” is already the name of a ready-made preset. Choose another name.'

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
KEY_START = 'To the start'
KEY_END = 'To the last seconds'
KEY_PART = 'To 0%, 10%, 20%… 90% of the file'
KEY_CHAPTER_BACK = 'Previous chapter'
KEY_CHAPTER_ON = 'Next chapter'
KEY_LEAVE = 'Leave full screen or the small window'

language.register(__name__)
