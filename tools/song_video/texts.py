"""English texts of the Song to video page. Spanish: texts_es_mx.py."""
from core import language
from core.language import Plural

TITLE = 'Song to video'
DESCRIPTION = 'Turn a song and pictures into a video for Instagram, TikTok or YouTube'

# ----- nothing here yet -----
DROP_HERE = 'Drop songs and pictures here'
DROP_NOTE = 'Each song becomes its own video. Several pictures share the song evenly. Without a picture, the cover inside the song is used.'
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
    '9:16': 'Upright, for Reels, TikTok, Shorts and Stories (1080 × 1920)',
    '4:5': 'A little higher than wide, for the Instagram feed (1080 × 1350)',
    '1:1': 'Square, like a cover (1080 × 1080)',
    '16:9': 'Wide, for YouTube (1920 × 1080)',
}
FITS = {'blur': 'Blurred copy behind', 'fill': 'Fill and crop', 'plain': 'Plain colour behind'}
FIT_TIPS = {
    'blur': 'The whole picture, in front of a large blurred copy of itself',
    'fill': 'The picture fills the video; what does not fit is cut off',
    'plain': 'The whole picture, in front of one colour',
}
FIT = 'How the picture fills the shape'
COLOURS = {'black': 'Black', 'white': 'White'}
OTHER_COLOUR = 'Other colour…'
COLOUR = 'Colour behind the picture'
MAKE = Plural('Make video', 'Make {count} videos')
STOP = 'Stop'
STOPPING = 'Stopping…'
NOTHING_TO_MAKE = 'Add a song first'
NONE_READABLE = 'No song in the list can be read. Add another one'
PICTURE_FIRST = 'Add a picture first'
STILL_READING = 'The songs are still being read'

# ----- the list -----
COUNT = Plural('{count} song', '{count} songs')
ADD_SONGS = 'Add songs…'
CLEAR = 'Clear list'
CLEAR_TIP = 'Empty the list. The files stay where they are.'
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
THE_COVER = 'Picture: the song’s cover'
NONE_YET = 'No picture yet'
ADD_PICTURES = 'Add pictures…'
EARLIER = 'Show this picture earlier'
LATER = 'Show this picture later'
REMOVE_PICTURE = 'Remove this picture'
ASK_PICTURE = 'This song has no cover. Drop a picture here.'
PREVIEW = 'The video’s picture'

# ----- the part and the fades -----
FADE_IN = 'Fade in'
FADE_OUT = 'Fade out'
FADE_IN_TIP = 'The sound starts quietly and reaches its full volume after this time'
FADE_OUT_TIP = 'The sound gets quieter until the end, over this time'
NO_FADE = 'None'
FADE_SECONDS = '{seconds} s'
PLAY = 'Play'
PAUSE = 'Pause'
TO_START = 'To the start of the part'
NOW = 'Time in the song'
START_HERE = 'Start here'
END_HERE = 'End here'
WHOLE_SONG = 'Whole song'
WHOLE_LENGTH = 'Whole song, {length}'
PART_BETWEEN = 'to'           # between the two times: 0:42.0 to 1:27.5
BEGINS = 'The video starts at'
ENDS = 'The video ends at'
SECOND_BACK = 'One second back'
SECOND_ON = 'One second on'
SONG_BEFORE = 'The song above'
SONG_AFTER = 'The song below'
STRIP = 'The song from start to end, with its pictures'
STRIP_HELP = 'Click to go there. Drag an edge of the frame to choose the part that becomes the video.'

# ----- hints -----
HINT_SHORT = 'Short enough for TikTok, Reels, Shorts and Stories.'
HINT_SHORT_WIDE = 'Short enough for TikTok, Reels and Stories. YouTube makes Shorts only from square or upright videos.'
HINT_MIDDLE = 'Short enough for TikTok, Reels and Shorts. A Story shows 60 seconds.'
HINT_MIDDLE_WIDE = 'Short enough for TikTok and Reels. YouTube makes Shorts only from square or upright videos.'
HINT_LONG = 'Over 3 minutes: Instagram shows a Reel only to your followers, and YouTube makes it a normal video, not a Short.'
HINT_LONG_WIDE = 'Over 3 minutes: Instagram shows a Reel only to your followers.'
HINT_TIP = ('Looked up on {date}; the sites can change this at any time. YouTube blocks a Short over 1 minute when its music is claimed '
            'by someone else.')

# ----- after a crash -----
LEFT_ALL = Plural('Last time {count} video was not finished.', 'Last time {count} videos were not finished.')
LEFT_SOME = Plural('Last time {count} of {total} videos was not finished.', 'Last time {count} of {total} videos were not finished.')
PUT_BACK = Plural('Bring the song back', 'Bring the songs back')
PUT_BACK_TIP = 'Back on the list, with their pictures, parts and choices. Nothing starts until you press Make'
FORGET = 'No, thanks'

# ----- problems -----
IS_VIDEO = 'This is a video. This page takes songs and pictures.'
NOT_A_SONG = 'This file cannot be read as a song. It is damaged, incomplete, or something else.'
NO_SOUND = 'There is no sound in this file.'
NOTHING_TO_HEAR = 'The sound in this file cannot be played. The file may be damaged.'
ENDS_EARLY = 'The song ends earlier than its file says. It may be damaged.'
PICTURE_BROKEN = 'The picture “{name}” cannot be opened. It may be damaged.'
COVER_BROKEN = 'The cover inside this song cannot be opened. Add a picture instead.'
PICTURE_KIND = '“{name}” was not added: pictures can be JPG, PNG, WebP, HEIC or AVIF.'
ALREADY = Plural('That song is already in the list.', 'Those songs are already in the list.')
SONG_FIRST = 'Add a song first, then its pictures.'
NO_PICTURE_NOTE = 'This song has no picture yet. Add one to make its video.'
SONG_CHANGED = 'The song was changed after it was added. Remove it from the list and add it again.'

# ----- jobs -----
JOB_ADD = 'Add songs'
JOB_MAKE = Plural('Make {count} song video', 'Make {count} song videos')
STATUS_ONE = 'Making the video.'
STATUS_MANY = 'Making video {number} of {count}.'
SUMMARY = Plural('{count} video made.', '{count} videos made.')
SUMMARY_FAILED = '{done} made, {failed} failed. The list says why.'

language.register(__name__)
