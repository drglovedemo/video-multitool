"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Recortar'
DESCRIPTION = 'Guarda una o más partes de un video'

# ----- nothing open -----
DROP_HERE = 'Arrastra un video aquí'
CHOOSE_FILE = 'Elegir archivo…'
CHOOSE_TITLE = 'Elegir un video'
VIDEO_FILES = 'Videos'
ALL_FILES = 'Todos los archivos'
OPENING = 'Abriendo…'
SOUND_ONLY = '{name} no tiene imagen, solo sonido.'
LENGTH_UNKNOWN = 'No se puede leer cuánto dura {name}, así que no se puede recortar.'
ONE_AT_A_TIME = 'Recortar trabaja con un video a la vez. Se abrió el primero.'
OTHER_TITLE = '¿Abrir otro video?'
OTHER_QUESTION = 'Las partes que marcaste todavía no están guardadas y se olvidarán.'
OTHER_YES = 'Abrirlo'
OTHER_KEPT = 'Sigue abierto el video que ya estaba.'
CLOSE_TITLE = '¿Cerrar sin guardar las partes?'
CLOSE_YES = 'Cerrar'
CLOSE_NO = 'Seguir trabajando'

# ----- left -----
RATE = '{rate} fps'
OPEN_ANOTHER = 'Abrir otro…'
NOW = 'En qué momento va el video'
MARK_BEFORE = 'Marca anterior'
FRAME_BACK = 'Un cuadro atrás'
PLAY = 'Reproducir'
PAUSE = 'Pausa'
FRAME_ON = 'Un cuadro adelante'
MARK_AFTER = 'Marca siguiente'
SECOND_BACK = 'Un segundo atrás'
SECOND_ON = 'Un segundo adelante'
START_HERE = 'Empezar parte aquí'
END_HERE = 'Terminar parte aquí'

# ----- right -----
HOW = 'Cómo cortar'
HOWS = {'exact': 'Exacto', 'lossless': 'Sin pérdida'}
EXACT_NOTE = 'Corta justo en tus marcas. La imagen se vuelve a hacer en alta calidad, y eso tarda un poco.'
LOSSLESS_NOTE = ('Conserva la calidad original, pero una parte solo puede empezar en ciertos puntos. Lo de color ámbar es lo que se '
                 'agrega antes de tu marca.')
LOSSLESS_LOOKING = 'Buscando los puntos donde puede empezar una parte…'
LOSSLESS_NONE = 'Este video no tiene puntos donde pueda empezar un corte sin pérdida. Usa Exacto.'
SAVE = Plural('Guardar {count} parte', 'Guardar {count} partes')
SAVE_NONE = 'Guardar'
MARK_FIRST = 'Primero marca una parte'
STOP = 'Detener'
STOPPING = 'Deteniendo…'
SHOW_FILES = Plural('Mostrar archivo', 'Mostrar archivos')
PROBLEM = 'Parte {number}: {reason}'

# ----- the strip -----
STRIP = 'El video de principio a fin'
STRIP_HELP = 'Haz clic o arrastra para ir a un momento. Arrastra la orilla de una parte para moverla.'
PART = 'Parte {number}'
SECONDS = '{seconds} s'
TO = 'a'
WILL_START = 'Empezará en {time}'
REMOVE_PART = 'Quitar la parte {number}'
REMOVE_HERE = 'Quitar la parte de este momento'
PART_TIP = 'Parte {number}: de {start} a {end}, {length}'

# ----- files, jobs and the bottom bar -----
FILE_ONE = '{name}, parte'
FILE_MANY = '{name}, parte {number}'
JOB = Plural('Guardar {count} parte', 'Guardar {count} partes')
STATUS_ONE = 'Guardando la parte.'
STATUS_MANY = 'Guardando la parte {number} de {count}.'
SAVED = Plural('{count} parte guardada.', '{count} partes guardadas.')
SAVED_SOME = '{saved} guardadas, {failed} con error.'
