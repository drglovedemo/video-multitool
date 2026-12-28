"""Texts of Subtitles. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Subtitles'
DESCRIPTION = 'Add subtitles to a video, save them as a file, or let the app write them'

# ----- nothing open -----
DROP_HERE = 'Drop a video here'
DROP_MORE = 'Its subtitles too, if you have them as a file: SRT, VTT or ASS. Without any, the app can write down what is said.'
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
NO_TRACKS = 'This video has no subtitles yet. Add a file, let the app write down what is said, or write them yourself.'
FOUND_BESIDE = Plural('{name} is next to this video, so it is on the list.',
                      '{count} subtitle files are next to this video, so they are on the list.')
READING_TRACK = 'Reading the subtitles…'
PICTURES_ONLY = 'Pictures, no text'
MADE_OF_PICTURES = ('These subtitles are pictures, not text, as on Blu-ray, DVD and TV. They cannot be turned into text or '
                    'used here.')
LINES = Plural('{count} line', '{count} lines')
TAKE_OFF = 'Remove from the list'
LEFT_OUT = Plural('{count} piece of the file could not be '
                  'understood and was left out.', '{count} pieces of the file could not be understood and were left out.')
READ_AS = 'Letters in the file'
GUESSED = 'The file does not say which letters it uses. If they look wrong, choose others.'

# ----- what to do -----
HOW = 'What to do'
HOWS = {'put': 'Optional', 'burn': 'Always visible', 'take': 'As a file'}
HOW_NOTES = {'put': 'Can be switched on and off in the player. Picture and sound stay as they are.',
             'burn': 'They become part of the picture, on every phone and site. The video is converted, which takes a while.',
             'take': 'Saves only the subtitles, as a file of their own.'}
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
HDR_NOTE = 'This video has HDR colours. With these subtitles it gets normal ones, which look right on every screen.'

# ----- the button and what comes of it -----
DO = {'put': 'Add subtitles', 'burn': 'Add subtitles', 'take': 'Save file'}
SAVE = 'Save'
STOP = 'Stop'
STOPPING = 'Stopping…'
OPEN_FIRST = 'Open a video first'
PICK_FIRST = 'Choose text subtitles first'
STATUS = {'put': 'Adding the subtitles…', 'burn': 'Adding the subtitles to the picture…', 'take': 'Saving the subtitles…'}
DONE = 'Saved as {name}'
STOPPED = 'Stopped. Nothing was saved.'
JOB = {'put': 'Add subtitles', 'burn': 'Add subtitles to the picture', 'take': 'Save subtitles as a file'}
PUT_NAME = '{name} with subtitles'
BURNED_NAME = '{name} with fixed subtitles'
SAID = 'Words'
BEGINS, ENDS = 'Begins', 'Ends'
STILL = 'The picture at the chosen line'
STOPS = 'Ends at {time}'
STOPS_TIP = 'This file is not complete, as when a download stopped: there is nothing to see after {time}.'
PUT_STOPS = 'This video is not complete, as when a download stopped: it ends at {time}.'

# ----- playing -----
PLAY, PAUSE = 'Play', 'Pause'
PLAY_LINE = 'Play this line'
PLAY_LINE_TIP = 'From the beginning of the chosen line to its end'
NOW = 'Where the video is now'
BAR = 'The whole video'
BAR_HELP = 'Lighter where there are words. Click or drag to go there.'

# ----- problems and notes -----
EMPTY_TRACK = 'There is no text in these subtitles.'
VIDEO_CHANGED = 'The video changed after it was opened. Open it again.'
ALL_LATE = 'All these subtitles come after the end of the video. They probably belong to another one.'
SOME_LATE = Plural('{count} line comes after the end of the video and was left out.',
                   '{count} lines come after the end of the video and were left out.')
LOOK_LOST = ('This kind of video holds only plain subtitles, so their colours and places were left out. Choose “Always '
             'visible” to keep them.')
NO_LETTERS = ('The app has no font for these letters, so it cannot draw them: {letters}  Choose “Optional” instead: then the '
              'player draws them.')
PUT_DIFFERS = 'The finished video did not match the original in every detail, so it was not saved.'
# ----- lines, corrected -----
CORRECT_HERE = 'Words (double-click a line to correct it)'
EDIT_TIP = 'Double-click words or a time, or press F2. “ / ” begins a new row; a time looks like 1:02.5.'
MOVE = 'Move'
WHOSE = {'all': 'All lines', 'on': 'This line and later', 'chosen': 'Chosen lines'}
WHOSE_NAME = 'Which lines are moved'
STEPS = {'0.1': '0.1 s', '0.5': '0.5 s', '1': '1 s', '10': '10 s'}
STEP_NAME = 'How far they are moved'
EARLIER, LATER = 'Earlier', 'Later'
ADD_LINE = 'Add line'
ADD_LINE_TIP = 'A new line at this moment, or after the line you see'
NO_TIME = '“{text}” is not a time. Write it like 1:02.5.'
TOO_LATE = 'The video ends at {length}. A line has to begin before that.'
ENDS_TOO_EARLY = 'A line has to end after it begins.'
OVERLAPS = 'There is no gap here, so the new line shows together with another one.'
SPLIT, DELETE, UNDO = 'Split', 'Delete', 'Undo'
SPLIT_TIP = 'Make two lines of the chosen one'
DELETE_TIP = 'Delete the chosen lines'
UNDO_TIP = 'Undo the last change'
CHANGED = 'Changed, but not saved yet.'
ASS_CHANGED = 'Changed. The colours and places of this file were left out; “Undo” brings them back.'
ALL_DELETED = 'All lines are deleted.'
LOSE_TITLE = 'Corrected subtitles'
LOSE_QUESTION = 'The corrected subtitles are not saved yet. Go on without them?'
LOSE_YES, LOSE_NO = 'Go on', 'Back'

# ----- by hand -----
BY_HAND_KEY = 'Write them yourself'
BY_HAND_TIP = 'Lines you type: subtitles, or a title'
BY_HAND = 'By hand'
MY_LINES = 'Your lines'
TYPE_IT = 'Type the words and press Enter. Esc drops the line.'
WRITE_FIRST = 'Go to a moment in the video, then press “Add line”.'

# ----- what a crash left -----
NOT_SAVED_YET = 'The subtitles for {name} were not saved last time.'
BRING_BACK = 'Bring them back'
BRING_BACK_TIP = 'Opens the video with these lines. Nothing is saved until you do it'
FORGET = 'No, thanks'
BROUGHT_BACK = 'Brought back'

# ----- from speech -----
SPEECH = 'Write from speech…'
SPEECH_TITLE = 'Write from speech'
SPEECH_ABOUT = ('Writes down what is said in the video, with a free helper program called Whisper. This happens on this '
                'computer: the video and its sound never leave it.')
SOUND_TRACK = 'Sound track'
EXACT = 'How exact'
EXACTS = {'small': 'Normal', 'turbo': 'More exact, slower'}
SPOKEN = 'Language spoken'
FIND_OUT = 'Detect automatically'
ONLY_SPEECH = 'Skip the parts where nobody speaks'
ONLY_SPEECH_NOTE = 'Gives exact times. Turn it off only if quiet words are missing: words nobody said can then appear.'
FETCH_NOTE = 'Whisper is downloaded once, {size}, from {hosts}. It stays until you remove it.'
HERE_NOTE = 'Whisper is already on this computer. Nothing is downloaded.'
FETCH_AND_WRITE = 'Download {size} and write'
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
FETCHING = 'Downloading Whisper…'
LISTENING = 'Writing down what is said…'
NO_SOUND = 'This video has no sound.'
NOBODY_SPEAKS = ('Nobody seems to speak in this video. If somebody does, turn off “Skip the parts where nobody speaks” and '
                 'try again.')
NOT_FETCHED = 'Whisper is not on this computer yet.'
NO_WHISPER = 'This copy of the app came without Whisper, so it cannot write from speech.'
SPEECH_FAILED = ('Whisper stopped before it was done (error {code}). Try again; if it happens again, remove Whisper and '
                 'download it again.')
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
