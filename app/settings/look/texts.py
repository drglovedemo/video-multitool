"""Texts of Settings, Look. The WORDS are what else people may type to find a row; they are never shown."""
from core import language

APPEARANCE = 'Light or dark'
APPEARANCE_CHOICES = {'system': 'Same as this computer', 'light': 'Light', 'dark': 'Dark'}
APPEARANCE_WORDS = 'dark mode night mode theme colors colours black white appearance'
ANIMATIONS = 'Animations'
ANIMATIONS_WORDS = 'motion movement effects smooth'
REDUCED_MOTION = 'Your computer is set to show fewer movements, so nothing moves.'
TABS = 'Order of the tabs'
TABS_NOTE = 'Drag a tab at the top to where you want it, or right-click it.'
TABS_STANDARD = 'Standard order'
TABS_IS_STANDARD = 'The tabs are in the standard order.'
TABS_WORDS = 'order tabs move drag pages sort arrange first bar top reset'
NOW_ANIMATIONS = {True: 'animations on', False: 'animations off'}

language.register(__name__)
