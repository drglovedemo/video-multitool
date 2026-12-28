"""Texts of Subtitles. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Subtitles'
DESCRIPTION = 'Put subtitles into a video, burn them in or take them out'

# ----- nothing open -----
DROP_HERE = 'Drop a video here'
DROP_MORE = 'Its subtitles too, if you have them as a file: SRT, VTT or ASS. Without any, the app can write them from speech.'
CHOOSE_FILE = 'Choose files…'
CHOOSE_TITLE = 'Choose a video and its subtitles'
CHOOSE_WORDS_TITLE = 'Choose subtitle files'
ALL_KINDS = 'Videos and subtitles'
SUBTITLE_FILES = 'Subtitles'
ALL_FILES = 'All files'
OPENING = 'Opening…'
VIDEO_FIRST = 'Add the video first, then its subtitles.'
SOUND_ONLY = 'There is no picture in {name}, only sound.'
ONE_AT_A_TIME = 'Subtitles works on one video at a time. The first one was opened.'
NOTHING_FOUND = 'There is no video and no subtitle file in what you added.'

# ----- the list -----
ADD_FILE = 'Add subtitle file…'
OPEN_ANOTHER = 'Open another…'
IN_VIDEO = 'In the video'
FROM_FILE = 'File'
TRACK = 'Track {number}'
NO_TRACKS = 'This video has no subtitles inside. Add a subtitle file, or write them from speech.'
READING_TRACK = 'Reading the subtitles…'
PICTURES_ONLY = 'Pictures, no text'
MADE_OF_PICTURES = ('These subtitles are pictures, not text (Blu-ray, DVD and TV work like that). They cannot be turned into text '
                    'or used here.')
LINES = Plural('{count} line', '{count} lines')
TAKE_OFF = 'Take off the list'
LEFT_OUT = Plural('{count} piece of the file made no sense and was left out.', '{count} pieces of the file made no sense and were left out.')
READ_AS = 'Letters read as'
GUESSED = 'The file does not say how its letters are stored. This is the likely one: if letters look wrong, choose another.'

# ----- what to do -----
HOW = 'What to do'
HOWS = {'put': 'Put in', 'burn': 'Burn in', 'take': 'Take out'}
HOW_NOTES = {'put': 'Can be switched on and off in the player. Picture and sound stay as they are.',
             'burn': 'Always visible, on every phone and site. The video is converted, which takes a while.',
             'take': 'Saves the subtitles as a file beside your other files.'}
LANGUAGE = 'Language'
NOT_STATED = 'Not stated'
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
ENCODINGS = {'utf-8': 'Modern (UTF-8)', 'cp1252': 'Western', 'cp1250': 'Central European', 'cp1251': 'Cyrillic', 'cp1253': 'Greek',
             'cp1254': 'Turkish', 'cp1255': 'Hebrew', 'cp1256': 'Arabic', 'cp874': 'Thai', 'cp932': 'Japanese',
             'gb18030': 'Chinese, simplified', 'big5': 'Chinese, traditional', 'cp949': 'Korean'}
OTHER_ENCODING = 'Modern (UTF-16)'
HDR_NOTE = 'This is an HDR video. Burned in, it gets normal colours, which look right on every screen.'

# ----- the button and what comes of it -----
DO = {'put': 'Put them in', 'burn': 'Burn them in', 'take': 'Save the file'}
STOP = 'Stop'
STOPPING = 'Stopping…'
OPEN_FIRST = 'Open a video first'
PICK_FIRST = 'Choose text subtitles first'
STATUS = {'put': 'Putting the subtitles in…', 'burn': 'Burning the subtitles in…', 'take': 'Saving the subtitles…'}
DONE = 'Saved as {name}'
STOPPED = 'Stopped. Nothing was saved.'
SHOW_FILE = 'Show file'
JOB = {'put': 'Put subtitles in', 'burn': 'Burn subtitles in', 'take': 'Take subtitles out'}
PUT_NAME = '{name} with subtitles'
BURNED_NAME = '{name} burned in'
WHEN, SAID = 'Time', 'Words'
STILL = 'The picture at the chosen line'

# ----- problems and notes -----
NOT_SUBTITLES = '{name} cannot be read as subtitles. Subtitles can open SRT, VTT and ASS files.'
EMPTY_FILE = '{name} is empty.'
EMPTY_TRACK = 'There is no text in these subtitles.'
VIDEO_CHANGED = 'The video changed after it was opened. Open it again.'
ALL_LATE = 'All these subtitles come after the end of the video. They probably belong to another one.'
SOME_LATE = Plural('{count} line comes after the end of the video and was left out.',
                   '{count} lines come after the end of the video and were left out.')
LOOK_LOST = 'This kind of video holds only plain subtitles, so their colours and places were left out. Burn them in to keep the look.'
NO_LETTERS = ('The app brings no font for these letters, so it cannot burn them in: {letters}  '
              'Put the subtitles in instead: then the player draws them.')
PUT_DIFFERS = 'The finished video did not match the original in every detail, so it was not saved.'
# ----- lines, corrected -----
CORRECT_HERE = 'Words (double-click a line to correct it)'
EDIT_TIP = 'Double-click a line or press F2. " / " stands for a new row.'
MOVE = 'Move'
WHOSE = {'all': 'All lines', 'on': 'This line and later', 'chosen': 'Chosen lines'}
WHOSE_NAME = 'Which lines are moved'
STEPS = {'0.1': '0.1 s', '0.5': '0.5 s', '1': '1 s', '10': '10 s'}
STEP_NAME = 'How far they are moved'
EARLIER, LATER = 'Earlier', 'Later'
SPLIT, DELETE, UNDO = 'Split', 'Delete', 'Undo'
SPLIT_TIP = 'Make two lines of the chosen one'
DELETE_TIP = 'Delete the chosen lines'
UNDO_TIP = 'Take back the last change'
CHANGED = 'Changed. Nothing is saved until you put them in, burn them in or save the file.'
ASS_CHANGED = 'Changed. The colours and places of this file were dropped; "Undo" brings them back.'
ALL_DELETED = 'All lines are deleted.'
LOSE_TITLE = 'Corrected subtitles'
LOSE_QUESTION = 'The corrected subtitles are not saved yet. Go on without them?'
LOSE_YES, LOSE_NO = 'Go on', 'Back'

# ----- from speech -----
SPEECH = 'Write from speech…'
SPEECH_TITLE = 'Write from speech'
SPEECH_ABOUT = ('Writes down what is said in the video, with Whisper. This happens on this computer: no video and no sound ever '
                'leaves it.')
FIRST_TRACK = 'This video has {count} sound tracks. Only the first one is listened to.'
EXACT = 'How exact'
EXACTS = {'small': 'Normal', 'turbo': 'More exact, slower'}
SPOKEN = 'Language spoken'
FIND_OUT = 'Find out'
ONLY_SPEECH = 'Listen only where somebody speaks'
ONLY_SPEECH_NOTE = 'Gives exact times. Turn it off only if quiet words are missing: words nobody said can then appear.'
FETCH_NOTE = 'Whisper is fetched once, {size}, from {hosts}. It stays until you remove it.'
HERE_NOTE = 'Whisper is already on this computer. Nothing is fetched.'
FETCH_AND_WRITE = 'Fetch {size} and write'
WRITE_NOW = 'Write'
CANCEL = 'Cancel'
REMOVE = 'Remove Whisper'
REMOVE_ONE = '{name}, {size}'
REMOVE_ALL = 'Everything, {size}'
REMOVED = 'Removed.'
AND = '{first} and {second}'
FROM_SPEECH = 'From speech'
BY_COMPUTER = 'Written by the computer, check it'
CHECK_IT = 'It makes mistakes, most of all with names. Read it before you use it.'
SPEECH_JOB = 'Write from speech'
FETCHING = 'Fetching Whisper…'
LISTENING = 'Writing down what is said…'
NO_SOUND = 'This video has no sound.'
NOBODY_SPEAKS = 'Nobody seems to speak in this video. If somebody does, turn off "Listen only where somebody speaks" and try again.'
NOT_FETCHED = 'Whisper is not on this computer yet.'
NO_WHISPER = 'This copy of the app came without Whisper, so it cannot write from speech.'
SPEECH_FAILED = 'Whisper stopped before it was done (code {code}). Try again; if it happens again, remove Whisper and fetch it anew.'
NO_ROOM = 'There is not enough free space for Whisper: it needs {size} MB.'
WRONG_FILE = 'The download arrived damaged or changed, so it was thrown away. Try again later.'
REFUSED = 'The download site has a problem right now, so nothing was downloaded. Try again in a while.'
NOT_REACHED = 'The download broke off. Check the internet connection, then try again. Nothing was kept.'
DOES_NOT_START = 'Whisper was downloaded but does not start on this computer, so it was removed again.'
FETCHING_NOW = 'Whisper is being downloaded right now. Stop that first, or wait until it is done.'

# ----- the row in the setup window -----
EXTRA_NAME = 'Subtitles from speech (Whisper)'
EXTRA_ABOUT = 'Writes down what people say in a video. It works on this computer: your videos are not sent anywhere.'
EXTRA_PUBLISHER = 'OpenAI and the makers of whisper.cpp'
EXTRA_LATER = 'Not installed. You can also get it later, on the Subtitles page.'
language.register(__name__)
