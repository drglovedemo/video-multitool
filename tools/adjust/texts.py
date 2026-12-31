"""Texts of Adjust. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language

TITLE = 'Adjust'
DESCRIPTION = 'Crop, turn, mirror, resize; change speed or sound'
EXPLORER = 'Adjust with Video Multitool'

# ----- nothing open -----
DROP_HERE = 'Drop a video here'
CHOOSE_FILE = 'Choose file…'
CHOOSE_TITLE = 'Choose a video'
VIDEO_FILES = 'Videos'
ALL_FILES = 'All files'
OPENING = 'Opening…'
SOUND_ONLY = '{name} has only sound.'
LENGTH_UNKNOWN = 'Cannot read the length of {name}.'
ONE_AT_A_TIME = 'One video at a time: opened the first.'
OTHER_TITLE = 'Open another video?'
OTHER_QUESTION = 'Your unsaved changes will be lost.'
OTHER_YES = 'Open without saving'
OTHER_KEPT = 'Kept the open video.'
CLOSE_TITLE = 'Close without saving?'
CLOSE_YES = 'Close'
CLOSE_NO = 'Keep working'

# ----- left -----
RATE = '{rate} frames/s'
OPEN_ANOTHER = 'Open another…'
NOW = 'Time'
TO_START = 'Go to start'
FRAME_BACK = 'One frame back'
PLAY = 'Play'
PAUSE = 'Pause'
FRAME_ON = 'One frame on'
TO_END = 'Go to end'
SECOND_BACK = 'One second back'
SECOND_ON = 'One second on'

# ----- the choices -----
TURN = 'Turn'
TURN_TIPS = {0: 'As it is', 90: '90° right', 180: 'Upside down', 270: '90° left'}
MIRROR = 'Mirror'
MIRROR_TIP = 'Flips left and right, e.g. backwards writing in selfies.'
CROP = 'Crop'
CROP_OFF = 'Off'
CROP_ANY = 'Any shape'
CROP_PLACE = '{width}×{height}, {x} from the left, {y} from the top'
CROP_DRAG = 'Drag the frame or its corners.'
CROP_HELP = 'Drag the frame. Arrows move it; Ctrl+arrows resize it.'
SIZE = 'Size'
SIZE_SAME = 'As it is'
SPEED = 'Speed'
SPEED_NORMAL = 'Normal'
SOUND = 'Sound'
SOUNDS = {'keep': 'As it is', 'volume': 'Louder or quieter', 'level': 'Even out loudness',
          'music': 'Add music', 'mute': 'No sound',
          'replace': 'Other sound file'}
VOLUME = 'Volume percent'
CHOOSE_SOUND = 'Choose sound…'
CHOOSE_SOUND_TITLE = 'Choose the new sound'
CHOOSE_SONG = 'Choose song…'
CHOOSE_SONG_TITLE = 'Choose the music'
MUSIC = 'Music'
MUSIC_LOUD = 'Music volume'
MUSIC_TIP = 'Music volume. Middle: well under the video’s sound.'
LISTENING = 'Measuring loudness…'
SOUND_FILES = 'Sound and video files'
NO_SOUND_HERE = 'This video has no sound.'
LEVEL_NOTE = 'Evens loudness; heard in the saved file.'
LOUDER_NOTE = 'At full volume you hear it no louder than the original.'
NO_SOUND_IN = 'There is no sound in {name}.'
NEW_SOUND_CUT = 'New sound is longer: its end is left out.'
NEW_SOUND_SHORT = 'New sound is shorter: the rest is silent.'
TOO_QUIET = 'The silent sound track was left as it was.'

# ----- the result -----
RESULT = 'Result: {width}×{height}, {length}'
COPIED = 'Only sound changes; picture copied, same quality.'
NOTHING_YET = 'Nothing changed yet.'
COPIED_TURNED = 'Only turned: picture copied, same quality.'
MAKE_ANEW = 'Old player? Convert it instead'
MAKE_ANEW_TIP = 'For old players that show it sideways. Slower, loses a little quality.'
COPY_INSTEAD = 'Copy, same quality'
HDR_STAYS = 'HDR colours are kept.'
HDR_LOST = 'HDR colours become normal: this video type cannot keep them.'
CHOOSE_SOUND_FIRST = 'Choose the new sound first.'
CHOOSE_SONG_FIRST = 'Choose the music first.'
SAVE = 'Save video'
STOP = 'Stop'
STOPPING = 'Stopping…'
SAVED = 'Saved as {name}.'

# ----- the picture and the strip -----
PICTURE = 'Result preview'
CROP_FRAME = 'Crop frame'
STRIP = 'Video timeline'
STRIP_HELP = 'Click or drag to seek.'

# ----- jobs and the bottom bar -----
JOB = 'Adjust a video'
STATUS = 'Adjusting video.'

language.register(__name__)
