"""Spanish (Mexico) texts of ``core/texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

# ----- core.errors -----
CANCELLED = 'Cancelado'
DISK_FULL = 'La unidad está llena, así que no se pudo escribir “{name}”. Libera espacio e inténtalo de nuevo.'
TOO_LARGE = ('“{name}” pesaría más de 4 GB, y esta unidad (FAT32) no admite archivos así. En Configuración, elige una carpeta de salida en otra '
             'unidad.')
ACCESS = ('La app no tuvo permiso para abrir “{name}”. Revisa que el archivo o la carpeta no estén protegidos, o elige '
          'otra carpeta de salida en Configuración.')
IN_USE = '“{name}” está abierto en otro programa. Ciérralo ahí e inténtalo de nuevo.'
TOO_LONG = ('El nombre o la ruta de la carpeta de “{name}” es demasiado largo. Usa un nombre de archivo más corto o una '
            'carpeta de salida que esté dentro de menos carpetas.')
READ_ONLY = ('En esta unidad no se puede escribir, así que no se pudo guardar “{name}”. Elige otra carpeta de salida en '
             'Configuración.')
FILE_GONE = ('No se encontró “{name}”. Si está en una unidad externa o de red, revisa que esté conectada e inténtalo de '
             'nuevo.')
CONNECTION_LOST = ('Se perdió la conexión mientras se trabajaba con “{name}”. Revisa la red o la unidad e inténtalo de '
                   'nuevo.')
DRIVE_ERROR = ('La unidad reportó un error al trabajar con “{name}”. Revisa su cable y la unidad misma, e inténtalo de '
               'nuevo.')
BAD_NAME = ('El sistema no acepta el nombre “{name}”. Puede que sea demasiado largo o que tenga un carácter que ahí no se '
            'permite: cambia el nombre del archivo o de la carpeta e inténtalo de nuevo.')
SOURCE_DAMAGED = ('El archivo está dañado o incompleto, así que no se hizo nada con él. Revisa que se reproduzca hasta el final o '
                  'consigue otra copia.')
NOT_MADE = ('No se pudo hacer. El original no cambió. Inténtalo de nuevo; si vuelve a pasar, prueba con otro archivo u otras '
            'opciones.')
UNEXPECTED = ('Algo salió mal dentro de la app, así que esto no se terminó. Inténtalo de nuevo. Si vuelve a pasar, abre '
              'Detalles, copia todo y envíaselo a quien te ayude con la app.')
UNKNOWN_FILE_PROBLEM = 'Algo salió mal con “{name}”: {reason}'
A_FILE = 'un archivo'
A_TEMPORARY_FILE = 'un archivo temporal en {folder}'

# ----- core.safety: cambiar los archivos originales -----
ORIGINAL_GONE = '“{name}” ya no está ahí, así que no se cambió nada.'
ORIGINAL_CHANGED = ('Otro programa cambió “{name}” después de cargarlo, así que no se cambió. Vuelve a cargarlo e '
                    'inténtalo otra vez.')
ORIGINAL_READ_ONLY = ('“{name}” o su carpeta es de solo lectura (o está bloqueado), así que no se cambió. Usa el Guardar '
                      'normal, que hace una copia.')
NOT_TRASHED = ('La versión anterior de “{name}” no se pudo mover a la Papelera de reciclaje, así que el archivo no se '
               'cambió. Puede que esté abierto en otro programa.')
SWAP_FAILED = 'No se pudo reemplazar “{name}”, así que se volvió a poner la versión anterior ({reason}).'
NOT_THE_CHECKED_ONE = 'la versión nueva no es la que se comprobó'
COPY_DIFFERS = 'la copia no coincidió'
OLD_VERSION_AT = ('No se pudo volver a poner “{name}”. Su versión anterior está a salvo en {where}.')
TAKEN_MEANWHILE = ('Otro programa puso un archivo nuevo en “{name}” mientras se reemplazaba, así que ese archivo no se tocó '
                   'y tu cambio no se guardó ahí. La versión anterior está a salvo en {where}.')

# ----- core.proc -----
PATH_GONE = '{name} no está donde dice Configuración: {path}'
NOT_FOUND = 'Falta el motor de video (ffmpeg). Instálalo en Configuración › Avanzado.'
CANNOT_START = '{program} está dañado o no puede iniciarse en esta computadora. Vuelve a instalarlo en Configuración › Avanzado.'
CANNOT_START_DETAILS = 'No se puede iniciar {program}: {reason}'
NOT_A_PROGRAM = 'el archivo está dañado o no es un programa.'
TOO_SLOW = '{program} tardó más de {seconds} s y se detuvo.'
FAILED = '{program} falló (error {code}): {output}'

# ----- core.widgets -----
STEP_LESS = 'Menos'
STEP_MORE = 'Más'
SHORTCUT = 'Atajo: {keys}'
OPEN = 'Abierto'
CLOSED = 'Cerrado'
OPENS_MENU = 'Abre un menú'
NOT_FOUND_TITLE = 'No encontrado'
MISSING_FOLDER = 'La carpeta “{name}”'
MISSING_FILE = '“{name}”'
MISSING = '{what} se movió o se borró, así que no se puede mostrar en {manager}.'
FOLDER_STILL_THERE = 'La carpeta donde estaba sigue ahí: {folder}'
FOLDER_GONE_TOO = 'La carpeta donde estaba tampoco existe ya: {folder}'
OPEN_CONTAINING_FOLDER = 'Abrir la carpeta'
EXPLORER = 'el Explorador de archivos'
FINDER = 'Finder'

# ----- core.details -----
DETAILS = 'Detalles'
COPY_DETAILS = 'Copiar detalles'
COPY_DETAILS_TIP = 'Copia todo lo que se muestra aquí, para pegarlo en otro lugar.'
COPIED = 'Copiado'
COPIED_NAME = 'Detalles copiados'
CLOSE = 'Cerrar'
DETAILS_KEY = 'Detalles de la fila seleccionada'
DETAILS_MENU = 'Detalles…'
JOB_LOG_HEADING = 'Lo que este trabajo escribió en el registro:'

# ----- core.columns -----
RESET_COLUMNS = 'Restablecer columnas'

# ----- core.bus -----
BUSY = 'Ahora mismo {tool} está en uso. No se agregaron archivos. Inténtalo de nuevo cuando termine.'
ADDED = Plural('Se agregó {count} archivo.', 'Se agregaron {count} archivos.')
ALREADY_IN_LIST = Plural('{count} ya estaba en la lista.', '{count} ya estaban en la lista.')
SKIPPED_UNUSABLE = Plural('Se omitió {count} que no se pudo usar.', 'Se omitieron {count} que no se pudieron usar.')
ALL_ALREADY = Plural('Ese archivo ya está en la lista.', 'Esos archivos ya están en la lista.')
NOTHING_USABLE = Plural('No se agregó nada: no se pudo usar {count} archivo (no es un video o no se puede leer).',
                        'No se agregó nada: no se pudieron usar {count} archivos (no son videos o no se pueden leer).')
NOTHING_FOUND = 'No se agregó nada: ahí no se encontraron videos.'
FILES_MISSING = 'No se encontró {names} (se movió o se borró).'
FILES_MISSING_MORE = 'No se encontró {names} ni otros (se movieron o se borraron).'

# ----- core.sendto -----
SEND_TO = 'Enviar a'
SEND_SENT = Plural('Se envió {count} archivo a {tool}.', 'Se enviaron {count} archivos a {tool}.')
SEND_NOTHING = 'No hay nada que enviar.'

# ----- core.media -----
MEDIA_NOT_FOUND = '{name} (no encontrado)'
MEDIA_NOT_A_FILE = '{path.name} ya no está donde estaba. ¿Se movió, cambió de nombre o se borró?'
MEDIA_EMPTY = '{name} está vacío (0 bytes).'
MEDIA_NOT_MEDIA = 'No se pudo leer {name}: está dañado, incompleto o no es un video.'
MEDIA_FFPROBE_FAILED = 'No se pudo leer {name}. Puede que esté dañado o incompleto, o que sea de un tipo que esta app no conoce.'
MEDIA_FFPROBE_UNREADABLE = MEDIA_FFPROBE_FAILED
MEDIA_NO_ROOM = ('No hay suficiente espacio libre: se necesitan unos {needed} GB y hay {free} GB libres. Libera espacio o elige '
                 'otra carpeta de salida en Configuración.')

# ----- jobs (core/jobs.py, shown in Activity and Details) and the Play / Add to queue note (core/bus.py) -----
JOB_STATES = {'Queued': 'En espera', 'Running': 'En curso', 'Done': 'Terminado', 'Failed': 'Falló',
              'Cancelled': 'Cancelado'}
JOB_CANCELLING = 'Cancelando…'
LIST_DAMAGED = ('La lista de archivos que creó la app ({name} en la carpeta de salida) está dañada y no se pudo respaldar, así que '
                'no se modificó. Mueve ese archivo a un lugar seguro y vuelve a intentarlo.')
JOB_WAITING = 'Esperando a que termine “{title}”'
JOB_START_NOW = 'Empezar ahora'
JOB_FAILED = 'Falló'

# ----- core.safety: a folder typed for Settings → Output folder that cannot be used -----
FOLDER_EMPTY = 'Escribe una carpeta o usa Elegir….'
FOLDER_NOT_WHOLE_WINDOWS = 'Escribe la ruta completa, empezando con la letra de la unidad (por ejemplo, C:\\).'
FOLDER_NOT_WHOLE_MAC = 'Escribe la ruta completa, empezando con / (o ~ para tu carpeta personal).'
FOLDER_IS_A_FILE = '“{name}” es un archivo, no una carpeta.'
FOLDER_BAD_NAME = 'Windows no permite una carpeta llamada “{name}”. Quita < > : " | ? * o elige otro nombre.'
FOLDER_IN_THE_APP = 'Eso está dentro de la app, y una actualización la reemplaza. Elige otra carpeta.'
FOLDER_NO_DRIVE = 'No se encuentra la unidad “{drive}”. Conéctala o elige otra carpeta.'
FOLDER_NOT_ALLOWED = 'Esta app no tiene permiso para escribir en “{folder}”. Elige otra carpeta.'
