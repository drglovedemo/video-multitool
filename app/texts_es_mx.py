"""Spanish (Mexico) texts of ``app/texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

# ----- restarting -----
BUTTON_RESTART = 'Reiniciar ahora'
RESTART_TIP = 'Cierra Video Multitool y lo vuelve a abrir.'
RESTART_FAILED = 'Video Multitool no pudo volver a abrirse solo ({reason}). Ábrelo tú de nuevo.'

# ----- the app could not start (app/startfail.py): a system message box, before any window -----
START_FAILED_TITLE = 'Video Multitool no pudo iniciar'
START_FAILED = 'Video Multitool no pudo iniciar.\n\nMotivo: {reason}'
START_FIX_SOURCE = ('Falta instalar algo que necesita. Abre una terminal en la carpeta de la app ({folder}), ejecuta '
                    'esta línea y vuelve a abrir la app:\n\n{command}')
START_FIX_PACKAGED = ('Una parte de la app falta o está dañada (quizá la quitó un antivirus). Descarga la app de '
                      'nuevo y reemplaza su carpeta:\n\n{page}')
START_FIX_OTHER = ('Ábrela una vez más. Si vuelve a fallar, quizá la causa sea uno de tus ajustes: cambia el nombre '
                   'de este archivo y la app iniciará con los ajustes estándar:\n\n{settings}')
START_LOG = 'Los detalles, para mostrárselos a quien te ayude con la app, están en:\n\n{log}'

# ===== the Settings page =====
GROUP_FILES = 'Archivos'
GROUP_PROGRAMS = 'Programas'
GROUP_APP = 'Aplicación'
GROUP_ADVANCED = 'Avanzado'
GROUP_UPDATES = 'Versión y actualizaciones'

# ----- Files -----
OUTPUT_FOLDER = 'Carpeta de salida'
OUTPUT_FOLDER_NOTE = ('Todo lo que crea la app va a esta carpeta y tus originales se quedan como están, a menos que '
                      'elijas otra cosa en una página.')
BUTTON_OPEN = 'Abrir'
OPEN_NAME = 'Abrir la carpeta de salida'
BUTTON_CHOOSE = 'Elegir…'
CHOOSE_NAME = 'Elegir la carpeta de salida'
OUTPUT_PROBLEM = '{problem} La carpeta de salida sigue siendo {folder}.'
OUTPUT_CHANGED = ('Los trabajos nuevos usarán esta carpeta. Los archivos ya creados se quedan donde están (no se mueve '
                  'nada), y los trabajos en curso terminan en la carpeta anterior.')
LOG_OUTPUT_SET = 'Se cambió la carpeta de salida.'
CREATED = 'Archivos creados en esta carpeta de salida'
CREATED_COLUMNS = ('Fecha y hora', 'Tipo', 'Archivo (dentro de la carpeta de salida)', 'Origen')
CREATED_TIP = 'Haz doble clic en un archivo para mostrarlo en {manager}.'
CREATED_EMPTY = 'Nada todavía. Aquí aparecerán los archivos que cree la app.'
CREATED_NONE = 'Ninguno todavía'
CREATED_COUNT = Plural('{count} archivo creado por la app, el más nuevo primero',
                       '{count} archivos creados por la app, los más nuevos primero')
BUTTON_REFRESH = 'Recargar'
REFRESH_NAME = 'Recargar la lista de archivos creados'

# ----- Programs -----
PROGRAMS = 'Motor de video (ffmpeg)'
BUTTON_CHECK_AGAIN = 'Revisar de nuevo'
CHECK_AGAIN_NAME = 'Revisar los programas de nuevo'
PATH_NAME = 'Dónde está {name}'
PATH_PLACEHOLDER = 'Se encuentra solo'
NOT_FOUND_INSTALL = 'No se encontró. Haz clic en {install} o elige su archivo con {browse}'
NOT_FOUND_BROWSE = 'No se encontró. Instálalo y luego elige su archivo con {browse}'
PATH_TIP = 'Déjalo vacío para usar la copia instalada. Elige un archivo aquí solo para usar otra copia.'
BUTTON_BROWSE = 'Buscar…'
BROWSE_NAME = 'Elegir el archivo de {name}'
LOCATE = 'Elegir el archivo de {name}'
FILTER_PROGRAMS = 'Programas (*.exe)'
FILTER_ALL = 'Todos los archivos (*)'
SETUP = 'Configuración inicial'
CHECKING = 'Revisando…'
CHECKING_NAME = '{name}: revisando'
FOUND_NAME = '{name}: encontrado, {text}'
PROBLEM_NAME = '{name}: problema: {text}'
PROGRAMS_MISSING = 'Falta o no arranca'
PROGRAMS_ALL_FOUND = 'Instalado'

# ----- App -----
LANGUAGE = 'Idioma'
LANGUAGE_NOTE = 'Un idioma nuevo se ve después de reiniciar Video Multitool.'
LANGUAGE_RESTART = 'Reinicia Video Multitool para usar {language}.'
VIDEOS_AT_ONCE = 'Videos a la vez'
VIDEOS_AT_ONCE_NOTE = 'En cuántos videos se trabaja al mismo tiempo. Dos rara vez van más rápido que uno.'
VIDEOS_AT_ONCE_TIP = 'Un solo video ya usa todo el procesador. Con dos, la computadora se vuelve más lenta de usar.'
AUTOMATIC = 'Automático ({count})'
APPEARANCE = 'Claro u oscuro'
APPEARANCE_NOTE = 'La primera opción cambia junto con tu computadora.'
APPEARANCE_CHOICES = {'system': 'Igual que esta computadora', 'light': 'Claro', 'dark': 'Oscuro'}
LOOK = 'Estilo'
LOOK_NOTE = 'Cómo se ve la app. Los dos tienen una versión clara y una oscura. Se aplica al instante.'
LOOK_CHOICES = {'monitors': 'Monitores', 'monochrome': 'Monocromo'}
LOOK_NOTES = {'monitors': 'Esquinas rectas. Lo que está en curso se marca en rojo.',
              'monochrome': 'Botones redondeados e íconos en las pestañas. Negro, blanco y gris.'}
ANIMATIONS = 'Animaciones'
ANIMATIONS_NAME = 'Usar animaciones'
ANIMATIONS_NOTE = 'Movimientos cortos y suaves cuando algo aparece o se mueve. Apagadas: todo cambia de golpe.'
REDUCED_MOTION = 'Tu computadora está configurada para mostrar menos movimientos, así que nada se mueve.'
BRING_FORWARD = 'Traer la ventana al frente cuando abro archivos'
BRING_FORWARD_NOTE = ('Haz doble clic en un video en el Explorador o en Finder y la app pasa al frente, aunque esté '
                      'minimizada o en la bandeja. Apagado: el archivo se abre, pero la ventana se queda donde está.')
KEEP_DATE = 'Dar a los archivos nuevos la fecha del original'
KEEP_DATE_NOTE = ('Un video de junio pasado que conviertes hoy se queda en junio al ordenar por fecha. Apagado: los archivos nuevos '
                  'llevan la fecha de hoy. “Quitar datos privados” siempre usa la fecha de hoy.')
TELL_WHEN_DONE = 'Avisar cuando termina un trabajo largo'
TELL_WHEN_DONE_NOTE = ('Cuando termina un trabajo de más de 30 segundos y estás en otra app, el botón de la barra de tareas o del '
                       'Dock llama tu atención. No hace ningún sonido.')
PLAY_OPENED = 'Reproducir de inmediato al hacer doble clic en un video'
PLAY_OPENED_NOTE = 'Haz doble clic en un video en el Explorador o en Finder y empieza a reproducirse. Apagado: se abre en pausa.'
TRAY = 'El botón Cerrar deja la app abierta en la bandeja'
TRAY_NOTE = ('La ventana se oculta en vez de cerrarse. Haz clic en el ícono de la bandeja para mostrarla; elige Salir '
             'en su menú para cerrar la app.')
NO_TRAY = 'Esta computadora no muestra una bandeja, así que la app no puede ocultarse ahí.'
START_WITH_WINDOWS = 'Iniciar con Windows'
START_WITH_WINDOWS_NOTE = ('Se abre oculta en la bandeja cuando inicias sesión, así que el primer video que abras '
                           'aparece de inmediato.')
START_READ_FAILED = 'La app no pudo ver si se inicia con Windows: {error}'
START_MOVED = 'Esto se activó cuando la app estaba en otra carpeta. Apágalo y vuelve a encenderlo.'
START_SWITCHED_OFF = ('Está desactivado en el Administrador de tareas › Aplicaciones de arranque, así que Windows no '
                      'lo inicia. Actívalo ahí para usarlo.')
START_CHANGE_FAILED = 'Esto no se pudo cambiar: {error}'
OPEN_WITH = 'Abrir archivos de video con Video Multitool'
BUTTON_REMOVE = 'Quitar'
REMOVE_TIP = 'Quita Video Multitool de “Abrir con”. Las otras apps no cambian.'
REMOVE_NAME = 'Quitar Video Multitool de Abrir con'
BUTTON_SET_UP = 'Configurar'
SET_UP_TIP = 'Agrega Video Multitool a “Abrir con” para archivos de video.'
SET_UP_NAME = 'Configurar que los archivos de video se abran con Video Multitool'
OPEN_WITH_WINDOWS_ABOUT = ('Agrega Video Multitool a “Abrir con” para archivos de video. Luego Windows te deja '
                           'elegirlo; nada cambia hasta que lo hagas.')
OPEN_WITH_WINDOWS_DONE = ('Listo. Para usarlo: haz clic derecho en un video › Abrir con › Elegir otra aplicación › '
                          'Video Multitool › Siempre. Vuelve a configurarlo si mueves esta carpeta.')
OPEN_WITH_MOVED = 'Esto se configuró cuando la app estaba en otra carpeta. Presiona Configurar de nuevo.'
OPEN_WITH_MAC_ABOUT = 'Agrega Video Multitool a “Abrir con” para archivos de video. Nada cambia hasta que lo elijas.'
OPEN_WITH_MAC_DONE = ('Listo. Para usarlo: selecciona un video en Finder, presiona ⌘I, elige Video Multitool en '
                      '“Abrir con” y luego Cambiar todo…. Vuelve a configurarlo si mueves esta carpeta.')
OPEN_WITH_MAC_REFUSED = 'macOS no aceptó la app como opción para archivos de video ({reason}).'
OPEN_WITH_SETTING_UP = 'Configurando…'
OPEN_WITH_JOB = 'Configurar la apertura de archivos de video'
OPEN_WITH_FAILED = 'No funcionó: {error}'
OPEN_WITH_REMOVED = 'Listo. Video Multitool ya no aparece en “Abrir con”. Las otras apps no cambiaron.'

# ----- Advanced → Run tests -----
RUN_TESTS = 'Ejecutar pruebas'
RUN_TESTS_NOTE = ('Revisa que la app funcione en esta computadora. Las pruebas usan videos pequeños propios en una '
                  'carpeta temporal; tu configuración y tus archivos nunca se tocan.')
TEST = 'Prueba'
TEST_NOTE = ('“App y partes compartidas” cubre la ventana, la seguridad de los archivos y todo lo que las páginas '
             'tienen en común.')
TEST_NAME = 'Qué pruebas ejecutar'
SUITE_ALL = 'Todo'
SUITE_SHARED = 'App y partes compartidas'
BUTTON_DETAILS = 'Detalles…'
DETAILS_TIP = 'Qué pruebas fallaron y por qué, como texto que puedes copiar.'
DETAILS_NAME = 'Detalles de los resultados de las pruebas'
TESTING = 'Probando {suite}… El avance se ve en la barra de abajo y en Actividad.'
TEST_JOB = 'Prueba: {suite}'
TESTS_PASSED = 'Todas las pruebas pasaron: {summary}'
TESTS_CANCELLED = 'Pruebas canceladas.'
TEST_RESULTS = 'Resultados de las pruebas'
CHECK_APP = 'Revisar la app'
CHECK_APP_NOTE = ('Revisa que todo lo que la app necesita funcione en esta computadora. Tarda unos segundos y usa un video pequeño '
                  'propio; tus archivos nunca se tocan.')
CHECK_RESULTS = 'Revisión de la app'
CHECKING = 'Revisando la app…'
CHECK_CANCELLED = 'La revisión se canceló.'
CHECK_ALL_GOOD = 'Todo funciona.'
CHECK_PROBLEMS = Plural('{count} problema:', '{count} problemas:')
CHECK_DETAILS_TIP = ('Lo que se revisó, como texto que puedes copiar y enviar. No contiene nombres de tus archivos ni de tus '
                     'carpetas.')
CHECK_TITLES = {'pages': 'Todas las páginas cargan', 'playing': 'Se pueden reproducir videos', 'making': 'Se pueden crear videos',
                'room': 'Hay espacio para archivos nuevos', 'saving': 'Los ajustes se pueden guardar'}
CHECK_PAGES_BROKEN = 'Una parte de la app está dañada. Descarga la app otra vez y reemplaza esta copia.'
CHECK_PLAYING_BROKEN = 'La parte que reproduce videos está dañada. Descarga la app otra vez y reemplaza esta copia.'
CHECK_MAKING_BROKEN = 'El motor de video no pudo crear un video pequeño. Instálalo otra vez en Configuración › Programas.'
CHECK_SAVING_BROKEN = ('Los ajustes no se pueden guardar en este momento. Cierra otros programas que puedan estar usándolos y revisa '
                       'otra vez.')
CHECK_FAILED = 'Esto no se pudo revisar. Abre Detalles, copia todo y envíaselo a quien te ayude con la app.'
TESTS_NOT_INSTALLED = ('Las herramientas de prueba no están instaladas. Instálalas con:\n'
                       'python -m pip install pytest pytest-qt')
UNKNOWN_SUITE = 'Conjunto de pruebas desconocido: {suite}'
TESTS_STARTING = 'Iniciando…'
TESTS_PASSED_COUNT = Plural('{count} correcta', '{count} correctas')
TESTS_FAILED_COUNT = Plural('{count} falló', '{count} fallaron')
TESTS_FINISHED_IN = 'terminó en {seconds} s'
TESTS_NONE = 'No se encontraron pruebas.'
TESTS_COULD_NOT_RUN = ('Las pruebas no pudieron ejecutarse (error {code}). Los detalles están en Actividad › Registro.')
LOG_TESTS_RUNNING = 'Ejecutando pruebas: {suite}'
LOG_TESTS_FINISHED = 'Pruebas terminadas: {summary}'

# ----- Advanced → Keyboard shortcuts -----
SHORTCUTS_SETTING_NOTE = ('Todas las teclas que puedes usar, página por página. {key} abre la lista desde cualquier '
                          'lugar.')
SHORTCUTS_SHOW = 'Mostrar atajos'

# ----- the tray menu -----
TRAY_SHOW = 'Mostrar Video Multitool'
TRAY_QUIT = 'Salir'

# ----- a file the app was replacing when it was stopped (app/lostfiles.py) -----
LOST_TITLE = 'Un archivo no está en su carpeta'
LOST_SUMMARY = Plural('“{name}” no está en su carpeta.', '{count} archivos no están en sus carpetas.')
LOST_WHY = ('Video Multitool se detuvo (una falla, un corte de luz…) mientras ponía una versión modificada en lugar '
            'del original. La app no ha movido nada desde entonces; aquí está cada versión.')
LOST_FILE = ('{name}\n{folder}\n\nVersión anterior, como estaba antes:\n{old}\n\n'
             'Versión nueva, con los cambios y un nombre temporal:\n{new}')
LOST_OLD_IN_BIN = 'Búscala en la Papelera de reciclaje (Papelera en Mac)'
LOST_WHAT_NOW = ('Para recuperar un archivo, ponle a su versión nueva el nombre del archivo, o copia la versión '
                 'anterior a su carpeta. Este mensaje vuelve a salir cada vez que abres la app hasta que el archivo '
                 'esté de nuevo en su carpeta. Si ya lo resolviste de otra forma, borra el archivo con el nombre '
                 'temporal.')
