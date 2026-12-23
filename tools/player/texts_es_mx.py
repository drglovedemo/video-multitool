"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Reproductor'
DESCRIPTION = 'Mira videos y escucha música'

# ----- nothing open -----
DROP_HERE = 'Arrastra videos aquí'
CHOOSE_FILES = 'Elegir archivos…'
CHOOSE_FOLDER = 'Elegir carpeta…'
CHOOSE_TITLE = 'Elegir videos o música'
CHOOSE_FOLDER_TITLE = 'Elegir una carpeta con videos o música'
MEDIA_FILES = 'Videos y música'
ALL_FILES = 'Todos los archivos'
ADDING = 'Agregando archivos'

# ----- in the picture's place -----
OPENING = 'Abriendo…'
CHOOSE_ONE = 'Haz doble clic en un video de la lista para reproducirlo.'
ONLY_SOUND = 'Este archivo solo tiene sonido.'
IN_SMALL_WINDOW = 'La imagen está en la ventana pequeña.'

# ----- what is wrong -----
GONE = '“{name}” ya no está donde estaba. Regrésalo a su lugar o quítalo de la lista.'
UNREADABLE = 'No se pudo leer “{name}”. Revisa que la unidad esté conectada.'
CANNOT_PLAY = '“{name}” no se puede reproducir aquí: su formato es muy poco común. Conviértelo a uno común y se reproducirá.'
TO_CONVERT = 'Enviar a Convertir'
ROW_GONE = 'No se encontró'
ROW_PROBLEM = 'No se puede reproducir'

# ----- above the picture -----
SMALL_WINDOW = 'Ventana pequeña'
SMALL_TIP = 'Una imagen pequeña que se queda encima de las demás ventanas'
FULL_SCREEN = 'Pantalla completa'
LEAVE_FULL_SCREEN = 'Salir de pantalla completa'
BACK_TO_APP = 'Volver a la app'
CLOSE = 'Cerrar'

# ----- the line of controls -----
NOW = 'Tiempo reproducido'
LENGTH = 'Duración'
STRIP = 'El video de principio a fin'
STRIP_HELP = 'Haz clic o arrastra para ir a un momento.'
PLAY = 'Reproducir'
PAUSE = 'Pausa'
PREVIOUS = 'Archivo anterior'
NEXT = 'Archivo siguiente'
VOLUME = 'Volumen'
MUTE = 'Quitar el sonido'
UNMUTE = 'Poner el sonido'
MUTED = 'Mudo'
SPEED = 'Velocidad'
SOUND = 'Sonido'
SOUND_TIP = 'Qué pista de sonido oyes'
ONE_SOUND = 'Este archivo solo tiene una pista de sonido'
NO_SOUND = 'Este archivo no tiene sonido'
SUBTITLES = 'Subtítulos'
SUBTITLES_TIP = 'Los subtítulos que trae el archivo'
NO_SUBTITLES = 'Este archivo no trae subtítulos'
SUBTITLES_OFF = 'Sin subtítulos'
PICTURE_SUBTITLES = 'Estos subtítulos son imágenes, no texto, y no se pueden mostrar aquí'
TRACK = 'Pista {number}'
NOTHING_OPEN = 'No hay nada abierto'

# ----- the queue -----
QUEUE = 'Lista'
ADD = 'Agregar…'
MORE = 'Más para la lista'
SHUFFLE = 'Orden al azar'
REPEAT_ALL = 'Repetir la lista'
REPEAT_ONE = 'Repetir este archivo'
CLEAR = 'Vaciar la lista'
QUEUE_HELP = 'Con doble clic se reproduce un archivo. Arrastra los archivos para cambiar su orden.'
PLAYING = 'Reproduciendo'
PAUSED = 'En pausa'
PLAY_NOW = 'Reproducir'
PLAY_NEXT = 'Reproducir después'
MOVE_UP = 'Subir'
MOVE_DOWN = 'Bajar'
REMOVE = 'Quitar de la lista'
SHOW_FILE = 'Mostrar archivo'
ROW_NAME = '{name}: {state}'

# ----- the equalizer -----
EQUALIZER = 'Ecualizador'
PRESET = 'Ajuste'
PRESETS = {'flat': 'Sin cambios', 'voices': 'Voces claras', 'bass': 'Más graves', 'treble': 'Más agudos',
           'night': 'Noche tranquila', 'own': 'El tuyo'}
BAND = 'Tonos cerca de {hertz} Hz'
EQUALIZER_NOTE = 'Cuando subes una banda, lo demás baja un poco para que nada suene distorsionado.'
NO_EQUALIZER = 'El ecualizador no se puede usar en esta computadora.'
BACK_TO_QUEUE = 'Mostrar la lista'

# ----- keys -----
KEY_BACK = Plural('{count} segundo atrás', '{count} segundos atrás')
KEY_ON = Plural('{count} segundo adelante', '{count} segundos adelante')
KEY_FRAME_BACK = 'Un cuadro atrás'
KEY_FRAME_ON = 'Un cuadro adelante'
KEY_LOUDER = 'Más volumen'
KEY_QUIETER = 'Menos volumen'
KEY_FASTER = 'Más rápido'
KEY_SLOWER = 'Más lento'
KEY_SUBTITLES = 'Subtítulos siguientes'
KEY_SOUND = 'Pista de sonido siguiente'
KEY_LEAVE = 'Salir de pantalla completa o de la ventana pequeña'
