"""Texts of Settings, Look. The WORDS are what else people may type to find a row; they are never shown."""
from core import language

APPEARANCE = 'Light or dark'
APPEARANCE_CHOICES = {'system': 'Same as this computer', 'light': 'Light', 'dark': 'Dark'}
APPEARANCE_WORDS = 'dark mode night mode theme colors colours black white appearance'
ANIMATIONS = 'Animations'
ANIMATIONS_WORDS = 'motion movement effects smooth'
REDUCED_MOTION = 'Your computer is set to show fewer movements, so nothing moves.'
NOW_ANIMATIONS = {True: 'animations on', False: 'animations off'}

language.register(__name__)
