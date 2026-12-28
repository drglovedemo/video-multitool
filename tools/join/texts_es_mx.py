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
PICTURE = 'Tamaño de imagen'
SIZE = '{width} × {height}'
SIZE_USUAL = '{width} × {height}, el más grande'
ADD_TWO = 'Agrega al menos dos videos'
STILL_READING = 'Los clips todavía se están leyendo.'
NOT_READABLE = 'Un clip no se puede leer. Quítalo de la lista para seguir.'

# ----- what will happen, and why -----
COPIED = 'Los clips coinciden, así que se unen tal como están. Nada pierde calidad.'
SOUND_ANEW = 'Las imágenes coinciden y quedan exactamente como están. Solo el sonido se convierte, porque {why}.'
WHY_SOUND = 'es distinto'
WHY_VORBIS = 'este tipo de sonido (Vorbis) no se puede unir con exactitud'
WHY_SHORT = 'en algunos clips termina antes que la imagen'
CONVERTED = 'Cada clip se convierte una vez, en alta calidad, porque {why}.'
WHY_SIZE = 'el tamaño de la imagen no es el mismo'
WHY_COLOURS = 'solo algunos tienen los colores vivos de HDR'
WHY_TURNED = 'algunos se grabaron de lado'
WHY_CODEC = 'son de distintos tipos de video'
WHY_RATE = 'unos tienen más cuadros por segundo que otros'
WHY_STORED = 'sus imágenes están guardadas de forma distinta'
WHY_CHOSEN = 'elegiste otro tamaño de imagen'
WHY_NOT_COPIED = 'no se pudieron unir tal como están'
ENLARGED = 'más grande'
REDUCED = 'más chico'
BLACK_SIDES = 'negro a los lados'
BLACK_ABOVE = 'negro arriba y abajo'
NEW_RATE = 'de {before} a {after} cuadros por segundo'
NORMAL_COLOURS = 'de colores HDR a normales'
SILENT = 'sin sonido'
SUBTITLES_LEFT = 'Los subtítulos no se incluyen.'
PLACE_LEFT = 'No se incluye el lugar donde se grabaron los clips.'
ONE_SOUND = 'De los clips con varias pistas de sonido solo se usa la principal.'

# ----- the list -----
ADD_FILES = 'Agregar archivos…'
ADD_FOLDER = 'Agregar carpeta…'
CLEAR = 'Vaciar lista'
CLEAR_TIP = 'Vacía la lista. Los archivos se quedan donde están.'
CHOOSE_TITLE = 'Elegir videos'
CHOOSE_FOLDER_TITLE = 'Elegir una carpeta con videos'
VIDEO_FILES = 'Videos'
ALL_FILES = 'Todos los archivos'
DROP_HERE = 'Arrastra aquí tus videos'
DROP_ORDER = 'Se convierten en un solo video, en el orden de la lista.'
CHOOSE_FILES = 'Elegir archivos…'
CHOOSE_FOLDER = 'Elegir carpeta…'
READING = 'Leyendo'
FAILED = 'Falló'
EARLIER = 'Mover hacia arriba'
LATER = 'Mover hacia abajo'
EARLIER_NAME = 'Subir el clip {number}: {name}'
LATER_NAME = 'Bajar el clip {number}: {name}'
TAKE_OFF_NAME = 'Quitar de la lista el clip {number}: {name}'
TAKE_OFF = 'Quitar de la lista'
REMOVE_KEY = 'Quitar de la lista el clip seleccionado'
TWICE = 'Agregarlo otra vez'
SHOW_ORIGINAL = 'Mostrar el original'
ROW_NAME = 'Clip número {number}: {name}, {state}'
READY = 'preparado'
PERCENT = '{percent}%'
BUSY = 'Unir está trabajando. Agrega más clips cuando termine.'

# ----- after a crash -----
LEFT = Plural('La última vez quedó {count} clip sin unir.', 'La última vez quedaron {count} clips sin unir.')
PUT_BACK = 'Recuperarlos'
PUT_BACK_TIP = 'De vuelta en la lista, en el mismo orden. Nada empieza hasta que presiones Unir'
FORGET = 'No, gracias'

# ----- the result -----
SAVED = 'Guardado: {name} ({facts})'
STOPPED = 'Se detuvo. No se guardó nada.'
PROBLEM_AT = 'En el clip {number}: {problem}'
SOUND_ONLY = 'Este archivo no tiene imagen, solo sonido.'
DOLBY_ONLY = 'Los colores de este tipo de video Dolby Vision no se pueden convertir.'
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
