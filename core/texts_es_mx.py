"""Spanish (Mexico) texts of ``core/texts.py``: same names, same {fields}. Informal "tú"; glossary in
docs/translation.md.
"""
from core.language import Plural

# ----- core.errors -----
CANCELLED = 'Cancelado'
DISK_FULL = 'La unidad está llena, así que no se pudo escribir “{name}”. Libera espacio e inténtalo de nuevo.'
ACCESS = ('La app no tuvo permiso para abrir “{name}”. Revisa que el archivo o la carpeta no estén protegidos, o elige '
          'otra carpeta de salida en Configuración.')
IN_USE = '“{name}” está abierto en otro programa. Ciérralo ahí e inténtalo de nuevo.'
TOO_LONG = ('El nombre o la ruta de la carpeta de “{name}” es demasiado largo. Usa un nombre de archivo más corto o una '
            'carpeta de salida más cerca de la raíz de la unidad.')
READ_ONLY = ('La unidad es de solo lectura, así que no se pudo escribir “{name}”. Elige otra carpeta de salida en '
             'Configuración.')
FILE_GONE = ('No se encontró “{name}”. Si está en una unidad externa o de red, revisa que esté conectada e inténtalo de '
             'nuevo.')
CONNECTION_LOST = ('Se perdió la conexión mientras se trabajaba con “{name}”. Revisa la red o la unidad e inténtalo de '
                   'nuevo.')
DRIVE_ERROR = ('La unidad reportó un error al trabajar con “{name}”. Revisa su cable y la unidad misma, e inténtalo de '
               'nuevo.')
BAD_NAME = ('El sistema no acepta el nombre “{name}”. Puede que sea demasiado largo o que tenga un carácter que ahí no se '
            'permite: cambia el nombre del archivo o de la carpeta e inténtalo de nuevo.')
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
OLD_VERSION_AT = ('No se pudo volver a poner “{name}”. Su versión anterior está a salvo en {where}.')
TAKEN_MEANWHILE = ('Otro programa puso un archivo nuevo en “{name}” mientras se reemplazaba, así que ese archivo no se tocó '
                   'y tu cambio no se guardó ahí. La versión anterior está a salvo en {where}.')

# ----- core.proc -----
PATH_GONE = '{name}: la ruta indicada en Configuración no existe: {path}'
NOT_FOUND = ('No se encontró {name}. Instálalo en Configuración → Programas, o indica ahí su ruta completa.')
CANNOT_START = 'No se puede iniciar {program}: {reason}'
NOT_A_PROGRAM = 'el archivo está dañado o no es un programa. Vuelve a instalarlo.'
TOO_SLOW = '{program} tardó más de {seconds} s y se detuvo.'
FAILED = '{program} falló (código de salida {code}): {output}'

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

# ----- core.intake -----
INTAKE_READING = 'Leyendo archivos…'
INTAKE_CANCELLED = 'Cancelado. No se agregó nada.'
INTAKE_FAILED = 'No se pudieron agregar los archivos: {reason} (Actividad → Detalles… dice más).'
INTAKE_UNKNOWN = 'problema desconocido'
INTAKE_SKIPPED_TITLE = 'Archivos omitidos'
INTAKE_SKIPPED = Plural('Se omitió {count} archivo:\n\n{listing}', 'Se omitieron {count} archivos:\n\n{listing}')
INTAKE_MORE = '\n…y {count} más'

# ----- core.sendto -----
SEND_TO = 'Enviar a'
SEND_SENT = Plural('Se envió {count} archivo a {tool}.', 'Se enviaron {count} archivos a {tool}.')
SEND_NOTHING = 'No hay nada que enviar.'

# ----- core.media -----
MEDIA_NOT_FOUND = '{name} (no encontrado)'
MEDIA_NOT_A_FILE = 'No es un archivo: {path}'
MEDIA_EMPTY = '{name} está vacío (0 bytes).'
MEDIA_NOT_MEDIA = 'No se pudo leer {name}: está dañado, incompleto o no es un video.'
MEDIA_FFPROBE_FAILED = 'ffprobe no pudo leer {name}: {reason}'
MEDIA_FFPROBE_UNREADABLE = 'ffprobe devolvió datos ilegibles de {name}'

# ----- jobs (core/jobs.py, shown in Activity and Details) and the Play / Add to queue note (core/bus.py) -----
JOB_STATES = {'Queued': 'En cola', 'Running': 'En curso', 'Done': 'Listo', 'Failed': 'Falló',
              'Cancelled': 'Cancelado'}
JOB_CANCELLING = 'Cancelando…'
JOB_FAILED = 'Falló'

# ----- core.safety: a folder typed for Settings → Output folder that cannot be used -----
FOLDER_EMPTY = 'Escribe una carpeta o usa Elegir….'
FOLDER_NOT_WHOLE_WINDOWS = 'Escribe la ruta completa, empezando con la letra de la unidad (por ejemplo, C:\\).'
FOLDER_NOT_WHOLE_MAC = 'Escribe la ruta completa, empezando con / (o ~ para tu carpeta personal).'
FOLDER_IS_A_FILE = '“{name}” es un archivo, no una carpeta.'
FOLDER_NOT_ALLOWED = 'Esta app no tiene permiso para escribir en “{folder}”. Elige otra carpeta.'
