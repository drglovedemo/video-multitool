"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Recortar'
DESCRIPTION = 'Guarda una o más partes de un video'

# ----- nothing open -----
DROP_HERE = 'Arrastra aquí un video'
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
OTHER_YES = 'Abrir sin guardar'
OTHER_KEPT = 'Sigue abierto el video que ya estaba.'
CLOSE_TITLE = '¿Cerrar sin guardar las partes?'
CLOSE_YES = 'Cerrar'
CLOSE_NO = 'Seguir trabajando'

# ----- left -----
RATE = '{rate} cuadros/s'
OPEN_ANOTHER = 'Abrir otro…'
NOW = 'En qué momento va el video'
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
SPLIT_TIP = 'Marca todo el video en pedazos de la misma duración'
STOPS = 'Termina en {time}'
STOPS_TIP = 'Este archivo no está completo, como cuando se detiene una descarga: no hay nada que ver después de {time}. Puedes guardar partes de antes.'

# ----- split into equal pieces -----
SPLIT_TITLE = 'Dividir en pedazos iguales'
SPLIT_HOW = 'Cómo dividir'
SPLIT_WAYS = {'every': 'Por duración', 'into': 'Por cantidad'}
SPLIT_EVERY = 'Duración de cada pedazo'
SPLIT_INTO = 'Cantidad de pedazos'
SPLIT_GIVES = Plural('{count} pedazo de {length}', '{count} pedazos de {length}')
SPLIT_LAST = '{pieces}, el último de {last}'
SPLIT_TOO_MANY = 'Serían {count} pedazos. Se pueden hasta {most}.'
SPLIT_SHORT = 'Los pedazos serían demasiado cortos.'
SPLIT_REPLACES = 'Esto reemplaza las marcas que tienes ahora. Deshacer las recupera.'
SPLIT_MARK = 'Marcar los pedazos'
CANCEL = 'Cancelar'

# ----- right -----
HOW = 'Cómo cortar'
HOWS = {'exact': 'Exacto', 'lossless': 'Rápido'}
WAY = 'En qué se convierten las partes marcadas'
WAYS = {'separate': 'Archivos separados', 'together': 'Un solo video', 'cut_out': 'Quitar lo marcado'}
WAY_TIPS = {'separate': 'Cada parte marcada se guarda en su propio archivo', 'together': 'Las partes marcadas forman un solo video, una tras otra',
            'cut_out': 'Lo que marcaste se quita. Todo lo demás forma un solo video'}
LIMIT = 'Peso máximo'
LIMIT_HINT = 'sin límite'
LIMIT_TIP = 'Por ejemplo 100 MB o 1.5 GB; {email} MB caben en un correo, y un número solo son MB. Vacío es sin límite. Si son varios archivos, vale para cada uno.'
LIMIT_WRONG = 'Escribe un tamaño como 20 MB o 1.5 GB, o déjalo vacío.'
EXACT_NOTE = 'Corta justo en tus marcas.'
TOGETHER_NOTE = 'Las partes marcadas forman un solo video, una tras otra.'
CUT_OUT_NOTE = 'Lo que marcaste se quita; el resto forma un solo video.'
MADE_ANEW = 'El video se convierte en alta calidad, y eso tarda un poco.'
MADE_TO_FIT = 'El video se convierte, tan bien como se puede en {size}.'
ONLY_EXACT = 'Un solo video siempre se convierte. Rápido solo sirve para archivos separados.'
NOTHING_LEFT = 'Todo está marcado, así que no quedaría nada.'
LOSSLESS_NOTE = ('Conserva la calidad original, pero una parte solo puede empezar en ciertos puntos. Lo de color ámbar se '
                 'agrega antes de tu marca.')
LOSSLESS_LOOKING = 'Buscando los puntos donde puede empezar una parte…'
LOSSLESS_NONE = 'Este video no tiene puntos donde pueda empezar un corte rápido. Usa Exacto.'
SAVE = Plural('Guardar {count} parte', 'Guardar {count} partes')
SAVE_TOGETHER = 'Guardar un video'
SAVE_NONE = 'Guardar'
MARK_FIRST = 'Primero marca una parte'
MARK_HOW = 'Ve a donde empieza la parte y presiona “{start}”. Luego ve a donde termina y presiona “{end}”.'
STOP = 'Detener'
STOPPING = 'Deteniendo…'
PROBLEM = 'Parte {number}: {reason}'

# ----- the strip -----
STRIP = 'El video de principio a fin'
STRIP_HELP = 'Haz clic o arrastra para ir a un momento. Arrastra un borde de una parte para moverla.'
PART = 'Parte {number}'
SECONDS = '{seconds} s'
TO = 'a'
WILL_START = 'Empezará en {time}'
PART_START = 'Inicio de la parte {number}'
PART_END = 'Final de la parte {number}'
TAKEN = 'En ese momento hay otra parte. Las partes no se pueden encimar.'
REMOVE_PART = 'Quitar la parte {number}'
REMOVE_HERE = 'Quitar la parte de este momento'
PART_TIP = 'Parte {number}: de {start} a {end}, {length}'

# ----- files, jobs and the bottom bar -----
FILE_ONE = '{name}, parte'
FILE_MANY = '{name}, parte {number}'
FILE_TOGETHER = '{name}, partes'
FILE_CUT_OUT = '{name}, más corto'
JOB = Plural('Guardar {count} parte', 'Guardar {count} partes')
JOB_TOGETHER = 'Guardar un video'
STATUS_ONE = 'Guardando la parte.'
STATUS_TOGETHER = 'Creando un video con las partes.'
STATUS_MANY = 'Guardando la parte {number} de {count}.'
SAVED = Plural('{count} parte guardada.', '{count} partes guardadas.')
STOPPED = 'Se detuvo. No se guardó nada.'
SAVED_SOME = 'Guardadas: {saved}. Fallaron: {failed}.'
SAVED_TOGETHER = 'Un video guardado, dura {length}.'
