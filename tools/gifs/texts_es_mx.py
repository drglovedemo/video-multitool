"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'GIF y cuadros'
DESCRIPTION = 'Haz un GIF, guarda imágenes fijas o una hoja de cuadros de un video'

# ----- nothing open -----
DROP_HERE = 'Arrastra un video aquí'
CHOOSE_FILE = 'Elegir archivo…'
CHOOSE_TITLE = 'Elegir un video'
VIDEO_FILES = 'Videos'
ALL_FILES = 'Todos los archivos'
OPENING = 'Abriendo…'
SOUND_ONLY = '{name} no tiene imagen, solo sonido.'
LENGTH_UNKNOWN = 'No se puede leer cuánto dura {name}, así que no se puede usar aquí.'
ONE_AT_A_TIME = 'GIF y cuadros trabaja con un video a la vez. Se abrió el primero.'

# ----- left -----
FACTS = '{width}×{height}  {length}'
RATE = '{rate} fps'
OPEN_ANOTHER = 'Abrir otro…'
NOW = 'En qué momento va el video'
MARK_BEFORE = 'Inicio de la parte'
FRAME_BACK = 'Un cuadro atrás'
PLAY = 'Reproducir'
PAUSE = 'Pausa'
FRAME_ON = 'Un cuadro adelante'
MARK_AFTER = 'Final de la parte'
SECOND_BACK = 'Un segundo atrás'
SECOND_ON = 'Un segundo adelante'
START_HERE = 'Empezar parte aquí'
END_HERE = 'Terminar parte aquí'
CLEAR_MARK = 'Borrar las marcas'

# ----- right -----
MODES = {'animation': 'Animación', 'stills': 'Fotos', 'sheet': 'Hoja'}
MODE_NAME = 'Qué hacer'
MODE_TIPS = {'animation': 'Un GIF o WebP animado de la parte marcada', 'stills': 'Imágenes fijas en PNG o JPG',
             'sheet': 'Una imagen con una cuadrícula de cuadros y sus tiempos'}
FORMAT = 'Formato'
FORMAT_TIPS = {'gif': 'Se ve en todas partes, 256 colores', 'webp': 'Más ligero y con más colores; solo en apps nuevas'}
SIZE = 'Tamaño'
SIZE_ORIGINAL = 'Completo'
SIZE_TIP = 'El lado más largo de la imagen. Nunca se hace más grande que el video.'
FPS = 'Cuadros por segundo'
FPS_TIP = 'Solo se ofrecen velocidades que se reproducen bien.'
LOOP = 'Repetir'
LOOPS = {'forever': 'Siempre', 'once': 'Una vez'}
LIMIT = 'Peso máximo, MB'
LIMIT_HINT = 'sin límite'
LIMIT_TIP = 'Por ejemplo 5 MB o 500 KB. La imagen se hace más chica hasta que el archivo quepa; vacío es sin límite.'
LIMIT_WRONG = 'Escribe un tamaño como 5 MB o 500 KB, o déjalo vacío.'
WHICH = 'Guardar'
WHICHES = {'frame': 'Este cuadro', 'every': 'Varios'}
WHICH_TIPS = {'frame': 'El cuadro que se ve ahora', 'every': 'Una imagen cada tantos segundos'}
EVERY = 'Una cada'
SECONDS_UNIT = 's'
ACROSS = 'A lo ancho'
DOWN = 'A lo alto'
TYPE = 'Tipo'
TYPES = {'png': 'PNG', 'jpg': 'JPG'}

# what will come out
NOTE_ANIMATION = Plural('{width}×{height}, {count} cuadro', '{width}×{height}, {count} cuadros')
NOTE_FRAME = 'Guarda el cuadro que ves, {width}×{height}.'
NOTE_STILLS = Plural('Saca {count} imagen de {what}.', 'Saca {count} imágenes de {what}.')
NOTE_SHEET = Plural('{count} cuadro de {what}, {width}×{height} px.', '{count} cuadros de {what}, {width}×{height} px.')
THE_VIDEO = 'todo el video'
THE_PART = 'la parte marcada'
TOO_LONG = 'Una animación puede durar {most} como máximo. Marca una parte más corta.'
TOO_MANY = 'Serían {count} imágenes; {most} como máximo. Deja más segundos entre ellas.'
TOO_SHORT = 'La parte es demasiado corta. Marca una más larga.'

# ----- buttons -----
MAKE_GIF = 'Hacer GIF'
MAKE_WEBP = 'Hacer WebP'
SAVE_FRAME = 'Guardar cuadro'
SAVE_STILLS = Plural('Guardar {count} imagen', 'Guardar {count} imágenes')
MAKE_SHEET = 'Hacer hoja'
STOP = 'Detener'
STOPPING = 'Deteniendo…'
SHOW_FILE = 'Mostrar archivo'
SHOW_FILES = 'Mostrar archivos'

# ----- the strip -----
STRIP = 'El video de principio a fin'
STRIP_HELP = ('Haz clic o arrastra para ir a un momento. Arrastra una orilla de la parte para moverla. Las rayitas muestran dónde '
              'se sacan las imágenes.')
RANGE = '{start} a {end}'
SECONDS = '{seconds} s'
PART_TIP = 'La parte: de {start} a {end}, {length}'

# ----- jobs, results and the bottom bar -----
JOB_GIF = 'Hacer un GIF'
JOB_WEBP = 'Hacer un WebP'
JOB_STILLS = Plural('Guardar {count} imagen', 'Guardar {count} imágenes')
JOB_SHEET = 'Hacer una hoja de cuadros'
STATUS_ANIMATION = 'Haciendo el {kind}.'
STATUS_AGAIN = 'Quedó muy pesado, haciéndolo más chico (intento {number}).'
STATUS_STILLS = 'Guardando la imagen {number} de {count}.'
STATUS_SHEET = 'Leyendo el cuadro {number} de {count} para la hoja.'
DONE_ANIMATION = 'Guardado: {size}, {width}×{height}, {length}.'
DONE_STILLS = Plural('{count} imagen guardada.', '{count} imágenes guardadas.')
DONE_SHEET = 'Hoja de cuadros guardada: {size}.'
STOPPED = 'Se detuvo. No se guardó nada.'
MADE_SMALLER = 'Se redujo a {width}×{height}, {rate} cuadros/s.'
SMALL_DAMAGE = 'Se puede notar un pequeño daño.'
NOTHING_MOVES = 'Nada se mueve: es imagen fija.'
CANNOT_FIT = ('Aun a {width}×{height} y {rate} cuadros por segundo pesa más de {limit}. Pide {smallest} o más.')
CANNOT_FIT_PART = 'O marca una parte de unos {seconds} s.'
CHECK_TOO_BIG = 'El archivo salió de {made}, más de los {limit} que pediste, así que no se guardó.'
CHECK_UNREADABLE = 'No se puede leer el archivo terminado, así que no se guardó.'
CHECK_WRONG = 'El archivo terminado no dura o no mide lo que debería, así que no se guardó. Puede que el video esté dañado.'
CANNOT_MAKE = 'No se pudo hacer nada con esta parte. Puede que el video esté dañado o incompleto.'
NO_GIF = 'Esta copia de ffmpeg no puede hacer GIF. Vuelve a instalarlo en Configuración › Programas.'
NO_WEBP = 'Esta copia de ffmpeg no puede hacer WebP. Elige GIF o vuelve a instalar ffmpeg en Configuración › Programas.'
NO_HDR = 'Este video es HDR y esta copia de ffmpeg no puede pasarlo a colores normales. Vuelve a instalarlo en Configuración › Programas.'
NOT_WRITTEN = 'No se pudo escribir la imagen. Revisa la carpeta de resultados en Configuración.'
SHEET_TOO_BIG = 'Esa hoja sería demasiado grande para dibujarla. Elige menos cuadros.'

# ----- file names -----
FILE_STILL = '{name}, {time}'
FILE_SHEET = '{name}, hoja de cuadros'
FOLDER_STILLS = '{name}, imágenes'
SHEET_PART = 'parte de {start} a {end}'
