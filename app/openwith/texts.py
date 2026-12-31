"""Texts about which types of video open with the app: Settings, setup and the small window beside Windows' own page."""
from core import language
from core.language import Plural

# ----- how things are -----
NONE = 'No video type opens with Video Multitool yet.'
ONE = '{name} opens with Video Multitool.'
TWO = '{first} and {second} open with Video Multitool.'
SOME_AND_MORE = Plural('{names} and {count} more type open with Video Multitool.', '{names} and {count} more types open with Video Multitool.')
ALL = 'All video types open with Video Multitool.'

# ----- the window beside Windows' page -----
TITLE = 'Open videos with Video Multitool'
COUNT = '{done} of {all}'
HOW = 'Is there a “Set default” button at the top of Windows’ page? Press it: one press does them all. Otherwise click a type and choose Video Multitool.'
DONE = 'Done. All types open with Video Multitool.'
TYPE_DONE = '{name}: done'
TYPE_OPEN = '{name}: not yet'
BUTTON_AGAIN = 'Open Windows’ page'
BUTTON_CLOSE = 'Close'

language.register(__name__)
