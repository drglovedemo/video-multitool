"""Texts of ``core/words.py``. English; Spanish in ``words_texts_es_mx.py``."""
from . import language
from .language import Plural

SHORT_LEFT = {'seconds': '{count} s left', 'minutes': '{count} min left', 'hours': '{count} h left',
              'both': '{hours} h {minutes} min left'}
ABOUT_LEFT = {'seconds': Plural('About {count} second left.', 'About {count} seconds left.'),
              'minutes': Plural('About {count} minute left.', 'About {count} minutes left.'),
              'hours': Plural('About {count} hour left.', 'About {count} hours left.'),
              'both': 'About {hours} h {minutes} min left.'}
SMALLER = '{percent}% smaller'
BIGGER = '{percent}% bigger'
SAME_SIZE = 'same size'

language.register(__name__)
