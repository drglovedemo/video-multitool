"""Spanish (Mexico) for ``texts.py``."""
from core.language import Plural

NONE = 'Todavía ningún tipo de video se abre con Video Multitool.'
ONE = '{name} se abre con Video Multitool.'
TWO = '{first} y {second} se abren con Video Multitool.'
SOME_AND_MORE = Plural('{names} y {count} tipo más se abren con Video Multitool.', '{names} y {count} tipos más se abren con Video Multitool.')
ALL = 'Todos los tipos de video se abren con Video Multitool.'

TITLE = 'Abrir videos con Video Multitool'
COUNT = '{done} de {all}'
HOW = ('¿Hay arriba en la página de Windows un botón para dejar la app como predeterminada? Presiónalo: con eso quedan todos. Si no, haz clic en un '
       'tipo y elige Video Multitool.')
DONE = 'Listo. Todos los tipos se abren con Video Multitool.'
TYPE_DONE = '{name}: listo'
TYPE_OPEN = '{name}: todavía no'
BUTTON_AGAIN = 'Abrir la página de Windows'
BUTTON_CLOSE = 'Cerrar'
