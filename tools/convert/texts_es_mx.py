"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Convertir'
DESCRIPTION = 'Haz tus videos más chicos o cambia su formato'
EXPLORER = 'Convertir con Video Multitool'

# ----- the command line -----
PRESETS = {'smaller': 'Más chico', 'phone': 'Celular', 'discord': 'Discord', 'tv': 'TV', 'custom': 'A tu gusto'}
PRESET_TIPS = {
    'smaller': 'La mejor imagen con el peso que indiques',
    'phone': 'Para cualquier celular, también los viejos',
    'discord': 'Cabe en tu límite de Discord',
    'tv': 'Para una memoria USB en la TV',
    'custom': 'Elige todo tú, o guarda solo el sonido'}
FIT_UNDER = 'Máximo'
FIT_NAME = 'Peso máximo de cada video'
FIT_WRONG = 'Escribe un peso como 100 MB o 1.5 GB.'
AS = 'como'
SOUND_AS = 'Solo sonido, como'
FIT_USUAL = 'Límites comunes'
FIT_SIZES = {'email': '{size}, para un correo', 'usual': '{size}'}
FIT_TIPS = {'email': 'Cabe con Gmail y con Outlook'}
SOUND_FORMATS = {'mp3': 'MP3, solo el sonido', 'm4a': 'M4A, solo el sonido', 'opus': 'Opus, solo el sonido', 'flac': 'FLAC, solo el sonido',
                 'wav': 'WAV, solo el sonido'}
SOUND_FORMAT_TIPS = {'mp3': 'Se reproduce en todas partes', 'm4a': 'Casi siempre se copia, misma calidad',
                     'opus': 'El más ligero; solo en aparatos nuevos', 'flac': 'No pierde nada, la mitad de peso que WAV',
                     'wav': 'No pierde nada; para editar'}
SOUND_QUALITIES = {'high': 'Alta', 'good': 'Buena', 'small': 'Archivo ligero'}
SOUND_QUALITY_SHORT = {'small': 'Ligero'}
KBPS = 'unos {count} kbit/s'
PHONE_WORDS = 'Full HD, 30 cuadros por segundo, MP4'
TV_WORDS = 'Full HD, 60 cuadros por segundo, MP4'
DISCORD_NAMES = {'free': '{size}, cuenta gratis', 'basic': '{size}, Nitro Basic', 'nitro': '{size}, Nitro',
                 'boosted_50': '{size}, servidor mejorado (nivel 2)', 'boosted_100': '{size}, servidor mejorado (nivel 3)'}
DISCORD_TIP = 'Límites de Discord al {date}'
QUALITY = 'Calidad'
QUALITIES = {'same': 'Tal cual (misma calidad)', 'high': 'Alta', 'good': 'Buena', 'small': 'Archivo ligero'}
QUALITY_SHORT = {'same': 'Tal cual'}
QUALITY_TIPS = {'same': 'Rápido: la imagen se copia'}
FORMATS = {'mp4': 'MP4', 'mkv': 'MKV', 'webm': 'WebM', 'mov': 'MOV'}
FORMAT_TIPS = {'mp4': 'Se reproduce casi en todas partes', 'mkv': 'Le cabe todo; no para cualquier celular o TV',
               'webm': 'Para páginas web', 'mov': 'Para programas de Apple'}
FORMAT = 'Formato'
MORE_OPTIONS = 'Más opciones'
FEWER_OPTIONS = 'Menos opciones'
CONVERT = 'Convertir'
CONVERT_SHORT = 'Convertir {count}'
STOP = 'Detener'
STOPPING = 'Deteniendo…'
NOTHING_TO_DO = 'Primero agrega videos'

# ----- more options -----
SIZE = 'Tamaño de imagen'
SIZES = {'same': 'Mismo tamaño', '2160': '4K como máximo', '1440': '1440p como máximo', '1080': 'Full HD como máximo',
         '720': '720p como máximo', '480': '480p como máximo'}
RATE = 'Cuadros por segundo'
RATES = {'same': 'Los mismos', '60': '60 como máximo', '30': '30 como máximo', '24': '24 como máximo'}
CODEC = 'Tipo de video'
CODECS = {'h264': 'H.264', 'hevc': 'H.265', 'av1': 'AV1', 'vp9': 'VP9'}
CODEC_TIPS = {'h264': 'Se reproduce en todas partes', 'hevc': 'Más ligero; solo en aparatos nuevos',
              'av1': 'El más ligero; lento, solo en aparatos nuevos',
              'vp9': 'Para páginas web; lento'}
CODEC_MISSING = 'No es posible en esta computadora'
SOUND = 'Sonido'
SOUNDS = {'small': 'Normal', 'high': 'Alta calidad', 'copy': 'Tal cual', 'none': 'Sin sonido'}
SOUND_SMALLER = {'small': 'Normal', 'high': 'Alta calidad', 'none': 'Sin sonido'}
SOUND_ON_OFF = {'small': 'Con sonido', 'none': 'Sin sonido'}
SOUND_NAMES = {'smaller': SOUND_SMALLER, 'phone': SOUND_ON_OFF, 'discord': SOUND_ON_OFF, 'tv': SOUND_ON_OFF, 'custom': SOUNDS}
SOUND_SMALLER_TIPS = {'high': 'Se usa si cabe'}
GRAPHICS_CARD = 'Usar la tarjeta gráfica'
GRAPHICS_CARD_TIP = 'Mucho más rápido, imagen un poco menos buena'
GRAPHICS_CARD_NONE = 'Aquí no hay tarjeta gráfica que haga este tipo de video'
GRAPHICS_CARD_LOOKING = 'Revisando la tarjeta gráfica…'
BESIDE = 'Guardar junto a los originales'
BESIDE_TIP = 'Los originales se quedan. Si el nombre ya existe, se agrega “ (1)”.'
BESIDE_ON = 'Se guardan junto a los originales'
FOLDERS = 'Conservar carpetas'
FOLDERS_TIP = 'Las mismas carpetas dentro de la carpeta de salida'
BESIDE_CANNOT = 'Su carpeta no acepta archivos. Apaga “Guardar junto a los originales”.'
BESIDE_NO_ROOM = 'No hay espacio suficiente en la unidad del original.'
BESIDE_NOT = 'El video nuevo está en la carpeta de salida, porque no se pudo guardar junto al original.'

# ----- the list -----
COUNT = Plural('{count} video, {size}', '{count} videos, {size}')
COUNT_CHOSEN = '{count} de {total} seleccionados, {size}'
LIST_NAME = 'Videos'
ADD_FILES = 'Agregar archivos…'
ADD_FOLDER = 'Agregar carpeta…'
CLEAR = 'Vaciar lista'
REMOVE_KEY = 'Quitar de la lista los videos seleccionados'
CHOOSE_ALL = 'Seleccionar todos los videos'
CLEAR_TIP = 'Los archivos se quedan. {keys} recupera la lista.'
TAKEN_OFF = Plural('Se quitó {count} video de la lista. {keys} lo recupera.', 'Se quitaron {count} videos de la lista. {keys} los recupera.')
CHOOSE_TITLE = 'Elegir videos'
CHOOSE_FOLDER_TITLE = 'Elegir una carpeta con videos'
VIDEO_FILES = 'Videos'
ALL_FILES = 'Todos los archivos'
DROP_HERE = 'Arrastra aquí tus videos'
CHOOSE_FILES = 'Elegir archivos…'
CHOOSE_FOLDER = 'Elegir carpeta…'

READING = 'Leyendo'
READY = 'Preparado'
WAITING = 'En espera'
DONE = 'Terminado'
FAILED = 'Falló'
STOPPED = 'Detenido'
SOUND_ONLY = 'Este archivo no tiene imagen, solo sonido.'
TO = 'a'
SHOW_FILE = 'Mostrar archivo'
PLAY = 'Reproducir'
CONVERT_AGAIN = 'Convertir otra vez'
RESULTS = Plural('{count} listo: {before} a {after}, {change}', '{count} listos: {before} a {after}, {change}')
TRY_AGAIN = 'Reintentar'
CHOOSE_FILE = 'Elegir archivo…'
TAKE_OFF = 'Quitar de la lista'
TAKE_OFF_WORKING = 'Detener y quitar de la lista'
NOTES = 'Diferente del original'
AFTER = 'quedará en unos {size}'
COPIED = 'se copia, misma calidad'
SAVE_UP_TO = 'Guardar hasta {time}'
SAVED_UP_TO = 'Se guardó hasta {time}. Después de ahí, el original está dañado.'
OTHER_FILE = 'Elegir otro archivo…'
DETAILS_TITLE = 'Detalles'
DETAILS_LINE = '{name}: {state}'
DETAILS_ORIGINAL = 'El original: {facts}'
DETAILS_MADE = 'Archivo nuevo: {facts}'
DETAILS_EXPECTED = 'Se espera: {facts}'
SHOW_ORIGINAL = 'Mostrar el original'
ROW_NAME = '{name}, {state}'
ROW_PERCENT = '{percent}%'

# ----- what a crash left undone -----
LEFT_ALL = Plural('La última vez quedó {count} video sin terminar.', 'La última vez quedaron {count} videos sin terminar.')
LEFT_SOME = Plural('La última vez quedó {count} de {total} videos sin terminar.', 'La última vez quedaron {count} de {total} videos sin terminar.')
PUT_BACK = Plural('Recuperarlo', 'Recuperarlos')
PUT_BACK_TIP = 'Con las mismas opciones. Nada empieza solo.'
FORGET = 'No, gracias'

# ----- jobs and the bottom bar -----
JOB_ADD = 'Agregar videos'
JOB_CONVERT = Plural('Convertir {count} video', 'Convertir {count} videos')
STATUS_ONE = 'Convirtiendo.'
STATUS_MANY = 'Convirtiendo {number} de {count}.'
SUMMARY = Plural('{count} video convertido.', '{count} videos convertidos.')
SUMMARY_FAILED = 'Convertidos: {done}. Fallaron: {failed}. La lista dice por qué.'
SUMMARY_ELSEWHERE = Plural('{count} quedó en la carpeta de salida, no junto a su original.',
                           '{count} quedaron en la carpeta de salida, no junto a sus originales.')
