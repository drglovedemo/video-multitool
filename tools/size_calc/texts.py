"""Texts of the size calculator. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are
filled in by the code."""
from core import language

TITLE = 'Size calculator'
DESCRIPTION = 'How long a video can be to fit under a size, or how big it gets'

MODES = {'fits': 'How long fits', 'size': 'How big it gets'}

# ----- what is asked -----
LARGEST = 'Fit under'
TARGETS = {'free': 'Discord, free account: {size}', 'basic': 'Discord, Nitro Basic: {size}', 'nitro': 'Discord, Nitro: {size}',
           'boosted_50': 'Discord, boosted server (level 2): {size}', 'boosted_100': 'Discord, boosted server (level 3): {size}',
           'custom': 'Another size'}
TARGET_TIP = 'Discord’s limits as of {date}. They can change.'
CUSTOM_NAME = 'Largest size in MB'
LENGTH = 'Length of the video'
HOURS = 'Hours'
MINUTES = 'Minutes'
SECONDS = 'Seconds'
PICTURE = 'Picture size'
FOUR_K = '4K'
RATE = 'Frames per second'
CODEC = 'Video type'
CODEC_TIPS = {'h264': 'Plays everywhere', 'hevc': 'Smaller at the same quality; newer devices only',
              'av1': 'Smallest, but slow to make; new devices only'}
SOUND = 'With sound'

# ----- what comes out -----
ABOUT_LONG = 'About this much video fits'
ABOUT_BIG = 'The file comes out about this big'
QUALITIES = {'high': 'High', 'good': 'Good', 'small': 'Small file'}
MOST = 'At the very most'
MOST_WORDS = 'Convert gets there by making the picture smaller and less sharp.'
ROUGH = 'A rough guide: a calm picture can come out at half this size, a busy one at twice.'
UNDER_A_SECOND = 'under 1 s'
NOT_ONE_SECOND = 'Not even one second fits. Give a larger size.'
NO_LENGTH = 'Give the length of the video.'

__getattr__ = language.register(__name__)
