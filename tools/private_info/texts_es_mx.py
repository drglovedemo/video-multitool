"""Remove private info, Spanish (Mexico)."""

TITLE = 'Quitar datos privados'
DESCRIPTION = 'Una copia de una foto, video o audio sin el lugar, el aparato, las fechas ni los nombres que trae'

# ----- the command line -----
CHOOSE = 'Elegir un archivo…'
SAVE = 'Guardar copia limpia'
SAVING = 'Guardando…'
NOTHING_YET = 'Primero elige un archivo'
NOTHING_TO_REMOVE = 'No hay nada que quitar'

# ----- the page -----
DROP = 'Arrastra aquí una foto, un video o un audio'
CHOOSE_TITLE = 'Elige un archivo'
FILES = 'Imágenes, videos y audio'
ALL_FILES = 'Todos los archivos'
READING = 'Leyendo el archivo…'
FOUND_ONE = 'Este archivo dice 1 cosa sobre ti o tu aparato'
FOUND_MANY = 'Este archivo dice {count} cosas sobre ti o tu aparato'
FOUND_NONE = 'No se encontraron datos privados en este archivo'
COLUMNS = {'what': 'Qué', 'says': 'Qué dice'}
LIST_NAME = 'Lo que dice el archivo'
FOUND_NONE_PARTIAL = 'Este archivo no se puede revisar por completo'
PARTIAL_NOTE = 'Solo se muestra lo que se pudo leer. Una copia no lo lleva, pero algo más puede quedarse.'
NAME_STAYS = 'La copia conserva el nombre del archivo. Si el nombre dice algo, cámbialo antes de compartirlo.'

KINDS = {'place': 'Lugar', 'device': 'Aparato', 'date': 'Fecha', 'name': 'Nombre', 'serial': 'Número de serie',
         'text': 'Texto', 'program': 'Programa usado', 'track': 'Pista extra', 'picture': 'Imagen extra',
         'file': 'Archivo adjunto',
         'path': 'Ruta de archivo', 'other': 'Otros datos'}

# ----- what a finding says, where the file gives no words of its own -----
IN_BLOCK = 'en un bloque de datos extra'
BLOCK_DETAILS = 'un bloque de datos extra (XMP)'
BLOCK_PRESS = 'un bloque con pie de foto y autor (IPTC)'
BLOCK_CAMERA = 'ajustes de la cámara'
BLOCK_UNKNOWN = 'un bloque oculto de uso desconocido'
PREVIEW_PICTURE = 'una vista previa pequeña de la imagen, que puede mostrar lo que se recortó'
EXTRA_PICTURES = 'datos guardados después de la imagen, como profundidad, brillo extra o un video corto'
COVER = 'una imagen de portada'
DATA_TRACK = 'una pista de datos, que puede guardar lugares y movimientos'
PLACE_TRACK = 'lugares escritos en una pista de subtítulos'
CHAPTERS = 'nombres de capítulos'
UNREAD = 'datos que esta app no puede leer ({where})'
END_OF_FILE = 'final del archivo'
OUTSIDE_FILE = 'dónde está guardado otro archivo en una computadora'
APP_DATA = 'datos privados de un programa ({owner})'

# ----- the proof -----
SAVED = 'Guardado como {name}. Se volvió a leer la copia: nada de esto está en ella, y {same}'
SAVED_PARTIAL = ('Guardado como {name}. Se volvió a leer la copia: nada de lo que se pudo leer está en ella, y {same} '
                 'Este archivo no se puede revisar por completo.')
SAME_PICTURE = 'la imagen es exactamente la misma.'
SAME_STREAMS = 'la imagen y el sonido son exactamente los mismos.'
SHOW_FILE = 'Mostrar archivo'
STILL_THERE = 'Esto no se pudo quitar, así que no se guardó nada: {what}.'
CHANGED = 'La copia no tendría la misma imagen o sonido, así que no se guardó nada.'

# ----- what cannot be done -----
CANNOT_KIND = 'Este tipo de archivo no se puede limpiar aquí, porque no se puede sin volver a codificarlo.'
CANNOT_PICTURE = 'Si es una imagen, primero conviértela a JPG o PNG en el Convertidor de imágenes.'
NOT_READABLE = 'No se pudo leer “{name}”. Puede estar dañado o no ser una foto, un video o un audio.'
NOT_WRITTEN = 'No se pudo hacer una copia limpia de “{name}”, así que no se guardó nada.'
NOT_HERE = 'No se encontró ninguna foto, video ni audio en lo que elegiste.'

# ----- jobs -----
JOB_SAVE = 'Guardar una copia limpia'
JOB_READ = 'Leer los datos de un archivo'
STATUS_READING = 'Leyendo los datos del archivo.'
STATUS_SAVING = 'Guardando una copia limpia.'
FILE_NAME = '{name} (limpio)'
