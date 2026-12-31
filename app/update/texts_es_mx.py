"""Spanish (Mexico) texts of ``app/update/texts.py``: same names, same {fields}. Informal "tú"."""

# ----- Settings → General → Updates -----
GROUP_TITLE = 'Actualizaciones'
THIS_VERSION = 'Esta copia: {version}'
SOURCE_COPY = 'Esta copia se ejecuta desde la carpeta del proyecto y se actualiza con git pull.'
NO_DOWNLOADS_HERE = 'No hay un Video Multitool listo para esta computadora, así que no puede actualizarse solo.'
BUTTON_CHECK = 'Buscar actualizaciones'
CHECK_TIP = 'Busca en GitHub. Todavía no se descarga nada.'
EVERY = 'Cuándo buscar actualizaciones'
EVERY_CHOICES = {'start': 'Cada vez que se abre', 'day': 'Todos los días', 'week': 'Cada 7 días', 'month': 'Cada mes', 'never': 'Nunca'}
EVERY_WORDS = 'automático automáticamente frecuencia cada cuánto versión nueva'
THEN = 'Cuando la app encuentra una actualización'
THEN_CHOICES = {'ready': 'Descargarla', 'tell': 'Solo avisarme'}
THEN_WORDS = 'automático descarga segundo plano instalar aviso versión nueva'
BUTTON_UPDATE = 'Actualizar'
UPDATE_TIP = 'Tu configuración, tus videos y tu carpeta de salida no se tocan.'
UPDATE_NAME = 'Actualizar a la versión {version}'
BUTTON_CANCEL = 'Cancelar'
CANCEL_NAME = 'Cancelar la actualización'
BUTTON_RESTART = 'Reiniciar ahora'
RESTART_TIP = 'Cierra la app y abre la versión nueva.'
BUTTON_RELEASES = 'Abrir la página de versiones'
RELEASES_TIP = 'Para descargar una versión a mano.'
NOTES_NAME = 'Novedades de la versión {version}'

STATUS_CHECKING = 'Buscando…'
STATUS_NEWEST = 'Esta es la versión más nueva (revisado el {when}).'
STATUS_AVAILABLE = 'Hay una versión {version} disponible.'
STATUS_CHECK_FAILED = 'No se pudo buscar actualizaciones: {reason}'
STATUS_CANCELLED = 'Actualización cancelada. No se cambió nada.'
STATUS_FAILED = 'La actualización se detuvo y no se cambió nada: {reason}'
STATUS_READY = 'La versión {version} está lista. Reinicia para terminar.'
STATUS_NOT_AS_TESTED = 'Los archivos de la versión {version} ya no son los que se probaron, así que se descarga otra vez.'
STATUS_HELD = 'Otro programa está usando los archivos de la versión {version}. Inténtalo de nuevo en un momento.'
STATUS_UPDATED = 'Se actualizó de la versión {old} a la {new}.'
STATUS_NOT_FINISHED = 'La actualización a la versión {new} no terminó: {reason}'
WHEN = '{day} de {month}, {time}'
MONTHS = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre',
          'noviembre', 'diciembre')

# ----- the update job -----
JOB_TITLE = 'Actualizar a la versión {version}'
STEP_CONNECTING = 'Conectando…'
STEP_DOWNLOADING = 'Descargando… {done} de {total} MB'
STEP_DOWNLOADING_SIZE_UNKNOWN = 'Descargando… {done} MB'
STEP_CHECKING = 'Revisando la descarga…'
STEP_UNPACKING = 'Descomprimiendo…'
STEP_TESTING = 'Probando la versión nueva…'
STEP_READY = 'Lista: presiona Reiniciar ahora para terminar'

# ----- the restart question -----
RESTART_TITLE = 'Actualización lista'
RESTART_QUESTION = ('La versión {version} está lista. ¿Reiniciar ahora para terminar de actualizar? Si algo sale mal, se regresa la '
                    'versión {old}.')
BUTTON_LATER = 'Más tarde'
LINE_READY = 'La versión {version} está lista.'
LINE_RESTART = 'Reiniciar para actualizar'
LATER_TIP = 'Reiniciar ahora se queda en Configuración › General.'

# ----- the bottom bar -----
NOTE_AVAILABLE = 'Nueva versión {version}'
NOTE_READY = 'La versión {version} está lista'
NOTE_UPDATED = 'Actualizado a {version}'
NOTE_NOT_FINISHED = 'Actualización a {version} sin terminar'
NOTE_TIP = 'Abre Configuración › General.'

# ----- why an update cannot start or stopped -----
NOT_WRITABLE = ('Video Multitool no puede reemplazarse a sí mismo en {folder} ({reason}). Mejor descarga la versión '
                'nueva desde la página de versiones.')
NOT_ALONE = ('En la carpeta de la app, {folder}, hay otros archivos ({names}), y una actualización reemplaza toda la carpeta. '
             'Muévelos a otro lugar y luego actualiza.')
TRANSLOCATED = ('macOS ejecuta esta copia desde un lugar temporal, porque se abrió donde se descargó. Mueve Video Multitool '
                'a Aplicaciones, ábrelo desde ahí y luego actualiza.')
NOT_A_LIST = 'No se entendió la respuesta de GitHub'
NOT_GITHUB = 'La dirección de descarga no está en la página de GitHub de la app ({url}), así que no se descargó nada.'
NO_ROOM = 'La actualización necesita {needed} libres en la unidad de la app, y hay {free}.'
DRIVE_FULL = 'La unidad de la app está llena. Libera espacio en ella e inténtalo de nuevo.'
NO_CHECKSUM = 'La app no puede asegurarse de que {file} sea la descarga verdadera, así que no se descargó. Inténtalo más tarde.'
BAD_CHECKSUM = '{file} llegó dañado o cambiado, así que no se usó. Inténtalo de nuevo.'
BAD_ARCHIVE = 'La descarga no es lo que la app esperaba ({problem}). Inténtalo más tarde.'
ARCHIVE_DAMAGED = 'está dañado'
ARCHIVE_UNSAFE = 'tiene un archivo fuera de su carpeta: {name}'
ARCHIVE_TOO_BIG = 'es mucho más grande de lo esperado'
ARCHIVE_NO_APP = '{name} no está dentro'
UNPACK_FAILED = 'No se pudo descomprimir la descarga: {reason}'
NOT_SIGNED = 'La app no pudo asegurarse de quién hizo la versión nueva, así que no se usó. Inténtalo más tarde.'
CHECK_FAILED = 'La versión nueva no arrancó al probarla: {problem}'
CHECK_NO_REPORT = 'se cerró antes de tiempo (error {code}). {output}'
CHECK_TOO_SLOW = 'no se abrió en {seconds} segundos'
CHECK_WRONG_VERSION = 'dice que es la versión {found}, no la {expected}'
CHECK_PARTS_MISSING = 'no se pudieron cargar partes de ella ({names})'
HELPER_FAILED = 'No se pudo iniciar el último paso de la actualización ({reason}). No se cambió nada.'
HELPER_ENDED = 'terminó de inmediato, error {code}'

# ----- what the finishing step reports -----
RESULTS = {
    'ok': 'Terminado.',
    'unconfirmed': ('La versión nueva está en su lugar, pero no confirmó que arrancó. La versión anterior se guardó en '
                    '{kept}; se borra en un inicio posterior.'),
    'not-closed': 'Video Multitool no se cerró en un minuto, así que no se cambió nada.',
    'in-use': ('Otro programa seguía usando la carpeta de la app (un antivirus o una ventana abierta), así que no se '
               'cambió nada. Ciérralo e inténtalo de nuevo.'),
    'not-alone': ('Hay otros archivos en la carpeta de la app {folder}, y una actualización reemplaza toda esa carpeta. No cambió nada. Muévelos a '
                  'otro lugar y luego reinicia para actualizar.'),
    'move-new': 'No se pudo poner la versión nueva en su lugar, así que se regresó la versión {old}.',
    'did-not-start': 'La versión nueva no arrancó, así que se regresó la versión {old}.',
    'rollback-failed': ('La versión nueva no arrancó y la anterior no se pudo regresar sola. La versión {old} está en '
                        '{kept}: muévela a mano de vuelta a {folder}.'),
    'error': ('El último paso de la actualización tuvo un problema inesperado, así que se conservó la versión {old}. Los '
              'detalles están en Actividad › Registro.'),
}
RESULT_UNKNOWN = 'El último paso de la actualización terminó de forma inesperada ({code}).'

# ----- Activity → Log -----
LOG_CHECKED = 'Actualizaciones: la versión publicada más nueva es {newest}; esta es {current}.'
LOG_NOTHING_NEWER = 'Actualizaciones: no hay una versión más nueva para esta computadora (esta es {current}).'
LOG_CHECK_FAILED = 'Actualizaciones: no se pudo buscar ({reason}).'
LOG_SOURCE = 'Descargando {file} de {url}'
LOG_GOES_ON = 'Actualizaciones: sigue la descarga de {file} del inicio anterior.'
LOG_FROM_THE_START = '{file}: la parte anterior no coincidía; se descarga desde el principio.'
LOG_LATER = 'Actualizaciones: no se pudo preparar la versión {version} en segundo plano. La próxima búsqueda lo intenta otra vez.'
LOG_NO_MORE = ('Actualizaciones: no se pudo preparar la versión {version} varias veces, así que la app ya no lo intenta sola. Actualizar en '
               'Configuración sigue funcionando.')
LOG_ONLY_TOLD = 'Actualizaciones: hay una versión {version}, pero no se puede instalar desde aquí: {reason}'
LOG_RETRY = 'Actualizaciones: no se pudo conectar con GitHub ({reason}); se reintenta en {seconds} s.'
LOG_GAVE_UP = 'Actualizaciones: no se pudo conectar con GitHub ({reason}); se dejó de intentar tras {tries} intentos.'
LOG_TEST_SOURCE = 'Actualizaciones: se usan las versiones de prueba de {folder}, no GitHub.'
LOG_CHECKSUM_OK = '{file}: la suma de verificación coincide ({sha256})'
LOG_SIGNATURE_OK = 'La firma de la versión nueva es válida.'
LOG_TEST_OK = 'La versión {version} arrancó y cargó {modules} partes en un arranque de prueba ({seconds:.1f} s).'
LOG_READY = 'La versión {version} está lista en {folder}.'
LOG_READY_EARLIER = 'Actualizaciones: la versión {version} ya se había descargado y probado; está lista en {folder}.'
LOG_READY_CHANGED = ('Actualizaciones: la versión {version} ya estaba lista en {folder}, pero sus archivos ya no son '
                     'los que se probaron, así que no se usa.')
LOG_NOT_REMEMBERED = ('Actualizaciones: no se pudo anotar que esta versión está lista ({reason}); la próxima vez se '
                      'descarga de nuevo.')
LOG_HELPER = ('Se inició el paso final ({script}); reemplaza {folder} en cuanto Video Multitool se cierre.')
LOG_RESULT = 'Actualización de {old} a {new}: {message}'
LOG_HELPER_LINE = '  {line}'
LOG_SWEPT = 'Actualizaciones: se borró {folder}, que quedó de una actualización anterior.'
