"""Texts of Adjust. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language

TITLE = 'Adjust'
DESCRIPTION = 'Crop, turn, mirror or resize a video, change its speed or its sound'

# ----- nothing open -----
DROP_HERE = 'Drop a video here'
CHOOSE_FILE = 'Choose file…'
CHOOSE_TITLE = 'Choose a video'
VIDEO_FILES = 'Videos'
ALL_FILES = 'All files'
OPENING = 'Opening…'
SOUND_ONLY = 'There is no picture in {name}, only sound.'
LENGTH_UNKNOWN = 'The length of {name} cannot be read, so it cannot be adjusted.'
ONE_AT_A_TIME = 'Adjust works on one video at a time. The first one was opened.'
OTHER_TITLE = 'Open another video?'
OTHER_QUESTION = 'The changes you made are not saved yet and will be forgotten.'
OTHER_YES = 'Open without saving'
OTHER_KEPT = 'The video that was open stays open.'
CLOSE_TITLE = 'Close without saving the changes?'
CLOSE_YES = 'Close'
CLOSE_NO = 'Keep working'

# ----- left -----
RATE = '{rate} frames/s'
OPEN_ANOTHER = 'Open another…'
NOW = 'Where the video is'
TO_START = 'Go to the start'
FRAME_BACK = 'One frame back'
PLAY = 'Play'
PAUSE = 'Pause'
FRAME_ON = 'One frame on'
TO_END = 'Go to the end'
SECOND_BACK = 'One second back'
SECOND_ON = 'One second on'

# ----- the choices -----
TURN = 'Turn'
TURN_TIPS = {0: 'As it is', 90: 'A quarter turn to the right', 180: 'Upside down', 270: 'A quarter turn to the left'}
MIRROR = 'Mirror'
MIRROR_TIP = 'Left and right change places. For selfie videos in which writing is the wrong way round.'
CROP = 'Crop'
CROP_OFF = 'Off'
CROP_ANY = 'Any shape'
CROP_PLACE = '{width}×{height}, {x} from the left, {y} from the top'
CROP_DRAG = 'Drag the frame or its corners.'
CROP_HELP = 'Drag the frame or its corners on the picture. Arrow keys move it, Ctrl and arrows change its size.'
SIZE = 'Size'
SIZE_SAME = 'As it is'
SPEED = 'Speed'
SPEED_NORMAL = 'Normal'
SOUND = 'Sound'
SOUNDS = {'keep': 'As it is', 'volume': 'Louder or quieter', 'level': 'Even out the loudness',
          'music': 'Add music', 'mute': 'No sound',
          'replace': 'Another sound file'}
VOLUME = 'Volume in percent'
CHOOSE_SOUND = 'Choose sound…'
CHOOSE_SOUND_TITLE = 'Choose the new sound'
CHOOSE_SONG = 'Choose song…'
CHOOSE_SONG_TITLE = 'Choose the music'
MUSIC = 'Music'
MUSIC_LOUD = 'How loud the music is'
MUSIC_TIP = 'How loud the music is. In the middle it stays well below the sound of the video.'
LISTENING = 'Measuring how loud both are…'
SOUND_FILES = 'Sound and video files'
NO_SOUND_HERE = 'This video has no sound.'
LEVEL_NOTE = 'Makes quiet and loud videos equally loud. You hear it in the saved file.'
LOUDER_NOTE = 'The preview cannot play louder than the original.'
NO_SOUND_IN = 'There is no sound in {name}.'
NEW_SOUND_CUT = 'The new sound is longer than the video, so its end is left out.'
NEW_SOUND_SHORT = 'The new sound is shorter than the video, so the rest is silent.'
TOO_QUIET = 'A silent sound track cannot be evened out, so it was left as it is.'

# ----- the result -----
RESULT = 'Result: {width}×{height}, {length}'
COPIED = 'Only the sound changes. The picture is copied in the same quality.'
NOTHING_YET = 'Nothing is changed yet.'
COPIED_TURNED = 'Only turned: the picture is copied in the same quality.'
MAKE_ANEW = 'Old player? Convert it instead'
MAKE_ANEW_TIP = ('A few very old players show a copied video lying on its side. A converted one is upright everywhere, but '
                 'takes longer and loses a little quality.')
COPY_INSTEAD = 'Copy in the same quality'
HDR_STAYS = 'The bright HDR colours stay.'
HDR_LOST = 'The bright HDR colours become normal ones: this kind of video cannot keep them here.'
CHOOSE_SOUND_FIRST = 'Choose the new sound first.'
CHOOSE_SONG_FIRST = 'Choose the music first.'
SAVE = 'Save video'
STOP = 'Stop'
STOPPING = 'Stopping…'
SAVED = 'Saved as {name}.'

# ----- the picture and the strip -----
PICTURE = 'Picture of the result'
CROP_FRAME = 'Crop frame'
STRIP = 'The video from start to end'
STRIP_HELP = 'Click or drag to go somewhere.'

# ----- jobs and the bottom bar -----
JOB = 'Adjust a video'
STATUS = 'Adjusting the video.'

language.register(__name__)
