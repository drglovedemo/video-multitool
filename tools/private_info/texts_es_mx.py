"""Remove private info, Spanish (Mexico)."""

TITLE = 'Quitar datos privados'
DESCRIPTION = 'Una copia de una foto, video o audio sin el lugar, el aparato, las fechas ni los nombres que trae'

# ----- the command line -----
CHOOSE = 'Elegir archivos…'
SAVE = 'Guardar copia limpia'
SAVE_MANY = 'Guardar {count} copias limpias'
STOP = 'Detener'
SAVING = 'Guardando…'
NOTHING_YET = 'Primero elige un archivo'
NOTHING_TO_REMOVE = 'No hay nada que quitar'
ALL_SAVED = 'Las copias limpias ya están guardadas'

# ----- the page -----
DROP = 'Arrastra aquí fotos, videos o audios'
CHOOSE_TITLE = 'Elegir archivos'
FILES = 'Imágenes, videos y audio'
ALL_FILES = 'Todos los archivos'
READING = 'Leyendo el archivo…'
READING_MANY = 'Leyendo el archivo {number} de {count}…'
FOUND_ONE = 'Este archivo dice 1 cosa sobre ti o tu aparato'
FOUND_MANY = 'Este archivo dice {count} cosas sobre ti o tu aparato'
FOUND_NONE = 'No se encontraron datos privados en este archivo'
TELL_MANY = '{telling} de {count} archivos dicen algo sobre ti o tu aparato'
TELL_NONE = 'No se encontraron datos privados en estos {count} archivos'
CANNOT_ONE = '1 de ellos no se puede limpiar aquí. Está al principio de la lista, con el motivo.'
CANNOT_MANY = '{count} de ellos no se pueden limpiar aquí. Están al principio de la lista, con el motivo.'
COLUMNS = {'what': 'Qué', 'says': 'Qué dice', 'file': 'Archivo'}
LIST_NAME = 'Lo que dice el archivo'
FOUND_NONE_PARTIAL = 'Este archivo no se puede revisar por completo'
PARTIAL_NOTE = 'Solo se muestra lo que se pudo leer. Una copia no lo lleva, pero algo más puede quedarse.'
NAME_STAYS = 'La copia conserva el nombre del archivo. Si el nombre dice algo, cámbialo antes de compartirlo.'

HEIC_STAYS = ('Si una foto de celular (HEIC) trae imágenes extra de profundidad o de brillo, se quedan en la copia, sin lugar, '
              'fecha ni nombre.')
FILM_STAYS = ('Las palabras que una cámara o un programa haya escondido dentro de la imagen de un video no aparecen aquí y se quedan '
              'en la copia.')
NAMES_STAY = 'Las copias conservan los nombres de los archivos. Si un nombre dice algo, cámbialo antes de compartirlo.'
PROFILE_STAYS = 'El perfil de color se queda, o los colores cambiarían. Se llama “{name}”.'
PROFILES_STAY = 'Los perfiles de color se quedan, o los colores cambiarían. Uno se llama “{name}”.'
PARTIAL_MANY = 'Algunos de estos archivos no se pueden revisar por completo. Una copia no lleva lo que se pudo leer, pero algo más puede quedarse.'

# ----- one line for each of several files -----
ROW_NOTHING = 'no se encontró nada privado'
ROW_PARTIAL = 'no se puede revisar por completo'
ROW_ONE = '1 cosa: {kinds}'
ROW_MANY = '{count} cosas: {kinds}'
ROW_CANNOT = 'Sin limpiar'
ROW_WORKING = 'Guardando una copia limpia…'
ROW_SAVED = 'Copia limpia guardada como {name}'

KINDS = {'place': 'Lugar', 'device': 'Aparato', 'date': 'Fecha', 'name': 'Nombre', 'serial': 'Número de serie',
         'text': 'Texto', 'program': 'Programa usado', 'track': 'Pista extra', 'picture': 'Imagen extra',
         'file': 'Archivo adjunto',
         'path': 'Ruta de archivo', 'other': 'Otros datos'}

# ----- what a finding says, where the file gives no words of its own -----
IN_BLOCK = 'en los datos extra de un programa de edición'
BLOCK_DETAILS = 'datos extra de una cámara o un programa de edición'
BLOCK_PRESS = 'pie de foto y autor, como en las fotos de prensa'
BLOCK_CAMERA = 'ajustes de la cámara'
BLOCK_UNKNOWN = 'un bloque oculto de uso desconocido'
PREVIEW_PICTURE = 'una vista previa pequeña de la imagen, que puede mostrar lo que se recortó'
EXTRA_PICTURES = ('una segunda imagen o un video corto escondido detrás de esta, por ejemplo para desenfocar el fondo o para '
                  'colores más vivos')
COVER = 'una imagen de portada'
DATA_TRACK = 'una pista de datos, que puede guardar lugares y movimientos'
PLACE_TRACK = 'lugares escritos en una pista de subtítulos'
CHAPTERS = 'nombres de capítulos'
UNREAD_PLAIN = 'datos que esta app no puede leer'
UNREAD = 'datos que esta app no puede leer ({where})'
END_OF_FILE = 'final del archivo'
OUTSIDE_FILE = 'dónde está guardado otro archivo en una computadora'
APP_DATA = 'datos privados de un programa ({owner})'
TRACK_NAME = 'nombre de una pista: {name}'
SPOT = '{north}, {east} (donde se hizo)'
EXACT = 'En el archivo: {words}'
MONTHS = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre',
          'diciembre')
DAY = '{day} de {month} de {year}'
DAY_TIME = '{day}, {time}'
WORLD_TIME = '{when} (hora mundial, UTC)'

# ----- the proof -----
SAVED = 'Guardado como {name}. Se volvió a leer la copia: nada de esto está en ella, y {same}'
SAVED_PARTIAL = ('Guardado como {name}. Se volvió a leer la copia: nada de lo que se pudo leer está en ella, y {same} '
                 'Este archivo no se puede revisar por completo.')
SAVED_ONE_OF = 'Se guardó 1 copia limpia.'
SAVED_MANY = 'Se guardaron {count} copias limpias.'
PROVEN = 'Se volvió a leer cada una: nada de esto está en ella, y la imagen y el sonido son exactamente los mismos.'
PROVEN_PARTIAL = 'Se volvió a leer cada una: nada de lo que se pudo leer está en ella, y la imagen y el sonido son exactamente los mismos.'
WITH_NOTHING = 'Los archivos sin nada que quitar no tienen copia.'
NOT_CLEANED = 'Sin limpiar, así que siguen con sus datos: {names}.'
AND_MORE = '{names} y {count} más'
STOPPED = 'Se detuvo.'
SAME_PICTURE = 'la imagen es exactamente la misma.'
SAME_STREAMS = 'la imagen y el sonido son exactamente los mismos.'
STILL_THERE = 'Esto no se pudo quitar, así que no se guardó nada: {what}.'
CHANGED = 'La copia no tendría la misma imagen o sonido, así que no se guardó nada.'

# ----- what cannot be done -----
CANNOT_KIND = 'Este tipo de archivo no se puede limpiar aquí sin cambiar su imagen o su sonido.'
CANNOT_PICTURE = 'Si es una imagen, primero conviértela a JPG o PNG en el Convertidor de imágenes.'
NOT_READABLE = 'No se pudo leer “{name}”. Puede estar dañado o no ser una foto, un video o un audio.'
NOT_WRITTEN = 'No se pudo hacer una copia limpia de “{name}”, así que no se guardó nada.'

# ----- jobs -----
JOB_SAVE = 'Guardar una copia limpia'
JOB_READ = 'Leer lo que dicen los archivos'
STATUS_READING = 'Leyendo los datos del archivo.'
STATUS_SAVING = 'Guardando una copia limpia.'
STATUS_MANY = 'Guardando la copia limpia {number} de {count}.'
FILE_NAME = '{name} (limpio)'
