"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Unir'
DESCRIPTION = 'Junta clips en un solo video'
EXPLORER = 'Unir con Video Multitool'

# ----- the command line -----
JOIN = 'Unir'
JOIN_WORDS = 'Clips en fila, un solo video'
STOP = 'Detener'
STOPPING = 'Deteniendo…'
WHOLE = Plural('{count} clip, {length} en total', '{count} clips, {length} en total')
AS = 'como'
PICTURE = 'Tamaño de imagen'
SIZE = '{width} × {height}'
SIZE_USUAL = '{width} × {height}, el más grande'
ADD_TWO = 'Agrega al menos dos videos'
STILL_READING = 'Aún leyendo.'
NOT_READABLE = 'Quita el clip que no se puede leer para seguir.'
GONE = 'Este archivo ya no está: se movió, cambió de nombre o se borró.'
SOME_GONE = 'Falta un archivo. Quita su clip para seguir.'

# ----- what will happen, and why -----
COPIED = 'Los clips coinciden: se unen tal cual, sin perder calidad.'
SOUND_ANEW = 'Las imágenes quedan tal cual; solo se convierte el sonido: {why}.'
WHY_SOUND = 'es distinto'
WHY_VORBIS = 'el sonido Vorbis no se une con exactitud'
WHY_SHORT = 'termina antes en algunos clips'
CONVERTED = 'Todos se convierten una vez, en alta calidad: {why}.'
WHY_SIZE = 'los tamaños no coinciden'
WHY_COLOURS = 'solo algunos son HDR'
WHY_TURNED = 'algunos se grabaron de lado'
WHY_CODEC = 'son distintos tipos de video'
WHY_RATE = 'los cuadros por segundo no coinciden'
WHY_STORED = 'están guardados de forma distinta'
WHY_CHOSEN = 'elegiste otro tamaño'
WHY_NOT_COPIED = 'no se pueden unir tal cual'
ENLARGED = 'más grande'
REDUCED = 'más chico'
BLACK_SIDES = 'negro a los lados'
BLACK_ABOVE = 'negro arriba y abajo'
NEW_RATE = 'de {before} a {after} cuadros por segundo'
NORMAL_COLOURS = 'de colores HDR a normales'
SILENT = 'sin sonido'
SUBTITLES_LEFT = 'Los subtítulos no se incluyen.'
PLACE_LEFT = 'No se incluye dónde se grabaron los clips.'
ONE_SOUND = 'Solo se usa la pista de sonido principal de cada clip.'

# ----- the list -----
ADD_FILES = 'Agregar archivos…'
ADD_FOLDER = 'Agregar carpeta…'
CLEAR = 'Vaciar lista'
CLEAR_TIP = 'Vacía la lista. Los archivos se quedan.'
CHOOSE_TITLE = 'Elegir videos'
CHOOSE_FOLDER_TITLE = 'Elegir una carpeta con videos'
VIDEO_FILES = 'Videos'
ALL_FILES = 'Todos los archivos'
DROP_HERE = 'Arrastra aquí tus videos'
DROP_ORDER = 'Un solo video, en el orden de la lista.'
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
CLEARED = 'Lista vaciada. {keys} la recupera.'
TWICE = 'Agregarlo otra vez'
SHOW_ORIGINAL = 'Mostrar el original'
ROW_NAME = 'Clip número {number}: {name}, {state}'
READY = 'preparado'
PERCENT = '{percent}%'
BUSY = 'Unir está ocupado. Agrega clips cuando termine.'

# ----- after a crash -----
LEFT = Plural('La última vez quedó {count} clip sin unir.', 'La última vez quedaron {count} clips sin unir.')
PUT_BACK = 'Recuperarlos'
PUT_BACK_TIP = 'Nada empieza hasta que presiones Unir'
FORGET = 'No, gracias'

# ----- the result -----
SAVED = 'Guardado: {name} ({facts})'
STOPPED = 'Se detuvo. No se guardó nada.'
PROBLEM_AT = 'En el clip {number}: {problem}'
SOUND_ONLY = 'Este archivo no tiene imagen, solo sonido.'
DOLBY_ONLY = 'Este tipo de color Dolby Vision no se puede convertir.'
CHANGED = 'Este archivo cambió o ya no está. Quítalo y agrégalo otra vez.'
DAMAGED = 'Dañado en {time}. No se guardó nada.'
UNREADABLE = 'Este clip no se pudo leer hasta el final. No se guardó nada.'
NOT_THE_SAME = ('Unidos tal cual, los clips no quedaron idénticos a los originales: no se guardó nada. '
                'Únelos otra vez para convertirlos.')
TOO_FEW = 'Para unir se necesitan al menos dos videos.'
FILE = '{name}, unido'

# ----- jobs and the bottom bar -----
JOB_ADD = 'Agregar videos'
JOB_JOIN = Plural('Unir {count} clip', 'Unir {count} clips')
STATUS = 'Uniendo {count} clips.'
SUMMARY = Plural('{count} clip unido.', '{count} clips unidos.')
