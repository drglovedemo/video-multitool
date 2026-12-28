"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Canción a video'
DESCRIPTION = 'Convierte una canción y fotos en un video para Instagram, TikTok o YouTube'

# ----- nothing here yet -----
DROP_HERE = 'Arrastra aquí canciones e imágenes'
DROP_NOTE = 'Cada canción se vuelve un video. Varias imágenes se reparten la canción por igual. Si no hay imagen, se usa la portada que trae la canción.'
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
    '9:16': 'Vertical, para Reels, TikTok, Shorts e Historias (1080 × 1920)',
    '4:5': 'Un poco más alto que ancho, para el feed de Instagram (1080 × 1350)',
    '1:1': 'Cuadrado, como una portada (1080 × 1080)',
    '16:9': 'Horizontal, para YouTube (1920 × 1080)',
}
FITS = {'blur': 'Copia borrosa atrás', 'fill': 'Llenar y recortar', 'plain': 'Color liso atrás'}
FIT_TIPS = {
    'blur': 'La imagen completa, delante de una copia grande y borrosa de ella misma',
    'fill': 'La imagen llena el video; lo que no cabe se recorta',
    'plain': 'La imagen completa, delante de un solo color',
}
FIT = 'Cómo llena la imagen el formato'
COLOURS = {'black': 'Negro', 'white': 'Blanco'}
OTHER_COLOUR = 'Otro color…'
COLOUR = 'Color detrás de la imagen'
MAKE = Plural('Crear video', 'Crear {count} videos')
STOP = 'Detener'
STOPPING = 'Deteniendo…'
NOTHING_TO_MAKE = 'Primero agrega una canción'
NONE_READABLE = 'Ninguna canción de la lista se puede leer. Agrega otra'
PICTURE_FIRST = 'Primero agrega una imagen'
STILL_READING = 'Todavía se están leyendo las canciones'

# ----- the list -----
COUNT = Plural('{count} canción', '{count} canciones')
ADD_SONGS = 'Agregar canciones…'
CLEAR = 'Vaciar lista'
CLEAR_TIP = 'Vacía la lista. Los archivos se quedan donde están.'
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
THE_COVER = 'Imagen: la portada de la canción'
NONE_YET = 'Todavía sin imagen'
ADD_PICTURES = 'Agregar imágenes…'
EARLIER = 'Mostrar esta imagen antes'
LATER = 'Mostrar esta imagen después'
REMOVE_PICTURE = 'Quitar esta imagen'
ASK_PICTURE = 'Esta canción no trae portada. Arrastra aquí una imagen.'
PREVIEW = 'La imagen del video'

# ----- the part and the fades -----
FADE_IN = 'Entrada gradual'
FADE_OUT = 'Salida gradual'
FADE_IN_TIP = 'El sonido empieza bajito y llega a su volumen normal después de este tiempo'
FADE_OUT_TIP = 'El sonido va bajando hasta el final, durante este tiempo'
NO_FADE = 'No'
FADE_SECONDS = '{seconds} s'
PLAY = 'Reproducir'
PAUSE = 'Pausar'
TO_START = 'Al inicio de la parte'
NOW = 'Tiempo en la canción'
START_HERE = 'Empezar aquí'
END_HERE = 'Terminar aquí'
WHOLE_SONG = 'Canción completa'
WHOLE_LENGTH = 'Canción completa, {length}'
PART_BETWEEN = 'a'
BEGINS = 'El video empieza en'
ENDS = 'El video termina en'
SECOND_BACK = 'Un segundo atrás'
SECOND_ON = 'Un segundo adelante'
SONG_BEFORE = 'La canción de arriba'
SONG_AFTER = 'La canción de abajo'
STRIP = 'La canción de principio a fin, con sus imágenes'
STRIP_HELP = 'Haz clic para ir ahí. Arrastra un borde del marco para elegir la parte que se vuelve video.'

# ----- hints -----
HINT_SHORT = 'Cabe en TikTok, Reels, Shorts e Historias.'
HINT_SHORT_WIDE = 'Cabe en TikTok, Reels e Historias. YouTube solo hace Shorts con videos cuadrados o verticales.'
HINT_MIDDLE = 'Cabe en TikTok, Reels y Shorts. Una Historia muestra 60 segundos.'
HINT_MIDDLE_WIDE = 'Cabe en TikTok y Reels. YouTube solo hace Shorts con videos cuadrados o verticales.'
HINT_LONG = 'Más de 3 minutos: Instagram muestra el Reel solo a tus seguidores, y en YouTube es un video normal, no un Short.'
HINT_LONG_WIDE = 'Más de 3 minutos: Instagram muestra el Reel solo a tus seguidores.'
HINT_TIP = ('Consultado el {date}; los sitios pueden cambiarlo en cualquier momento. YouTube bloquea un Short de más de 1 minuto si otra '
            'persona reclama su música.')

# ----- after a crash -----
LEFT_ALL = Plural('La última vez quedó {count} video sin terminar.', 'La última vez quedaron {count} videos sin terminar.')
LEFT_SOME = Plural('La última vez quedó {count} de {total} videos sin terminar.', 'La última vez quedaron {count} de {total} videos sin terminar.')
PUT_BACK = Plural('Recuperar la canción', 'Recuperar las canciones')
PUT_BACK_TIP = 'De vuelta en la lista, con sus imágenes, partes y opciones. Nada empieza hasta que presiones Crear'
FORGET = 'No, gracias'

# ----- problems -----
IS_VIDEO = 'Esto es un video. Esta página acepta canciones e imágenes.'
NOT_A_SONG = 'Este archivo no se puede leer como canción. Está dañado, incompleto o es otra cosa.'
NO_SOUND = 'Este archivo no tiene sonido.'
NOTHING_TO_HEAR = 'El sonido de este archivo no se puede reproducir. Puede estar dañado.'
ENDS_EARLY = 'La canción termina antes de lo que dice su archivo. Puede estar dañada.'
PICTURE_BROKEN = 'La imagen “{name}” no se puede abrir. Puede estar dañada.'
COVER_BROKEN = 'La portada que trae esta canción no se puede abrir. Mejor agrega una imagen.'
PICTURE_KIND = '“{name}” no se agregó: las imágenes pueden ser JPG, PNG, WebP, HEIC o AVIF.'
ALREADY = Plural('Esa canción ya está en la lista.', 'Esas canciones ya están en la lista.')
SONG_FIRST = 'Primero agrega una canción y después sus imágenes.'
NO_PICTURE_NOTE = 'Esta canción todavía no tiene imagen. Agrega una para crear su video.'
SONG_CHANGED = 'La canción cambió después de agregarla. Quítala de la lista y agrégala otra vez.'

# ----- jobs -----
JOB_ADD = 'Agregar canciones'
JOB_MAKE = Plural('Crear {count} video de canción', 'Crear {count} videos de canciones')
STATUS_ONE = 'Creando el video.'
STATUS_MANY = 'Creando el video {number} de {count}.'
SUMMARY = Plural('{count} video creado.', '{count} videos creados.')
SUMMARY_FAILED = 'Creados: {done}. Fallaron: {failed}. La lista dice por qué.'
