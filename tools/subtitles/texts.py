"""Texts of Subtitles. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Subtitles'
DESCRIPTION = 'Add, auto-write or save subtitles'
EXPLORER = 'Add subtitles with Video Multitool'

# ----- nothing open -----
DROP_HERE = 'Drop a video here'
DROP_MORE = 'Add its SRT, VTT or ASS file too, or let the app write them.'
CHOOSE_FILE = 'Choose files…'
CHOOSE_TITLE = 'Choose a video and its subtitles'
CHOOSE_WORDS_TITLE = 'Choose subtitle files'
ALL_KINDS = 'Videos and subtitles'
SUBTITLE_FILES = 'Subtitles'
ALL_FILES = 'All files'
OPENING = 'Opening…'
VIDEO_FIRST = 'Add the video first, then its subtitles.'
SOUND_ONLY = '{name} has only sound.'
ONE_AT_A_TIME = 'One video at a time: opened the first.'
NOTHING_FOUND = 'No video or subtitle file in what you added.'

# ----- the list -----
ADD_FILE = 'Add subtitle file…'
OPEN_ANOTHER = 'Open another…'
IN_VIDEO = 'In the video'
FROM_FILE = 'File'
TRACK = 'Track {number}'
NO_TRACKS = 'No subtitles yet: add a file or write them.'
FOUND_BESIDE = Plural('Listed {name}, found next to the video.', 'Listed {count} subtitle files found next to the video.')
READING_TRACK = 'Reading subtitles…'
PICTURES_ONLY = 'Pictures, no text'
MADE_OF_PICTURES = 'These subtitles are pictures, not text (Blu-ray, DVD, TV), so they cannot be used.'
LINES = Plural('{count} line', '{count} lines')
TAKE_OFF = 'Remove from list'
LEFT_OUT = Plural('{count} unreadable piece was left out.', '{count} unreadable pieces were left out.')
READ_AS = 'Letters in the file'
GUESSED = 'Letters guessed. If they look wrong, choose others.'

# ----- what to do -----
HOW = 'What to do'
HOWS = {'put': 'Optional', 'burn': 'Always visible', 'take': 'As a file'}
HOW_NOTES = {'put': 'On or off in the player. Picture and sound unchanged.',
             'burn': 'Part of the picture, seen everywhere. Converts the video; takes a while.',
             'take': 'Saves only a subtitle file.'}
LANGUAGE = 'Language'
NOT_STATED = 'Language not set'
LANGUAGES = {'en': 'English', 'es': 'Spanish', 'pt': 'Portuguese', 'fr': 'French', 'de': 'German', 'it': 'Italian', 'nl': 'Dutch',
             'pl': 'Polish', 'sv': 'Swedish', 'el': 'Greek', 'tr': 'Turkish', 'ru': 'Russian', 'uk': 'Ukrainian', 'ar': 'Arabic',
             'he': 'Hebrew', 'hi': 'Hindi', 'th': 'Thai', 'ja': 'Japanese', 'zh': 'Chinese', 'ko': 'Korean'}
LOOK = 'Look'
LOOKS = {'outline': 'White, black edge', 'box': 'White on a dark box'}
LOOK_OWN = 'As in the file'
SIZE = 'Size'
SIZES = {'small': 'Small', 'medium': 'Medium', 'large': 'Large'}
PLACE = 'Place'
PLACES = {'bottom': 'Bottom', 'top': 'Top'}
KIND = 'File type'
KINDS = {'srt': 'SRT, for every player', 'vtt': 'VTT, for websites', 'ass': 'ASS, with its look'}
ENCODINGS = {'utf-8': 'All languages', 'cp1252': 'Western', 'cp1250': 'Central European', 'cp1251': 'Cyrillic', 'cp1253': 'Greek',
             'cp1254': 'Turkish', 'cp1255': 'Hebrew', 'cp1256': 'Arabic', 'cp874': 'Thai', 'cp932': 'Japanese',
             'gb18030': 'Chinese, simplified', 'big5': 'Chinese, traditional', 'cp949': 'Korean'}
OTHER_ENCODING = 'All languages (UTF-16)'
HDR_NOTE = 'HDR colours become normal ones.'

# ----- the button and what comes of it -----
DO = {'put': 'Add subtitles', 'burn': 'Add subtitles', 'take': 'Save file'}
SAVE = 'Save'
STOP = 'Stop'
STOPPING = 'Stopping…'
OPEN_FIRST = 'Open a video first'
PICK_FIRST = 'Choose text subtitles first'
STATUS = {'put': 'Adding the subtitles…', 'burn': 'Adding the subtitles to the picture…', 'take': 'Saving the subtitles…'}
DONE = 'Saved as {name}.'
STOPPED = 'Stopped. Nothing was saved.'
JOB = {'put': 'Add subtitles', 'burn': 'Add subtitles to the picture', 'take': 'Save subtitles as a file'}
PUT_NAME = '{name} with subtitles'
BURNED_NAME = '{name} with fixed subtitles'
SAID = 'Words'
BEGINS, ENDS = 'Begins', 'Ends'
STILL = 'Picture at the chosen line'
STOPS = 'Ends at {time}'
STOPS_TIP = 'Incomplete file (stopped download?): nothing after {time}.'
PUT_STOPS = 'Incomplete video (stopped download?): it ends at {time}.'

# ----- playing -----
PLAY, PAUSE = 'Play', 'Pause'
PLAY_LINE = 'Play this line'
PLAY_LINE_TIP = 'Plays only the chosen line'
NOW = 'Time'
BAR = 'Video timeline'
BAR_HELP = 'Lighter means words. Click or drag to go there.'

# ----- problems and notes -----
EMPTY_TRACK = 'There is no text in these subtitles.'
VIDEO_CHANGED = 'The video changed after it was opened. Open it again.'
ALL_LATE = 'All lines come after the end of the video: wrong file?'
SOME_LATE = Plural('{count} line after the end of the video was left out.', '{count} lines after the end of the video were left out.')
LOOK_LOST = 'Colours and places left out (this video type). “Always visible” keeps them.'
NO_LETTERS = 'No font for: {letters}  Choose “Optional”, so the player draws them.'
PUT_DIFFERS = 'Not saved: the result did not match the original.'
# ----- lines, corrected -----
CORRECT_HERE = 'Words (double-click to correct)'
EDIT_TIP = 'Double-click or F2. “ / ” = new row; a time is like 1:02.5.'
MOVE = 'Move'
WHOSE = {'all': 'All lines', 'on': 'This line and later', 'chosen': 'Chosen lines'}
WHOSE_NAME = 'Lines to move'
STEPS = {'0.1': '0.1 s', '0.5': '0.5 s', '1': '1 s', '10': '10 s'}
STEP_NAME = 'Move by'
EARLIER, LATER = 'Earlier', 'Later'
ADD_LINE = 'Add line'
ADD_LINE_TIP = 'New line here, or after the one you see'
NO_TIME = '“{text}” is not a time. Use 1:02.5.'
TOO_LATE = 'A line must begin before the video ends ({length}).'
ENDS_TOO_EARLY = 'A line must end after it begins.'
OVERLAPS = 'No gap here: the new line overlaps another.'
SPLIT, DELETE, UNDO = 'Split', 'Delete', 'Undo'
SPLIT_TIP = 'Make two lines of the chosen one'
DELETE_TIP = 'Delete the chosen lines'
UNDO_TIP = 'Undo last change'
CHANGED = 'Unsaved changes.'
ASS_CHANGED = 'Changed. Colours and places left out; “Undo” restores them.'
ALL_DELETED = 'All lines deleted.'
LOSE_TITLE = 'Corrected subtitles'
LOSE_QUESTION = 'Unsaved corrections will be lost. Go on?'
LOSE_YES, LOSE_NO = 'Go on', 'Back'

# ----- by hand -----
BY_HAND_KEY = 'Write them yourself'
BY_HAND_TIP = 'Type your own subtitles or a title'
BY_HAND = 'By hand'
MY_LINES = 'Your lines'
TYPE_IT = 'Type, then Enter. Esc drops the line.'
WRITE_FIRST = 'Go to a moment, then press “Add line”.'

# ----- what a crash left -----
NOT_SAVED_YET = 'Subtitles for {name} were not saved last time.'
BRING_BACK = 'Restore'
BRING_BACK_TIP = 'Opens the video with these lines; nothing is saved yet'
FORGET = 'Discard'
BROUGHT_BACK = 'Restored'

# ----- from speech -----
SPEECH = 'Write from speech…'
SPEECH_TITLE = 'Write from speech'
SPEECH_ABOUT = 'Writes what is said, with the free program Whisper. Video and sound never leave this computer.'
SOUND_TRACK = 'Sound track'
EXACT = 'Accuracy'
EXACTS = {'small': 'Normal', 'turbo': 'More exact, slower'}
SPOKEN = 'Language spoken'
FIND_OUT = 'Detect automatically'
ONLY_SPEECH = 'Skip parts with no speech'
ONLY_SPEECH_NOTE = 'Exact times. Off: catches quiet words, but may invent some.'
FETCH_NOTE = 'One download, {size}, from {hosts}; stays until you remove it.'
HERE_NOTE = 'Whisper is already here. Nothing is downloaded.'
FETCH_AND_WRITE = 'Download {size} and write'
WRITE_NOW = 'Write'
CANCEL = 'Cancel'
REMOVE = 'Remove Whisper'
REMOVE_ONE = '{name}, {size}'
REMOVE_ALL = 'Everything, {size}'
REMOVED = 'Removed.'
AND = '{first} and {second}'
FROM_SPEECH = 'From speech'
BY_COMPUTER = 'By computer, check it'
CHECK_IT = 'Has mistakes, mostly names. Check it before use.'
SPEECH_JOB = 'Write from speech'
FETCHING = 'Downloading Whisper…'
LISTENING = 'Writing down what is said…'
NO_SOUND = 'This video has no sound.'
NOBODY_SPEAKS = 'Nobody seems to speak. If somebody does, turn off “Skip parts with no speech” and try again.'
NOT_FETCHED = 'Whisper is not on this computer yet.'
NO_WHISPER = 'This copy has no Whisper, so it cannot write from speech.'
SPEECH_FAILED = 'Whisper stopped early (error {code}). Try again; if it repeats, remove it and download again.'
NO_ROOM = 'Not enough free space: Whisper needs {size} MB.'
WRONG_FILE = 'The download came damaged or changed and was thrown away. Try later.'
REFUSED = 'The download site has a problem; nothing was downloaded. Try later.'
NOT_REACHED = 'The download broke off; nothing was kept. Check the internet and retry.'
DOES_NOT_START = 'Whisper does not start on this computer, so it was removed.'
FETCHING_NOW = 'Whisper is being downloaded right now. Stop that or wait.'

# ----- the row in the setup window -----
EXTRA_NAME = 'Subtitles from speech (Whisper)'
EXTRA_ABOUT = 'Writes what is said in a video. Runs on this computer; videos are never sent.'
EXTRA_PUBLISHER = 'OpenAI and the makers of whisper.cpp'
EXTRA_LATER = 'Not installed. Also available later on the Subtitles page.'
language.register(__name__)
