"""Texts of the size calculator. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are
filled in by the code."""
from core import language

TITLE = 'Size calculator'
DESCRIPTION = 'How long a video fits, or how big it gets'

MODES = {'fits': 'How long fits', 'size': 'How big it gets'}

# ----- what is asked -----
LARGEST = 'Fit under'
TARGETS = {'free': 'Discord free: {size}', 'basic': 'Discord Nitro Basic: {size}', 'nitro': 'Discord Nitro: {size}',
           'boosted_50': 'Discord server level 2: {size}', 'boosted_100': 'Discord server level 3: {size}',
           'custom': 'Another size'}
TARGET_TIP = 'Discord limits on {date}; may change.'
CUSTOM_NAME = 'Largest size in MB'
LENGTH = 'Video length'
HOURS = 'Hours'
MINUTES = 'Minutes'
SECONDS = 'Seconds'
PICTURE = 'Picture size'
FOUR_K = '4K'
RATE = 'Frames per second'
CODEC = 'Video type'
CODEC_TIPS = {'h264': 'Plays everywhere', 'hevc': 'Smaller; newer devices only',
              'av1': 'Smallest; slow, new devices only'}
SOUND = 'With sound'

# ----- what comes out -----
ABOUT_LONG = 'Estimated length'
ABOUT_BIG = 'Estimated file size'
QUALITIES = {'high': 'High', 'good': 'Good', 'small': 'Small file'}
MOST = 'At most'
MOST_WORDS = 'Only with a smaller, less sharp picture.'
ROUGH = 'Rough guide: real size may be half or double.'
UNDER_A_SECOND = 'under 1 s'
NOT_ONE_SECOND = 'Not even 1 s fits. Raise the limit.'
NO_LENGTH = 'Enter the video length.'

__getattr__ = language.register(__name__)
