"""Texts of Subtitles. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Subtitles'
DESCRIPTION = 'Put subtitles into a video, burn them in or take them out'

# ----- nothing open -----
DROP_HERE = 'Drop a video here'
DROP_MORE = 'Its subtitles too, if you have them as a file: SRT, VTT or ASS.'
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
NO_TRACKS = 'This video has no subtitles inside. Add a subtitle file.'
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
JOB = {'put': 'Subtitles into {name}', 'burn': 'Burn subtitles into {name}', 'take': 'Subtitles out of {name}'}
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
language.register(__name__)
