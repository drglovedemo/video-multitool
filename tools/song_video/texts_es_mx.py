"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Canción a video'
DESCRIPTION = 'Crea videos con canciones e imágenes'
EXPLORER = 'Crear un video de canción con Video Multitool'

# ----- nothing here yet -----
DROP_HERE = 'Arrastra aquí canciones e imágenes'
DROP_NOTE = 'Un video por canción. Sin imágenes, se usa su portada.'
CHOOSE_FILES = 'Elegir archivos…'
CHOOSE_TITLE = 'Elegir canciones e imágenes'
CHOOSE_PICTURES_TITLE = 'Elegir imágenes'
SONGS_AND_PICTURES = 'Canciones e imágenes'
SONGS = 'Canciones'
PICTURES = 'Imágenes'
ALL_FILES = 'Todos los archivos'

# ----- the command line -----
SHAPES = {'9:16': 'Vertical 9:16', '4:5': '4:5', '1:1': 'Cuadrado 1:1', '16:9': 'Ancho 16:9'}
SHAPE_TIPS = {
    '9:16': 'Reels, TikTok, Shorts, Historias (1080 × 1920)',
    '4:5': 'Feed de Instagram (1080 × 1350)',
    '1:1': 'Como una portada (1080 × 1080)',
    '16:9': 'Ancho, para YouTube (1920 × 1080)',
}
FITS = {'blur': 'Fondo borroso', 'fill': 'Llenar y recortar', 'plain': 'Fondo de color'}
FIT_TIPS = {
    'blur': 'La imagen completa sobre una copia borrosa',
    'fill': 'Llena el video; lo que sobra se recorta',
    'plain': 'La imagen completa sobre un color',
}
FIT = 'Ajuste de la imagen'
COLOURS = {'black': 'Negro', 'white': 'Blanco'}
OTHER_COLOUR = 'Otro color…'
COLOUR = 'Color de fondo'
MAKE = Plural('Crear video', 'Crear {count} videos')
STOP = 'Detener'
STOPPING = 'Deteniendo…'
NOTHING_TO_MAKE = 'Primero agrega una canción'
NONE_READABLE = 'No se puede leer ninguna canción. Agrega otra'
PICTURE_FIRST = 'Primero agrega una imagen'
STILL_READING = 'Todavía se leen las canciones'

# ----- the list -----
COUNT = Plural('{count} canción', '{count} canciones')
ADD_SONGS = 'Agregar canciones…'
CLEAR = 'Vaciar lista'
CLEAR_TIP = 'Tus archivos se quedan donde están'
CLEARED = 'Lista vaciada. {keys} la recupera.'
READING = 'Leyendo'
READY = 'Preparada'
WAITING = 'En espera'
DONE = 'Terminado'
FAILED = 'Falló'
STOPPED = 'Detenido'
NO_PICTURE = 'Sin imagen'
PERCENT = '{percent}%'
PART_OF = '{part} de {whole}'
SHOW_ORIGINAL = 'Mostrar la canción'
TAKE_OFF = 'Quitar de la lista'
ROW_NAME = '{name}, {state}'

# ----- pictures of the open song -----
PICTURE_OF = 'Imagen {number} de {count}: {name}'
ONE_PICTURE = 'Imagen: {name}'
THE_COVER = 'La portada de la canción'
NONE_YET = 'Sin imagen'
ADD_PICTURES = 'Agregar imágenes…'
EARLIER = 'Imagen antes'
LATER = 'Imagen después'
REMOVE_PICTURE = 'Quitar imagen'
ASK_PICTURE = 'Sin portada. Arrastra aquí una imagen.'
PREVIEW = 'Vista del video'

# ----- the part and the fades -----
FADE_IN = 'Entrada gradual'
FADE_OUT = 'Salida gradual'
FADE_IN_TIP = 'El sonido empieza bajito'
FADE_OUT_TIP = 'El sonido se desvanece al final'
NO_FADE = 'No'
FADE_SECONDS = '{seconds} s'
PLAY = 'Reproducir'
PAUSE = 'Pausar'
TO_START = 'Inicio de la parte'
NOW = 'Tiempo en la canción'
START_HERE = 'Empezar aquí'
END_HERE = 'Terminar aquí'
WHOLE_SONG = 'Canción completa'
WHOLE_LENGTH = 'Canción completa, {length}'
PART_BETWEEN = 'a'
BEGINS = 'Inicio del video'
ENDS = 'Fin del video'
SECOND_BACK = 'Un segundo atrás'
SECOND_ON = 'Un segundo adelante'
SONG_BEFORE = 'Canción de arriba'
SONG_AFTER = 'Canción de abajo'
STRIP = 'La canción completa'
STRIP_HELP = 'Haz clic para saltar. Arrastra un borde para elegir la parte.'

# ----- hints -----
HINT_SHORT = 'Cabe en TikTok, Reels, Shorts e Historias.'
HINT_SHORT_WIDE = 'Cabe en TikTok, Reels e Historias. Shorts pide cuadrado o vertical.'
HINT_MIDDLE = 'Cabe en TikTok, Reels y Shorts. Una Historia muestra 60 segundos.'
HINT_MIDDLE_WIDE = 'Cabe en TikTok y Reels. Shorts pide cuadrado o vertical.'
HINT_LONG = 'Más de 3 minutos: el Reel llega solo a tus seguidores y no es un Short.'
HINT_LONG_WIDE = 'Más de 3 minutos: el Reel llega solo a tus seguidores.'
HINT_TIP = ('Consultado el {date}; puede cambiar. YouTube bloquea un Short de más de 1 minuto si otra persona reclama su '
            'música.')

# ----- after a crash -----
LEFT_ALL = Plural('La última vez quedó {count} video sin terminar.', 'La última vez quedaron {count} videos sin terminar.')
LEFT_SOME = Plural('La última vez quedó {count} de {total} videos sin terminar.', 'La última vez quedaron {count} de {total} videos sin terminar.')
PUT_BACK = Plural('Recuperarlo', 'Recuperarlos')
PUT_BACK_TIP = 'Como estaban. Nada empieza hasta que presiones Crear'
FORGET = 'No, gracias'

# ----- problems -----
IS_VIDEO = 'Esto es un video, no una canción ni una imagen.'
NOT_A_SONG = 'No se puede leer como canción. Puede estar dañado o incompleto.'
NO_SOUND = 'Este archivo no tiene sonido.'
NOTHING_TO_HEAR = 'El sonido no se puede reproducir. El archivo puede estar dañado.'
ENDS_EARLY = 'La canción termina antes de lo que dice su archivo. Puede estar dañada.'
PICTURE_BROKEN = 'La imagen “{name}” no se puede abrir. Puede estar dañada.'
COVER_BROKEN = 'La portada de la canción no se puede abrir. Agrega una imagen.'
PICTURE_KIND = '“{name}” no se agregó: las imágenes pueden ser JPG, PNG, WebP, HEIC o AVIF.'
ALREADY = Plural('Esa canción ya está en la lista.', 'Esas canciones ya están en la lista.')
SONG_FIRST = 'Primero agrega una canción y después sus imágenes.'
NO_PICTURE_NOTE = 'Todavía sin imagen. Agrega una para crear este video.'
SONG_CHANGED = 'La canción cambió después de agregarla. Quítala y agrégala otra vez.'

# ----- jobs -----
JOB_ADD = 'Agregar canciones'
JOB_MAKE = Plural('Crear {count} video de canción', 'Crear {count} videos de canciones')
STATUS_ONE = 'Creando el video.'
STATUS_MANY = 'Creando el video {number} de {count}.'
SUMMARY = Plural('{count} video creado.', '{count} videos creados.')
SUMMARY_FAILED = 'Creados: {done}. Fallaron: {failed}. La lista dice por qué.'
THIS_FAILED = 'Este falló: {reason}'
