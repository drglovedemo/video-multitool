"""English texts of the Song to video page. Spanish: texts_es_mx.py."""
from core import language
from core.language import Plural

TITLE = 'Song to video'
DESCRIPTION = 'Make videos from songs and pictures'
EXPLORER = 'Make a song video with Video Multitool'

# ----- nothing here yet -----
DROP_HERE = 'Drop songs and pictures here'
DROP_NOTE = 'One video per song. Without pictures, its cover is used.'
CHOOSE_FILES = 'Choose files…'
CHOOSE_TITLE = 'Choose songs and pictures'
CHOOSE_PICTURES_TITLE = 'Choose pictures'
SONGS_AND_PICTURES = 'Songs and pictures'
SONGS = 'Songs'
PICTURES = 'Pictures'
ALL_FILES = 'All files'

# ----- the command line -----
SHAPES = {'9:16': 'Upright 9:16', '4:5': '4:5', '1:1': 'Square 1:1', '16:9': 'Wide 16:9'}
SHAPE_TIPS = {
    '9:16': 'Reels, TikTok, Shorts, Stories (1080 × 1920)',
    '4:5': 'Instagram feed (1080 × 1350)',
    '1:1': 'Like a cover (1080 × 1080)',
    '16:9': 'Wide, for YouTube (1920 × 1080)',
}
FITS = {'blur': 'Blur behind', 'fill': 'Fill and crop', 'plain': 'Colour behind'}
FIT_TIPS = {
    'blur': 'The whole picture on a blurred copy of itself',
    'fill': 'Fills the video; the rest is cut off',
    'plain': 'The whole picture on one colour',
}
FIT = 'Picture fit'
COLOURS = {'black': 'Black', 'white': 'White'}
OTHER_COLOUR = 'Other colour…'
COLOUR = 'Background colour'
MAKE = Plural('Make video', 'Make {count} videos')
STOP = 'Stop'
STOPPING = 'Stopping…'
NOTHING_TO_MAKE = 'Add a song first'
NONE_READABLE = 'No song can be read. Add another'
PICTURE_FIRST = 'Add a picture first'
STILL_READING = 'Still reading the songs'

# ----- the list -----
COUNT = Plural('{count} song', '{count} songs')
ADD_SONGS = 'Add songs…'
CLEAR = 'Clear list'
CLEAR_TIP = 'Your files stay where they are'
CLEARED = 'List cleared. {keys} brings it back.'
READING = 'Reading'
READY = 'Ready'
WAITING = 'Waiting'
DONE = 'Done'
FAILED = 'Failed'
STOPPED = 'Stopped'
NO_PICTURE = 'No picture'
PERCENT = '{percent}%'
PART_OF = '{part} of {whole}'
SHOW_ORIGINAL = 'Show the song'
TAKE_OFF = 'Remove from the list'
ROW_NAME = '{name}, {state}'

# ----- pictures of the open song -----
PICTURE_OF = 'Picture {number} of {count}: {name}'
ONE_PICTURE = 'Picture: {name}'
THE_COVER = 'The song’s cover'
NONE_YET = 'No picture'
ADD_PICTURES = 'Add pictures…'
EARLIER = 'Picture earlier'
LATER = 'Picture later'
REMOVE_PICTURE = 'Remove picture'
ASK_PICTURE = 'No cover. Drop a picture here.'
PREVIEW = 'Video preview'

# ----- the part and the fades -----
FADE_IN = 'Fade in'
FADE_OUT = 'Fade out'
FADE_IN_TIP = 'The sound starts quietly'
FADE_OUT_TIP = 'The sound fades away at the end'
NO_FADE = 'None'
FADE_SECONDS = '{seconds} s'
PLAY = 'Play'
PAUSE = 'Pause'
TO_START = 'Start of the part'
NOW = 'Time in the song'
START_HERE = 'Start here'
END_HERE = 'End here'
WHOLE_SONG = 'Whole song'
WHOLE_LENGTH = 'Whole song, {length}'
PART_BETWEEN = 'to'           # between the two times: 0:42.0 to 1:27.5
BEGINS = 'Video start'
ENDS = 'Video end'
SECOND_BACK = 'One second back'
SECOND_ON = 'One second on'
SONG_BEFORE = 'Song above'
SONG_AFTER = 'Song below'
STRIP = 'The whole song'
STRIP_HELP = 'Click to jump. Drag an edge to choose the part.'

# ----- hints -----
HINT_SHORT = 'Fits TikTok, Reels, Shorts and Stories.'
HINT_SHORT_WIDE = 'Fits TikTok, Reels and Stories. Shorts need square or upright.'
HINT_MIDDLE = 'Fits TikTok, Reels and Shorts. A Story shows 60 seconds.'
HINT_MIDDLE_WIDE = 'Fits TikTok and Reels. Shorts need square or upright.'
HINT_LONG = 'Over 3 minutes: a Reel reaches only followers, and it is no Short.'
HINT_LONG_WIDE = 'Over 3 minutes: a Reel reaches only followers.'
HINT_TIP = ('Looked up on {date}; sites can change it. YouTube blocks a Short over 1 minute when its music is claimed by someone '
            'else.')

# ----- after a crash -----
LEFT_ALL = Plural('Last time {count} video was not finished.', 'Last time {count} videos were not finished.')
LEFT_SOME = Plural('Last time {count} of {total} videos was not finished.', 'Last time {count} of {total} videos were not finished.')
PUT_BACK = Plural('Bring it back', 'Bring them back')
PUT_BACK_TIP = 'As they were. Nothing starts until you press Make'
FORGET = 'No, thanks'

# ----- problems -----
IS_VIDEO = 'This is a video, not a song or a picture.'
NOT_A_SONG = 'Not a readable song. It may be damaged or incomplete.'
NO_SOUND = 'There is no sound in this file.'
NOTHING_TO_HEAR = 'The sound cannot be played. The file may be damaged.'
ENDS_EARLY = 'The song ends earlier than its file says. It may be damaged.'
PICTURE_BROKEN = 'The picture “{name}” cannot be opened. It may be damaged.'
COVER_BROKEN = 'The song’s cover cannot be opened. Add a picture.'
PICTURE_KIND = '“{name}” was not added: pictures can be JPG, PNG, WebP, HEIC or AVIF.'
ALREADY = Plural('That song is already listed.', 'Those songs are already listed.')
SONG_FIRST = 'Add a song first, then its pictures.'
NO_PICTURE_NOTE = 'There is no picture yet. Add one to make this video.'
SONG_CHANGED = 'The song changed after it was added. Remove it and add it again.'

# ----- jobs -----
JOB_ADD = 'Add songs'
JOB_MAKE = Plural('Make {count} song video', 'Make {count} song videos')
STATUS_ONE = 'Making the video.'
STATUS_MANY = 'Making video {number} of {count}.'
SUMMARY = Plural('{count} video made.', '{count} videos made.')
SUMMARY_FAILED = '{done} made, {failed} failed. The list says why.'
THIS_FAILED = 'This one failed: {reason}'

language.register(__name__)
