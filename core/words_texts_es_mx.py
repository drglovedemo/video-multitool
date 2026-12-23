"""Spanish (Mexico) texts of ``core/words_texts.py``: same names, same {fields}."""
from .language import Plural

SHORT_LEFT = {'seconds': 'faltan {count} s', 'minutes': 'faltan {count} min', 'hours': 'faltan {count} h',
              'both': 'faltan {hours} h {minutes} min'}
ABOUT_LEFT = {'seconds': Plural('Falta cerca de {count} segundo.', 'Faltan unos {count} segundos.'),
              'minutes': Plural('Falta cerca de {count} minuto.', 'Faltan unos {count} minutos.'),
              'hours': Plural('Falta cerca de {count} hora.', 'Faltan unas {count} horas.'),
              'both': 'Faltan unas {hours} h {minutes} min.'}
SMALLER = '{percent}% más chico'
BIGGER = '{percent}% más grande'
SAME_SIZE = 'mismo tamaño'
