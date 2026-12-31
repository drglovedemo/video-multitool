"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Recortar'
DESCRIPTION = 'Guarda partes de un video'
EXPLORER = 'Recortar con Video Multitool'

# ----- nothing open -----
DROP_HERE = 'Arrastra aquí un video'
CHOOSE_FILE = 'Elegir archivo…'
CHOOSE_TITLE = 'Elegir un video'
VIDEO_FILES = 'Videos'
ALL_FILES = 'Todos los archivos'
OPENING = 'Abriendo…'
SOUND_ONLY = '{name} solo tiene sonido.'
LENGTH_UNKNOWN = 'No se puede leer cuánto dura {name}.'
ONE_AT_A_TIME = 'Un video a la vez: se abrió el primero.'
OTHER_TITLE = '¿Abrir otro video?'
OTHER_QUESTION = 'Tus marcas sin guardar se perderán.'
OTHER_YES = 'Abrir sin guardar'
OTHER_KEPT = 'Sigue abierto el video anterior.'
CLOSE_TITLE = '¿Cerrar sin guardar?'
CLOSE_YES = 'Cerrar'
CLOSE_NO = 'Seguir trabajando'

# ----- left -----
RATE = '{rate} cuadros/s'
OPEN_ANOTHER = 'Abrir otro…'
NOW = 'Momento'
MARK_BEFORE = 'Marca anterior'
FRAME_BACK = 'Un cuadro atrás'
PLAY = 'Reproducir'
PAUSE = 'Pausar'
FRAME_ON = 'Un cuadro adelante'
MARK_AFTER = 'Marca siguiente'
SECOND_BACK = 'Un segundo atrás'
SECOND_ON = 'Un segundo adelante'
START_HERE = 'Empezar parte aquí'
END_HERE = 'Terminar parte aquí'

SPLIT = 'Dividir…'
SPLIT_TIP = 'Marca pedazos iguales'
STOPS = 'Termina en {time}'
STOPS_TIP = 'Archivo incompleto (¿descarga cortada?): no hay nada después de {time}. Lo anterior sí se puede guardar.'

# ----- split into equal pieces -----
SPLIT_TITLE = 'Dividir en pedazos iguales'
SPLIT_HOW = 'Cómo dividir'
SPLIT_WAYS = {'every': 'Por duración', 'into': 'Por cantidad'}
SPLIT_EVERY = 'Duración de cada uno'
SPLIT_INTO = 'Pedazos'
SPLIT_GIVES = Plural('{count} pedazo de {length}', '{count} pedazos de {length}')
SPLIT_LAST = '{pieces}, el último de {last}'
SPLIT_TOO_MANY = '{count} pedazos; máximo {most}.'
SPLIT_SHORT = 'Pedazos muy cortos.'
SPLIT_REPLACES = 'Reemplaza tus marcas; Deshacer las recupera.'
SPLIT_MARK = 'Marcar pedazos'
CANCEL = 'Cancelar'

# ----- right -----
HOW = 'Cómo cortar'
HOWS = {'exact': 'Exacto', 'lossless': 'Rápido'}
WAY = 'Guardar lo marcado como'
WAYS = {'separate': 'Archivos separados', 'together': 'Un solo video', 'cut_out': 'Quitar lo marcado'}
WAY_TIPS = {'separate': 'Un archivo por parte', 'together': 'Las partes marcadas, unidas', 'cut_out': 'Un video sin las partes marcadas'}
LIMIT = 'Peso máximo'
LIMIT_HINT = 'sin límite'
LIMIT_TIP = 'Peso máximo de cada archivo, p. ej. 100 MB. Correo: {email} MB. Vacío: sin límite.'
LIMIT_WRONG = 'Escribe un tamaño como 20 MB, o déjalo vacío.'
EXACT_NOTE = 'Corta justo en tus marcas.'
TOGETHER_NOTE = 'Las partes marcadas, unidas en un video.'
CUT_OUT_NOTE = 'Un video sin las partes marcadas.'
MADE_ANEW = 'Se convierte en alta calidad; tarda un poco.'
MADE_TO_FIT = 'Se convierte con la mejor calidad que permita {size}.'
ONLY_EXACT = 'Rápido es para archivos separados; esto se convierte.'
NOTHING_LEFT = 'Todo está marcado: no quedaría nada.'
LOSSLESS_NOTE = 'Calidad original, pero una parte puede empezar antes (ámbar).'
LOSSLESS_LOOKING = 'Buscando puntos de corte…'
LOSSLESS_NONE = 'Este video no permite corte rápido. Usa Exacto.'
SAVE = Plural('Guardar {count} parte', 'Guardar {count} partes')
SAVE_TOGETHER = 'Guardar un video'
SAVE_NONE = 'Guardar'
MARK_FIRST = 'Primero marca una parte'
MARK_HOW = 'Presiona “{start}” donde empieza una parte y “{end}” donde termina.'
STOP = 'Detener'
STOPPING = 'Deteniendo…'
PROBLEM = 'Parte {number}: {reason}'

# ----- the strip -----
STRIP = 'Línea de tiempo'
STRIP_HELP = 'Haz clic para ir; arrastra el borde de una parte para moverla.'
PART = 'Parte {number}'
SECONDS = '{seconds} s'
TO = 'a'
WILL_START = 'Empezará en {time}'
PART_START = 'Inicio de la parte {number}'
PART_END = 'Final de la parte {number}'
TAKEN = 'Las partes no se pueden encimar.'
REMOVE_PART = 'Quitar la parte {number}'
REMOVE_HERE = 'Quitar esta parte'
PART_TIP = 'Parte {number}: de {start} a {end}, {length}'

# ----- files, jobs and the bottom bar -----
FILE_ONE = '{name}, parte'
FILE_MANY = '{name}, parte {number}'
FILE_TOGETHER = '{name}, partes'
FILE_CUT_OUT = '{name}, más corto'
JOB = Plural('Guardar {count} parte', 'Guardar {count} partes')
JOB_TOGETHER = 'Guardar un video'
STATUS_ONE = 'Guardando la parte.'
STATUS_TOGETHER = 'Uniendo las partes.'
STATUS_MANY = 'Guardando la parte {number} de {count}.'
SAVED = Plural('{count} parte guardada.', '{count} partes guardadas.')
STOPPED = 'Se detuvo. No se guardó nada.'
SAVED_SOME = 'Guardadas: {saved}. Fallaron: {failed}.'
SAVED_TOGETHER = 'Video guardado: {length}.'
