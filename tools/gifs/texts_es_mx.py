"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'GIF y cuadros'
DESCRIPTION = 'GIF, fotos y hojas de fotos de un video'
EXPLORER = 'Crear un GIF con Video Multitool'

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

# ----- left -----
FACTS = '{width}×{height}  {length}'
RATE = '{rate} cuadros/s'
OPEN_ANOTHER = 'Abrir otro…'
STOPS = 'Termina en {time}'
STOPS_TIP = 'Archivo incompleto (¿descarga cortada?): no hay nada después de {time}.'
NOW = 'Momento'
MARK_BEFORE = 'Inicio de la parte'
FRAME_BACK = 'Un cuadro atrás'
PLAY = 'Reproducir'
PAUSE = 'Pausar'
FRAME_ON = 'Un cuadro adelante'
MARK_AFTER = 'Final de la parte'
SECOND_BACK = 'Un segundo atrás'
SECOND_ON = 'Un segundo adelante'
START_HERE = 'Empezar parte aquí'
END_HERE = 'Terminar parte aquí'
CLEAR_MARK = 'Borrar marcas'

# ----- right -----
MODES = {'animation': 'Animación', 'stills': 'Fotos', 'sheet': 'Hoja'}
MODE_NAME = 'Qué crear'
MODE_TIPS = {'animation': 'GIF o WebP de la parte marcada', 'stills': 'Fotos sueltas en PNG o JPG',
             'sheet': 'Muchas fotos pequeñas en una página, con su tiempo'}
FORMAT = 'Formato'
FORMAT_TIPS = {'gif': 'Se ve en todas partes, 256 colores', 'webp': 'Más ligero, más colores; solo apps nuevas'}
SIZE = 'Tamaño'
SIZE_ORIGINAL = 'Completo'
SIZE_TIP = 'El lado más largo; nunca más grande que el video.'
FPS = 'Cuadros por segundo'
FPS_TIP = 'Más: más fluido, más pesado.'
LOOP = 'Repetir'
LOOPS = {'forever': 'Siempre', 'once': 'Una vez'}
LIMIT = 'Peso máximo'
LIMIT_HINT = 'sin límite'
LIMIT_TIP = 'P. ej. 5 MB. La imagen se achica hasta caber. Vacío: sin límite.'
LIMIT_WRONG = 'Escribe un peso como 5 MB, o déjalo vacío.'
WHICH = 'Guardar'
WHICHES = {'frame': 'Este cuadro', 'every': 'Varios'}
WHICH_TIPS = {'frame': 'El cuadro en pantalla', 'every': 'Una foto cada tantos segundos'}
EVERY = 'Una cada'
SECONDS_UNIT = 's'
ACROSS = 'A lo ancho'
DOWN = 'A lo alto'
TYPE = 'Tipo'
TYPES = {'png': 'PNG', 'jpg': 'JPG'}

# what will come out
NOTE_ANIMATION = Plural('{width}×{height}, {count} cuadro', '{width}×{height}, {count} cuadros')
NOTE_FRAME = 'Este cuadro, {width}×{height}.'
NOTE_STILLS = Plural('{count} foto de {what}.', '{count} fotos de {what}.')
NOTE_SHEET = Plural('{count} cuadro de {what}, {width}×{height} px.', '{count} cuadros de {what}, {width}×{height} px.')
THE_VIDEO = 'todo el video'
THE_PART = 'la parte marcada'
TOO_LONG = 'Animaciones: máximo {most}. Marca una parte más corta.'
TOO_MANY = '{count} fotos; máximo {most}. Pon más segundos.'
TOO_SHORT = 'Parte muy corta; marca una más larga.'

# ----- buttons -----
MAKE_GIF = 'Crear GIF'
MAKE_WEBP = 'Crear WebP'
SAVE_FRAME = 'Guardar cuadro'
SAVE_STILLS = Plural('Guardar {count} foto', 'Guardar {count} fotos')
MAKE_SHEET = 'Crear hoja'
MAKE_KEY = 'Crear o guardar'
STOP = 'Detener'
STOPPING = 'Deteniendo…'

# ----- the strip -----
STRIP = 'Línea de tiempo'
STRIP_HELP = 'Haz clic para ir; arrastra un borde de la parte. Las rayitas son las fotos.'
TO = 'a'
PART_START = 'Inicio de la parte'
PART_END = 'Final de la parte'
NO_ROOM = 'Ahí no cabe una parte.'
SECONDS = '{seconds} s'
PART_TIP = 'La parte: de {start} a {end}, {length}'

# ----- jobs, results and the bottom bar -----
JOB_GIF = 'Crear un GIF'
JOB_WEBP = 'Crear un WebP'
JOB_STILLS = Plural('Guardar {count} foto', 'Guardar {count} fotos')
JOB_SHEET = 'Crear una hoja de fotos'
STATUS_ANIMATION = 'Creando el {kind}.'
STATUS_AGAIN = 'Quedó muy pesado, se hace más chico (intento {number}).'
STATUS_STILLS = 'Guardando la foto {number} de {count}.'
STATUS_SHEET = 'Leyendo el cuadro {number} de {count}.'
DONE_ANIMATION = 'Guardado: {size}, {width}×{height}, {length}.'
DONE_STILLS = Plural('{count} foto guardada.', '{count} fotos guardadas.')
DONE_SHEET = 'Hoja guardada: {size}.'
STOPPED = 'Se detuvo. No se guardó nada.'
MADE_SMALLER = 'Se redujo a {width}×{height}, {rate} cuadros/s.'
SMALL_DAMAGE = 'Se puede notar un pequeño daño.'
NOTHING_MOVES = 'Nada se mueve: es imagen fija.'
CANNOT_FIT = 'Aun a {width}×{height} y {rate} cuadros/s pasa de {limit}. Pide {smallest} o más.'
CANNOT_FIT_PART = 'O marca unos {seconds} s.'
CHECK_TOO_BIG = 'No se guardó: salió de {made}, más de {limit}.'
CHECK_UNREADABLE = 'No se guardó: no se puede leer el archivo terminado.'
CHECK_WRONG = 'No se guardó: duración o tamaño incorrectos. El video puede estar dañado.'
CANNOT_MAKE = 'No se pudo crear nada. El video puede estar dañado o incompleto.'
NO_GIF = 'Este motor de video no crea GIF. Reinstálalo en Configuración › Avanzado.'
NO_WEBP = 'Este motor de video no crea WebP. Elige GIF, o reinstálalo en Configuración › Avanzado.'
NO_HDR = 'Este motor de video no convierte colores HDR. Reinstálalo en Configuración › Avanzado.'
NOT_WRITTEN = 'No se guardó la imagen. Revisa la carpeta de salida en Configuración.'
SHEET_TOO_BIG = 'Hoja demasiado grande. Elige menos cuadros.'

# ----- file names -----
FILE_STILL = '{name}, {time}'
FILE_SHEET = '{name}, hoja de fotos'
FOLDER_STILLS = '{name}, fotos'
SHEET_PART = 'parte de {start} a {end}'
