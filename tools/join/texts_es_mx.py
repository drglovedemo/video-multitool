"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Unir'
DESCRIPTION = 'Pon clips uno tras otro en un solo video'

# ----- the command line -----
JOIN = 'Unir'
JOIN_WORDS = 'Clips uno tras otro, en un solo video'
STOP = 'Detener'
STOPPING = 'Deteniendo…'
WHOLE = Plural('{count} clip, {length} en total', '{count} clips, {length} en total')
AS = 'como'
PICTURE = 'Tamaño de la imagen'
SIZE = '{width} × {height}'
SIZE_USUAL = '{width} × {height}, el más grande'
ADD_TWO = 'Agrega al menos dos videos'
STILL_READING = 'Los clips todavía se están leyendo'
NOT_READABLE = 'Primero quita de la lista los clips que no se pueden leer'

# ----- what will happen, and why -----
COPIED = 'Los clips coinciden, así que se unen tal como están. Nada pierde calidad.'
SOUND_ANEW = 'Las imágenes coinciden y quedan exactamente como están. Solo el sonido se hace de nuevo, porque {why}.'
WHY_SOUND = 'es distinto'
WHY_VORBIS = 'el sonido Vorbis no se puede unir con exactitud'
WHY_SHORT = 'en algunos clips termina antes que la imagen'
CONVERTED = 'Cada clip se convierte una vez, en alta calidad, porque {why}.'
WHY_SIZE = 'el tamaño de la imagen no es el mismo'
WHY_COLOURS = 'solo algunos son HDR'
WHY_TURNED = 'algunos están guardados girados'
WHY_CODEC = 'son de tipos distintos'
WHY_RATE = 'no tienen los mismos cuadros por segundo'
WHY_STORED = 'sus imágenes están guardadas de forma distinta'
WHY_CHOSEN = 'elegiste otro tamaño de imagen'
WHY_NOT_COPIED = 'no se pudieron unir tal como están'
ENLARGED = 'más grande'
REDUCED = 'más chico'
BLACK_SIDES = 'negro a los lados'
BLACK_ABOVE = 'negro arriba y abajo'
NEW_RATE = 'de {before} a {after} cuadros por segundo'
NORMAL_COLOURS = 'de HDR a colores normales'
SILENT = 'sin sonido'
SUBTITLES_LEFT = 'Los subtítulos no se incluyen.'
ONE_SOUND = 'De los clips con varias pistas de sonido solo se usa la principal.'

# ----- the list -----
ADD_FILES = 'Agregar archivos…'
ADD_FOLDER = 'Agregar carpeta…'
CLEAR = 'Vaciar'
CLEAR_TIP = 'Vacía la lista. Los archivos se quedan donde están.'
CHOOSE_TITLE = 'Elegir videos'
CHOOSE_FOLDER_TITLE = 'Elegir una carpeta con videos'
VIDEO_FILES = 'Videos'
ALL_FILES = 'Todos los archivos'
DROP_HERE = 'Arrastra videos aquí'
DROP_ORDER = 'Se convierten en un solo video, en el orden de la lista.'
CHOOSE_FILES = 'Elegir archivos…'
CHOOSE_FOLDER = 'Elegir carpeta…'
READING = 'Leyendo'
FAILED = 'falló'
EARLIER = 'Mover hacia arriba'
LATER = 'Mover hacia abajo'
TAKE_OFF = 'Quitar de la lista'
TWICE = 'Agregarlo otra vez'
SHOW_ORIGINAL = 'Mostrar el original'
ROW_NAME = 'Clip número {number}: {name}, {state}'
READY = 'listo'
PERCENT = '{percent}%'
BUSY = 'Unir está trabajando. Agrega más clips cuando termine.'

# ----- the result -----
SAVED = 'Guardado: {name} ({facts})'
STOPPED = 'Detenido. No se guardó nada.'
PROBLEM_AT = 'En el clip {number}: {problem}'
SOUND_ONLY = 'Este archivo no tiene imagen, solo sonido.'
DOLBY_ONLY = 'Este tipo de video Dolby Vision (perfil 5) no se puede convertir.'
CHANGED = 'Este archivo cambió o ya no está. Quítalo de la lista y agrégalo otra vez.'
DAMAGED = 'Dañado en {time}. No se guardó nada.'
UNREADABLE = 'Este clip no se pudo leer hasta el final. No se guardó nada.'
NOT_THE_SAME = ('Unidos tal como están, los clips no quedaron idénticos a los originales, así que no se guardó nada. '
                'Únelos otra vez para convertirlos.')
TOO_FEW = 'Para unir se necesitan al menos dos videos.'
FILE = '{name}, unido'

# ----- jobs and the bottom bar -----
JOB_ADD = 'Agregar videos'
JOB_JOIN = Plural('Unir {count} clip', 'Unir {count} clips')
STATUS = 'Uniendo {count} clips.'
SUMMARY = Plural('{count} clip unido.', '{count} clips unidos.')
