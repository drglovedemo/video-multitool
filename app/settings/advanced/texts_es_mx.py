"""Spanish (Mexico) texts of ``app/settings/advanced/texts.py``."""
from core.language import Plural

# ----- the programs -----
PROGRAMS = 'Motor de video (ffmpeg)'
PROGRAMS_WORDS = 'ffmpeg ffprobe programas instalar actualizar descargar ruta falta'
BUTTON_CHECK_AGAIN = 'Revisar de nuevo'
CHECK_AGAIN_NAME = 'Revisar los programas de nuevo'
PATH_NAME = 'Dónde está {name}'
PATH_PLACEHOLDER = 'Se encuentra solo'
NOT_FOUND_INSTALL = 'No se encontró. Haz clic en {install} o elige su archivo con {browse}'
NOT_FOUND_BROWSE = 'No se encontró. Instálalo y luego elige su archivo con {browse}'
PATH_TIP = 'Déjalo vacío para usar la copia instalada.'
BUTTON_BROWSE = 'Buscar…'
BROWSE_NAME = 'Elegir el archivo de {name}'
LOCATE = 'Elegir el archivo de {name}'
FILTER_PROGRAMS = 'Programas (*.exe)'
FILTER_ALL = 'Todos los archivos (*)'
CHECKING = 'Revisando…'
CHECKING_NAME = '{name}: revisando'
FOUND_NAME = '{name}: encontrado, {text}'
PROBLEM_NAME = '{name}: problema: {text}'
PROGRAMS_MISSING = 'Falta o no arranca'
PROGRAMS_ALL_FOUND = 'Instalado'

# ----- how many at once -----
VIDEOS_AT_ONCE = 'Videos a la vez'
VIDEOS_AT_ONCE_NOTE = 'Dos rara vez van más rápido que uno, y la computadora se vuelve más lenta de usar.'
VIDEOS_AT_ONCE_WORDS = 'paralelo simultáneo mismo tiempo velocidad hilos procesador'
AUTOMATIC = 'Automático ({count})'

# ----- the line in the overview -----
NOW_FOUND = 'Motor de video instalado'
NOW_MISSING = Plural('Falta {names}, o no arranca', 'Faltan {names}, o no arrancan')
NOW_AT_ONCE = Plural('{count} video a la vez', '{count} videos a la vez')

# ----- Run tests -----
RUN_TESTS = 'Ejecutar pruebas'
RUN_TESTS_NOTE = 'Tu configuración y tus archivos nunca se tocan.'
TESTS_WORDS = 'revisar comprobar diagnóstico problema funciona dañada'
TEST = 'Prueba'
TEST_NAME = 'Qué pruebas ejecutar'
SUITE_ALL = 'Todo'
SUITE_SHARED = 'App y partes compartidas'
BUTTON_DETAILS = 'Detalles…'
DETAILS_TIP = 'Qué pruebas fallaron y por qué.'
DETAILS_NAME = 'Detalles de los resultados de las pruebas'
TESTING = 'Probando {suite}… Actividad muestra el avance.'
TEST_JOB = 'Prueba: {suite}'
TESTS_PASSED = 'Todas las pruebas pasaron: {summary}'
TESTS_CANCELLED = 'Pruebas canceladas.'
TEST_RESULTS = 'Resultados de las pruebas'
CHECK_APP = 'Revisar la app'
CHECK_APP_NOTE = 'Tarda unos segundos. Tus archivos nunca se tocan.'
CHECK_RESULTS = 'Revisión de la app'
CHECKING_APP = 'Revisando la app…'
CHECK_CANCELLED = 'La revisión se canceló.'
CHECK_ALL_GOOD = 'Todo funciona.'
CHECK_PROBLEMS = Plural('{count} problema:', '{count} problemas:')
CHECK_DETAILS_TIP = 'Lo que se revisó, para copiar y enviar. No contiene nombres de tus archivos ni carpetas.'
CHECK_TITLES = {'pages': 'Todas las páginas cargan', 'playing': 'Se pueden reproducir videos', 'making': 'Se pueden crear videos',
                'room': 'Hay espacio para archivos nuevos', 'saving': 'Los ajustes se pueden guardar'}
CHECK_PAGES_BROKEN = 'Una parte de la app está dañada. Descarga la app otra vez y reemplaza esta copia.'
CHECK_PLAYING_BROKEN = 'La parte que reproduce videos está dañada. Descarga la app otra vez y reemplaza esta copia.'
CHECK_MAKING_BROKEN = 'El motor de video no pudo crear un video pequeño. Instálalo otra vez en Configuración › Avanzado.'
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
