"""Texts of Convert. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Convert'
DESCRIPTION = 'Make videos smaller or change their format'
EXPLORER = 'Convert with Video Multitool'

# ----- the command line -----
PRESETS = {'smaller': 'Smaller', 'phone': 'Phone', 'discord': 'Discord', 'tv': 'TV', 'custom': 'Custom'}
PRESET_TIPS = {
    'smaller': 'The best picture in the size you give',
    'phone': 'Plays on any phone, also old ones',
    'discord': 'Fits your Discord limit',
    'tv': 'For a USB stick in a TV',
    'custom': 'Choose everything yourself, or save only the sound'}
FIT_UNDER = 'Fit under'
FIT_NAME = 'Largest size of each video'
FIT_WRONG = 'Give a size such as 100 MB or 1.5 GB.'
AS = 'as'
SOUND_AS = 'Only sound, as'
FIT_USUAL = 'Usual sizes'
FIT_SIZES = {'email': '{size}, for an e-mail', 'usual': '{size}'}
FIT_TIPS = {'email': 'Fits with Gmail and with Outlook'}
# (up to the comma: on the button)
SOUND_FORMATS = {'mp3': 'MP3, only the sound', 'm4a': 'M4A, only the sound', 'opus': 'Opus, only the sound', 'flac': 'FLAC, only the sound',
                 'wav': 'WAV, only the sound'}
SOUND_FORMAT_TIPS = {'mp3': 'Plays everywhere', 'm4a': 'Copied from most videos, same quality',
                     'opus': 'Smallest; newer devices only', 'flac': 'Nothing lost, half the size of WAV',
                     'wav': 'Nothing lost; for editing'}
SOUND_QUALITIES = {'high': 'High', 'good': 'Good', 'small': 'Small file'}
SOUND_QUALITY_SHORT = {'small': 'Small'}
KBPS = 'about {count} kbit/s'
PHONE_WORDS = 'Full HD, 30 frames per second, MP4'
TV_WORDS = 'Full HD, 60 frames per second, MP4'
DISCORD_NAMES = {'free': '{size}, free account', 'basic': '{size}, Nitro Basic', 'nitro': '{size}, Nitro',
                 'boosted_50': '{size}, boosted server (level 2)', 'boosted_100': '{size}, boosted server (level 3)'}
DISCORD_TIP = 'Discord’s limits as of {date}'
QUALITY = 'Quality'
QUALITIES = {'same': 'As it is (same quality)', 'high': 'High', 'good': 'Good', 'small': 'Small file'}
QUALITY_SHORT = {'same': 'As it is'}           # on the button, where room is short
QUALITY_TIPS = {'same': 'Quick: the picture is copied'}
FORMATS = {'mp4': 'MP4', 'mkv': 'MKV', 'webm': 'WebM', 'mov': 'MOV'}
FORMAT_TIPS = {'mp4': 'Plays almost everywhere', 'mkv': 'Holds everything; not for every phone or TV',
               'webm': 'For web pages', 'mov': 'For Apple programs'}
FORMAT = 'Format'
MORE_OPTIONS = 'More options'
FEWER_OPTIONS = 'Fewer options'
CONVERT = 'Convert'
CONVERT_SHORT = 'Convert {count}'               # where there is no room for "Convert 3 videos"
STOP = 'Stop'
STOPPING = 'Stopping…'
NOTHING_TO_DO = 'Add videos first'

# ----- more options -----
SIZE = 'Picture size'
SIZES = {'same': 'Same size', '2160': '4K at most', '1440': '1440p at most', '1080': 'Full HD at most',
         '720': '720p at most', '480': '480p at most'}
RATE = 'Frames per second'
RATES = {'same': 'Same', '60': '60 at most', '30': '30 at most', '24': '24 at most'}
CODEC = 'Video type'
CODECS = {'h264': 'H.264', 'hevc': 'H.265', 'av1': 'AV1', 'vp9': 'VP9'}
CODEC_TIPS = {'h264': 'Plays everywhere', 'hevc': 'Smaller; newer devices only',
              'av1': 'Smallest; slow, new devices only', 'vp9': 'For web pages; slow'}
CODEC_MISSING = 'Not possible on this computer'
SOUND = 'Sound'
SOUNDS = {'small': 'Normal', 'high': 'High quality', 'copy': 'As it is', 'none': 'No sound'}
SOUND_SMALLER = {'small': 'Normal', 'high': 'High quality', 'none': 'No sound'}
SOUND_ON_OFF = {'small': 'With sound', 'none': 'No sound'}
SOUND_NAMES = {'smaller': SOUND_SMALLER, 'phone': SOUND_ON_OFF, 'discord': SOUND_ON_OFF, 'tv': SOUND_ON_OFF, 'custom': SOUNDS}
SOUND_SMALLER_TIPS = {'high': 'Used when it fits'}
GRAPHICS_CARD = 'Use the graphics card'
GRAPHICS_CARD_TIP = 'Much faster, slightly less good picture'
GRAPHICS_CARD_NONE = 'No graphics card here can make this kind of video'
GRAPHICS_CARD_LOOKING = 'Checking the graphics card…'
BESIDE = 'Save next to the originals'
BESIDE_TIP = 'The originals stay. A name that is taken gets “ (1)”.'
BESIDE_ON = 'Saved next to the originals'
FOLDERS = 'Keep folders'
FOLDERS_TIP = 'The same folders inside the output folder'
BESIDE_CANNOT = 'Its folder takes no new files. Switch off “Save next to the originals”.'
BESIDE_NO_ROOM = 'Too little free space on the drive of the original.'
BESIDE_NOT = 'The new video is in the output folder, because it could not be saved next to the original.'

# ----- the list -----
COUNT = Plural('{count} video, {size}', '{count} videos, {size}')
COUNT_CHOSEN = '{count} of {total} selected, {size}'
LIST_NAME = 'Videos'
ADD_FILES = 'Add files…'
ADD_FOLDER = 'Add folder…'
CLEAR = 'Clear list'
REMOVE_KEY = 'Remove the selected videos from the list'
CHOOSE_ALL = 'Select all videos'
CLEAR_TIP = 'The files stay. {keys} brings the list back.'
TAKEN_OFF = Plural('{count} video removed from the list. {keys} brings it back.', '{count} videos removed from the list. {keys} brings them back.')
CHOOSE_TITLE = 'Choose videos'
CHOOSE_FOLDER_TITLE = 'Choose a folder with videos'
VIDEO_FILES = 'Videos'
ALL_FILES = 'All files'
DROP_HERE = 'Drop videos here'
CHOOSE_FILES = 'Choose files…'
CHOOSE_FOLDER = 'Choose folder…'

READING = 'Reading'
READY = 'Ready'
WAITING = 'Waiting'
DONE = 'Done'
FAILED = 'Failed'
STOPPED = 'Stopped'
SOUND_ONLY = 'There is no picture in this file, only sound.'
TO = 'to'
SHOW_FILE = 'Show file'
PLAY = 'Play'
CONVERT_AGAIN = 'Convert again'
RESULTS = Plural('{count} done: {before} to {after}, {change}', '{count} done: {before} to {after}, {change}')
TRY_AGAIN = 'Try again'
CHOOSE_FILE = 'Choose file…'
TAKE_OFF = 'Remove from the list'
TAKE_OFF_WORKING = 'Stop and remove from the list'
NOTES = 'Different from the original'
AFTER = 'about {size} after'
COPIED = 'copied, same quality'
SAVE_UP_TO = 'Save up to {time}'
SAVED_UP_TO = 'Saved up to {time}. After that the original is damaged.'
OTHER_FILE = 'Choose another file…'
DETAILS_TITLE = 'Details'
DETAILS_LINE = '{name}: {state}'
DETAILS_ORIGINAL = 'Original: {facts}'
DETAILS_MADE = 'New file: {facts}'
DETAILS_EXPECTED = 'Expected: {facts}'
SHOW_ORIGINAL = 'Show the original'
ROW_NAME = '{name}, {state}'
ROW_PERCENT = '{percent}%'

# ----- what a crash left undone -----
LEFT_ALL = Plural('Last time {count} video was not finished.', 'Last time {count} videos were not finished.')
LEFT_SOME = Plural('Last time {count} of {total} videos was not finished.', 'Last time {count} of {total} videos were not finished.')
PUT_BACK = Plural('Bring it back', 'Bring them back')
PUT_BACK_TIP = 'With the same choices. Nothing starts by itself.'
FORGET = 'No, thanks'

# ----- jobs and the bottom bar -----
JOB_ADD = 'Add videos'
JOB_CONVERT = Plural('Convert {count} video', 'Convert {count} videos')
STATUS_ONE = 'Converting.'
STATUS_MANY = 'Converting {number} of {count}.'
SUMMARY = Plural('{count} video converted.', '{count} videos converted.')
SUMMARY_FAILED = '{done} converted, {failed} failed. The list says why.'
SUMMARY_ELSEWHERE = Plural('{count} is in the output folder, not next to its original.',
                           '{count} are in the output folder, not next to their originals.')

language.register(__name__)
