"""Remove private info, Spanish (Mexico)."""

TITLE = 'Quitar datos privados'
DESCRIPTION = 'Copias sin lugar, aparato, fechas ni nombres'
EXPLORER = 'Quitar datos privados con Video Multitool'

# ----- the command line -----
CHOOSE = 'Elegir archivos…'
SAVE = 'Guardar copia limpia'
SAVE_MANY = 'Guardar {count} copias limpias'
STOP = 'Detener'
SAVING = 'Guardando…'
NOTHING_YET = 'Primero elige un archivo'
NOTHING_TO_REMOVE = 'Nada que quitar'
ALL_SAVED = 'Copias limpias ya guardadas'

# ----- the page -----
DROP = 'Arrastra aquí fotos, videos o audios'
CHOOSE_TITLE = 'Elegir archivos'
FILES = 'Imágenes, videos y audio'
ALL_FILES = 'Todos los archivos'
READING = 'Leyendo…'
READING_MANY = 'Leyendo {number} de {count}…'
FOUND_ONE = '1 dato privado encontrado'
FOUND_MANY = '{count} datos privados encontrados'
FOUND_NONE = 'No se encontraron datos privados'
TELL_MANY = '{telling} de {count} archivos tienen datos privados'
TELL_NONE = 'No se encontraron datos privados en {count} archivos'
CANNOT_ONE = '1 no se puede limpiar: es el primero de la lista.'
CANNOT_MANY = '{count} no se pueden limpiar: están al principio de la lista.'
COLUMNS = {'what': 'Qué', 'says': 'Qué dice', 'file': 'Archivo'}
LIST_NAME = 'Datos privados'
FOUND_NONE_PARTIAL = 'Este archivo no se puede revisar por completo'
PARTIAL_NOTE = 'Solo se muestra y se quita lo que se pudo leer; algo más puede quedarse en la copia.'
NAME_STAYS = 'La copia conserva el nombre del archivo: revísalo antes de compartir.'

HEIC_STAYS = ('Las imágenes de profundidad o brillo de un HEIC, si las hay, se quedan en la copia sin lugar, fecha ni '
              'nombre.')
FILM_STAYS = 'El texto oculto en los datos de imagen de un video no aparece y se queda en la copia.'
NAMES_STAY = 'Las copias conservan los nombres: revísalos antes de compartir.'
PROFILE_STAYS = 'El perfil de color “{name}” se queda, o los colores cambiarían.'
PROFILES_STAY = 'Los perfiles de color se quedan, o los colores cambiarían. Uno es “{name}”.'
PARTIAL_MANY = 'Algunos archivos no se pueden revisar por completo; algo puede quedarse en sus copias.'

# ----- one line for each of several files -----
ROW_NOTHING = 'no se encontró nada privado'
ROW_PARTIAL = 'no se puede revisar por completo'
ROW_ONE = '1 cosa: {kinds}'
ROW_MANY = '{count} cosas: {kinds}'
ROW_CANNOT = 'Sin limpiar'
ROW_WORKING = 'Guardando…'
ROW_SAVED = 'Guardado como {name}'

KINDS = {'place': 'Lugar', 'device': 'Aparato', 'date': 'Fecha', 'name': 'Nombre', 'serial': 'Número de serie',
         'text': 'Texto', 'program': 'Programa usado', 'track': 'Pista extra', 'picture': 'Imagen extra',
         'file': 'Archivo adjunto',
         'path': 'Ruta de archivo', 'other': 'Otros datos'}

# ----- what a finding says, where the file gives no words of its own -----
IN_BLOCK = 'en datos de un programa de edición'
BLOCK_DETAILS = 'datos de cámara o programa de edición'
BLOCK_PRESS = 'pie de foto y autor de prensa'
BLOCK_CAMERA = 'ajustes de la cámara'
BLOCK_UNKNOWN = 'datos ocultos de uso desconocido'
PREVIEW_PICTURE = 'vista previa que puede mostrar lo recortado'
EXTRA_PICTURES = 'una segunda imagen o un video corto ocultos'
COVER = 'una imagen de portada'
DATA_TRACK = 'pista de datos que puede guardar lugares y movimientos'
PLACE_TRACK = 'lugares en una pista de subtítulos'
CHAPTERS = 'nombres de capítulos'
UNREAD_PLAIN = 'datos que esta app no puede leer'
UNREAD = 'datos que esta app no puede leer ({where})'
END_OF_FILE = 'final del archivo'
OUTSIDE_FILE = 'ubicación de otro archivo en una computadora'
APP_DATA = 'datos de un programa ({owner})'
TRACK_NAME = 'nombre de pista: {name}'
SPOT = '{north}, {east} (donde se hizo)'
EXACT = 'En el archivo: {words}'
MONTHS = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre',
          'diciembre')
DAY = '{day} de {month} de {year}'
DAY_TIME = '{day}, {time}'
WORLD_TIME = '{when} (hora mundial, UTC)'

# ----- the proof -----
SAVED = 'Guardado como {name}. Comprobado: nada de esto queda, y {same}'
SAVED_PARTIAL = ('Guardado como {name}. Comprobado: nada de lo que se pudo leer queda, y {same} El archivo no se puede '
                 'revisar por completo.')
SAVED_ONE_OF = '1 copia limpia guardada.'
SAVED_MANY = '{count} copias limpias guardadas.'
PROVEN = 'Comprobado: sin esos datos; imagen y sonido idénticos.'
PROVEN_PARTIAL = 'Comprobado: sin lo que se pudo leer; imagen y sonido idénticos.'
WITH_NOTHING = 'Los archivos sin nada que quitar no tienen copia.'
NOT_CLEANED = 'Sin limpiar, aún con sus datos: {names}.'
AND_MORE = '{names} y {count} más'
STOPPED = 'Se detuvo.'
SAME_PICTURE = 'la imagen es idéntica.'
SAME_STREAMS = 'la imagen y el sonido son idénticos.'
STILL_THERE = 'No se guardó nada, no se pudo quitar: {what}.'
CHANGED = 'No se guardó nada: la imagen o el sonido cambiarían.'

# ----- what cannot be done -----
CANNOT_KIND = 'Este tipo no se puede limpiar sin cambiar su imagen o sonido.'
CANNOT_PICTURE = 'Si es imagen, conviértela antes a JPG o PNG en el Convertidor de imágenes.'
NOT_READABLE = 'No se pudo leer “{name}”: está dañado o no es foto, video ni audio.'
NOT_WRITTEN = 'No se pudo limpiar “{name}” y no se guardó nada.'

# ----- jobs -----
JOB_SAVE = 'Guardar copia limpia'
JOB_READ = 'Revisar archivos'
STATUS_READING = 'Leyendo datos.'
STATUS_SAVING = 'Guardando copia limpia.'
STATUS_MANY = 'Guardando la copia limpia {number} de {count}.'
FILE_NAME = '{name} (limpio)'
