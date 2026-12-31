"""Spanish (Mexico) texts of ``app/window_texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

# ----- the bar at the top -----
SETTINGS = 'Configuración'
EXTRAS = 'Extras'
MORE = 'Más'
MORE_TIP = 'Páginas que no caben en esta ventana'
TAB_LEFT = 'Mover a la izquierda'
TAB_RIGHT = 'Mover a la derecha'
TAB_FIRST = 'Mover al principio'
TAB_TO_BAR = 'Mostrar en la barra'
TAB_TO_EXTRAS = 'Poner en Extras'
TAB_STANDARD = 'Orden estándar'
TAB_PLACE = '{page}: {place} de {count}'
TAB_IN_EXTRAS = '{page}: en Extras'
MINIMIZE = 'Minimizar'
MAXIMIZE = 'Maximizar'
RESTORE = 'Restaurar'
CLOSE = 'Cerrar'
FULLSCREEN = 'Activar o quitar la pantalla completa'
MENU_FILE = 'Archivo'
MENU_OPEN = 'Abrir…'
MENU_CLOSE = 'Cerrar ventana'
MENU_SETTINGS = 'Configuración…'
MENU_WINDOW = 'Ventana'
MENU_HELP = 'Ayuda'

# ----- the bar at the bottom -----
SAVE_TO = 'Guardar en {folder}'
SAVE_TO_SHORT = 'Guardar en…'
CHANGE = 'Cambiar…'
CHANGE_TIP = 'Elegir la carpeta donde se guardan los resultados'

# ----- Activity -----
CLOSE_ACTIVITY = 'Cerrar Actividad'
ACTIVITY = 'Actividad'
ACTIVITY_TIP = 'Muestra todo en lo que la app trabaja y su registro.'
MESSAGE_TIP = 'Haz clic para abrir Actividad.'
COPY_MESSAGE = 'Copiar mensaje'
ACTIVITY_RUNNING = 'Actividad · {count} en curso'
ACTIVITY_WAITING = 'Actividad · {count} en espera'
ACTIVITY_BOTH = 'Actividad · {running} de {count} en curso'
ACTIVITY_SHOWN = ', mostrada'
ACTIVITY_HIDDEN = ', oculta'
TAB_JOBS = 'Trabajos'
TAB_LOG = 'Registro'
JOBS_COLUMNS = ('Trabajo', 'Estado', 'Progreso')
JOBS_NAME = 'Trabajos'
JOBS_EMPTY = 'Todavía nada. Aquí aparece lo que la app está haciendo.'
LOG_NAME = 'Registro'
LOG_EMPTY = 'Todavía nada. Aquí se guardan notas que ayudan a encontrar un problema.'
LOG_COPY = 'Copiar'
LOG_COPY_TIP = 'Copia todo el registro, para pegarlo en otro lugar.'
LOG_COPY_NAME = 'Copiar el registro'
LOG_COPIED = 'Copiado'
LOG_OPEN = 'Abrir archivo'
LOG_OPEN_TIP = ('Abre el archivo del registro. También tiene las líneas de las veces anteriores, con su fecha, y se queda en '
                'esta computadora ({path}).')
LOG_OPEN_NAME = 'Abrir el archivo del registro'
LOG_NO_FILE = 'Todavía no hay archivo de registro.'
JOB_TOOLTIP = '{tool}: {title}'
JOB_PROGRESS_NAME = 'Progreso de {title}'
JOB_CANCEL = 'Cancelar'
JOB_CANCEL_NAME = 'Cancelar el trabajo: {title}'
JOB_CANCEL_TIP = 'Cancelar: {title}'
JOB_SHOW_FILE = 'Mostrar archivo'
JOB_SHOW_FILES = 'Mostrar archivos'
JOB_SHOW_NAME = '{show}: {title}'
JOB_STATUS = '{state} · {message}'
JOB_RUNNING_LINE = '{title} · {message}'
JOB_FAILED_LINE = '{title}: falló. {message}'
JOB_DETAILS_TITLE = 'Detalles del trabajo'
JOB_OPEN_SETTINGS = 'Abrir Configuración'
CANCEL_ALL = 'Cancelar todo'
CANCEL_ALL_NAME = 'Cancelar todos los trabajos en curso'
CLEAR_FINISHED = 'Quitar terminados'
CLEAR_FINISHED_NAME = 'Quitar de la lista los trabajos terminados'

# ----- the list of keyboard shortcuts (F1) -----
SHORTCUTS = 'Atajos de teclado'
SHORTCUTS_NOTE = 'Los atajos de una página funcionan mientras esa página está abierta.'
SHORTCUTS_COLUMNS = ('Qué hace', 'Teclas')
SHORTCUTS_EVERYWHERE = 'En toda la app'

# ----- the window's own messages -----
PAGE_FAILED = 'No se pudo cargar la página “{name}”. Las demás páginas siguen funcionando.'
NO_PAGE_TAKES = 'Ninguna página puede usar estos archivos.'
NO_SUCH_PAGE = 'Esta versión de la app no tiene esa página. No se abrió ningún archivo.'
LET_GO = 'Suelta para abrir en {page}'
LET_GO_TO_TRY = 'Tipo de archivo desconocido. Suelta para probarlo en {page}'
READY = 'Listo'
BAR_MISSING = 'Falta el motor de video. Instálalo en Configuración › Avanzado.'
BAR_BROKEN = 'El motor de video no arranca. Instálalo de nuevo en Configuración › Avanzado.'
SETTINGS_DAMAGED = ('Tu archivo de ajustes estaba dañado, así que Video Multitool inició con los ajustes estándar. '
                    'El archivo anterior se guardó como “{name}” en la misma carpeta.')
SETTINGS_DAMAGED_NOT_KEPT = ('Tu archivo de ajustes estaba dañado y no se pudo apartar, así que Video Multitool inició '
                             'con los ajustes estándar y esta vez no guardará cambios. Cierra la app y revisa el '
                             'archivo “{name}”.')
SETTINGS_UNREADABLE = ('Tu archivo de ajustes no se pudo leer en este momento (quizá otro programa lo está usando), '
                       'así que Video Multitool inició con los ajustes estándar y esta vez no guardará cambios. '
                       'Cierra la app y ábrela de nuevo.')
SETTINGS_WRONG_VALUES = 'Algunos ajustes tenían valores que no se pueden usar, así que se usan los estándar: {names}.'
SETTINGS_NOT_SAVED = ('No se pudieron guardar tus ajustes: quizá otro programa está usando el archivo de ajustes o el disco '
                      'está lleno. Siguen como los dejaste mientras la app esté abierta, y se intentará guardarlos de '
                      'nuevo con tu próximo cambio y cuando cierres la app.')
FILES_NOT_ADDED = 'No se pudieron agregar los archivos. Actividad › Registro dice por qué.'
CLOSE_QUESTION = Plural('Todavía hay {count} trabajo sin terminar. ¿Cancelarlo y cerrar?',
                        'Todavía hay {count} trabajos sin terminar. ¿Cancelarlos y cerrar?')
UNEXPECTED_ERROR = ('Algo salió mal dentro de la app. Si vuelve a pasar, abre Actividad › Registro, cópialo y envíaselo a '
                    'quien te ayude con la app.')
