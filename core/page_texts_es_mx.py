"""Spanish (Mexico) texts of ``core/page_texts.py``: same names, same {fields}."""
from .language import Plural

WANTED = {'image': 'imágenes', 'video': 'videos', 'audio': 'música', 'subtitles': 'archivos de subtítulos',
          'playlist': 'listas de reproducción'}
AND = '{first} y {last}'
NOR = '{first} ni {last}'
LEFT_OUT_ONE = {'image': '“{name}” es una imagen, así que se omitió: esta página acepta {wanted}.',
                'video': '“{name}” es un video, así que se omitió: esta página acepta {wanted}.',
                'audio': '“{name}” es un archivo de sonido, así que se omitió: esta página acepta {wanted}.',
                'subtitles': '“{name}” es un archivo de subtítulos, así que se omitió: esta página acepta {wanted}.',
                'playlist': '“{name}” es solo una lista de archivos, así que se omitió: esta página acepta {wanted}.',
                'other': '“{name}” se omitió: esta página acepta {wanted}.'}
LEFT_OUT = Plural('Se omitió {count} archivo: esta página acepta {wanted}.', 'Se omitieron {count} archivos: esta página acepta {wanted}.')
NONE_THERE = 'No se agregó nada: ahí no hay {wanted}.'

SHOW_FILE = 'Mostrar archivo'
OPEN_FOLDER = 'Abrir carpeta'
SHOW_SHORT = 'Mostrar'
FOLDER_SHORT = 'Carpeta'
PLAY = 'Reproducir'
PLAY_TIP = 'Míralo en el Reproductor.'
COPY = 'Copiar'
COPY_TIP = 'Copia el archivo. Luego pégalo en un chat, un correo o una carpeta con {keys}.'
COPIED = 'Copiado'
COPIED_SAID = Plural('El archivo está copiado. Pégalo en un chat, un correo o una carpeta con {keys}.',
                     'Hay {count} archivos copiados. Pégalos en un chat, un correo o una carpeta con {keys}.')
SEND_TO = 'Enviar a'
SEND_ALL = 'Enviar todo a… ({count})'
SEND_CHOSEN = 'Enviar lo elegido a… ({count})'

PASTE = 'Pegar archivos copiados en otra ventana'
NOTHING_TO_PASTE = 'No hay ningún archivo para pegar. Primero copia uno, por ejemplo en {manager}.'

VOLUME = 'Volumen'
MUTE = 'Quitar el sonido'
UNMUTE = 'Poner el sonido'
MUTED = 'Mudo'
LISTENING_VOLUME = 'Volumen para escuchar'
ONLY_HEARD = 'Solo para escuchar: el archivo no cambia.'
NOTHING_TO_HEAR = 'No hay sonido que escuchar.'
LISTEN_MUTE = 'Quitar el sonido, solo al escuchar'
LISTEN_LOUDER = 'Más volumen, solo al escuchar'
LISTEN_QUIETER = 'Menos volumen, solo al escuchar'

UNDO = 'Deshacer'
REDO = 'Rehacer'
SELECT_ALL = 'Seleccionar todo en la lista'
