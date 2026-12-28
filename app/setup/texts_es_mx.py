"""Spanish (Mexico) texts of ``app/setup/texts.py``: same names, same {fields}. Informal "tú"."""

# ----- the language step -----
WELCOME_TITLE = 'Te damos la bienvenida a Video Multitool'
WELCOME_INTRO = ('Convierte, recorta, une y reproduce los videos de esta computadora. Tus originales se quedan '
                 'como están, a menos que elijas cambiarlos.')
STEP = 'Paso {number} de {count}'
LANGUAGE_TITLE = 'Idioma'
LANGUAGE_INTRO = 'Elige tu idioma. Puedes cambiarlo después en Configuración › Aplicación.'

# ----- the second step: the look -----
LOOK_TITLE = 'Elige cómo se ve la app'
LOOK_INTRO = 'Haz clic en una imagen y toda la app cambia al instante.'
APPEARANCE_TITLE = 'Claro u oscuro'
APPEARANCE_CHOICES = {'system': 'Igual que esta computadora', 'light': 'Claro', 'dark': 'Oscuro'}
LOOK_LATER = 'Puedes cambiarlo después en Configuración › Aplicación.'
BUTTON_BACK = 'Atrás'

# ----- the setup window -----
WINDOW_TITLE = 'Prepara la app'
INTRO = ('Para trabajar con videos, la app necesita un programa de ayuda gratuito. Haz clic en Instalar y se descarga a la carpeta '
         'de la app. Nada más cambia en esta computadora.')
INTRO_READY = 'Estos programas de ayuda gratuitos hacen parte del trabajo de la app.'
UNIT_NAMES = {'ffmpeg': 'Motor de video (ffmpeg)'}
PURPOSE = {'ffmpeg': 'La app lo usa para abrir, cambiar y guardar videos.'}
NEEDED = 'Necesario'
OPTIONAL = 'Opcional'
ABOUT_SIZE = '{kind}, unos {size}'
FROM = 'Gratis, de {publisher}'
PUBLISHERS = {"Gyan's GitHub releases": 'Gyan, en GitHub', 'ffmpeg.martin-riedl.de': 'Martin Riedl'}
STATUS_FOUND = 'Instalado'
STATUS_INSTALLED = 'Instalado'
STATUS_MISSING = 'Todavía no está instalado'
STATUS_BROKEN = 'Instalado, pero no arranca. Haz clic en Reinstalar para tener una copia nueva.'
STATUS_MISSING_MANUAL = 'Todavía no está instalado. {manual}'
STATUS_WAITING = 'Iniciando…'
STATUS_CANCELLED = 'Cancelado. No se instaló nada.'
WITHOUT = 'Puedes seguir sin él, pero la app no puede trabajar con videos hasta que se instale el motor de video.'
GOES_ON = 'Ya puedes seguir. La descarga continúa en segundo plano.'
APP_READY = 'La app está lista para usarse.'
ALL_READY = 'Todo está listo.'
UNEXPECTED = 'No funcionó, así que no se instaló nada. Revisa tu conexión a internet y presiona Reintentar.'
DETAILS_NAME = 'Por qué no se instaló {unit}'
BUTTON_INSTALL = 'Instalar'
BUTTON_REINSTALL = 'Reinstalar'
BUTTON_UPDATE = 'Actualizar'
BUTTON_TRY_AGAIN = 'Reintentar'
BUTTON_CANCEL = 'Cancelar'
BUTTON_CONTINUE = 'Continuar'
CONTINUE_TIP = 'Cierra esta ventana. Las instalaciones en curso siguen; Actividad las muestra.'
INSTALL_NAME = 'Instalar {unit}'
REINSTALL_NAME = 'Reinstalar {unit}'
UPDATE_NAME = 'Actualizar {unit}'
CANCEL_NAME = 'Cancelar la instalación de {unit}'
PROGRESS_NAME = 'Avance de {unit}'

# ----- installing by hand -----
MANUAL_MAC = ('Abre la app llamada Terminal, escribe esto y presiona Enter: brew install {package}. Si no funciona, primero '
              'consigue Homebrew, gratuito, en brew.sh.')
MANUAL_OTHER = 'Busca “ffmpeg” en la app con la que agregas programas a esta computadora.'
# ----- progress -----
JOB_TITLE = 'Instalar {unit}'
JOB_TITLE_UPDATE = 'Actualizar {unit}'
STATUS_DOWNLOADING = 'Descargando… {done} de {total} MB'
STATUS_DOWNLOADING_SIZE_UNKNOWN = 'Descargando… {done} MB'
STATUS_CHECKING = 'Revisando la descarga…'
STATUS_TESTING = 'Probando que funcione…'
STATUS_PLACING = 'Instalando…'
JOB_INSTALLED = 'Instalado: {unit}'

# ----- Settings → Programs -----
RUN_SETUP_AGAIN = 'Repetir la configuración inicial'
RUN_SETUP_AGAIN_TIP = 'Elige el idioma, y ve o instala lo que la app descarga.'
INSTALL_TIP = 'Descarga el motor de video (ffmpeg) de {publisher} a la carpeta de la app.'
REINSTALL_TIP = ('Descarga otra vez el motor de video (ffmpeg) de {publisher}. La copia que no funciona se reemplaza cuando la nueva ya se '
                 'probó.')
UPDATE_TIP = ('Consigue el motor de video (ffmpeg) más nuevo de {publisher}. La copia de la app se reemplaza cuando la nueva ya se probó.')
BAR_MISSING = 'Falta el motor de video. Instálalo en Configuración › Programas.'
BAR_BROKEN = 'El motor de video no arranca. Instálalo de nuevo en Configuración › Programas.'
# ----- why an install failed -----
NOT_HERE = 'La app no puede instalar sola el motor de video (ffmpeg) en esta computadora. {manual}'
NO_CONNECTION = 'No se pudo llegar al sitio de descarga: {reason}. Revisa la conexión a internet e inténtalo de nuevo.'
NOT_SECURE = ('La conexión con el sitio de descarga no era segura, así que no se descargó nada. Revisa que la fecha y la hora de '
              'esta computadora estén bien e inténtalo de nuevo.')
HTTP_ERROR = ('El sitio de descarga tiene un problema en este momento, así que no se instaló nada. Inténtalo en un rato. Si sigue '
              'pasando, busca una versión más nueva de Video Multitool en Configuración › Aplicación.')
MOVED = ('La descarga se cambió a otro sitio web, así que por seguridad no se descargó nada. Busca una versión más nueva de Video '
         'Multitool en Configuración › Aplicación.')
NOT_HTTPS = 'El sitio de descarga usó una conexión que no es segura, así que la descarga se detuvo. Inténtalo más tarde.'
TOO_BIG = 'La descarga es mucho más grande de lo que debería, así que se detuvo. Inténtalo más tarde.'
CUT_OFF = 'La descarga se detuvo antes de terminar. Revisa la conexión a internet e inténtalo de nuevo.'
NO_CHECKSUM = 'La app no pudo asegurarse de que esta sea la descarga verdadera, así que no se instaló. Inténtalo más tarde.'
BAD_CHECKSUM = 'La descarga llegó dañada o cambiada, así que no se instaló. Inténtalo de nuevo.'
BAD_ARCHIVE = ('La descarga no es lo que la app esperaba, así que no se instaló. Inténtalo más tarde o busca una versión más nueva de '
               'Video Multitool en Configuración › Aplicación.')
BAD_SIGNATURE = 'La app no pudo asegurarse de quién hizo esta descarga, así que no se instaló. Inténtalo más tarde.'
DOES_NOT_RUN = ('El motor de video se descargó pero no arranca en esta computadora, así que no se instaló. Quizá un antivirus lo '
                'detiene. Reinicia la computadora e inténtalo de nuevo.')
NO_RELEASE_FILE = ('La descarga ya no está donde estaba, así que no se descargó nada. Inténtalo más tarde o busca una versión más '
                   'nueva de Video Multitool en Configuración › Aplicación.')
BUSY = ('El motor de video se está usando en este momento, así que se dejó como estaba. Espera a que la app termine tus videos '
        'e inténtalo de nuevo.')
ALREADY_NEWEST = 'Ya tienes el motor de video más nuevo.'
ALREADY_THERE = 'El motor de video ya está en la carpeta de la app. Se dejó como estaba.'
# ----- Activity → Log -----
LOG_DETAIL = 'Por qué: {detail}'
LOG_SOURCE = 'Descargando {file} de {url}'
LOG_CHECKSUM_OK = '{file}: la suma de verificación coincide ({sha256})'
LOG_SIGNATURE_OK = '{program}: firmado por quien lo publica (equipo {team})'
LOG_RUNS = '{program} arranca: {version}'
LOG_PLACED = 'Se instaló {program} en {folder}'
LOG_ALREADY_NEWEST = '{program} ya es la versión más nueva: {version}'
LOG_NOT_PUT_BACK = ('No se pudo regresar la copia anterior de {program} a su lugar ({reason}). Está en {folder}; '
                    'presiona Instalar para conseguir una nueva.')
REASON_HTTP = 'error {code}'
REASON_CERTIFICATE = 'no se pudo comprobar su certificado'
REASON_CUT_OFF = 'la descarga se detuvo antes de terminar'
REASON_TIMED_OUT = 'no respondió a tiempo'
REASON_NO_NAME = 'parece que esta computadora no tiene internet'
REASON_DROPPED = 'se cortó la conexión'
REASON_REFUSED = 'rechazó la conexión'
REASON_NO_ANSWER = 'no respondió'
LOG_MIRROR = 'No se pudo conectar con {publisher} ({reason}); se descarga la versión más pequeña desde {mirror}.'
LOG_NOTHING_TO_DO = 'Nada que instalar: {unit} ya se encontró.'
LOG_CLEARED_PATH = ('Se borró la ruta de {program} en Configuración, que ya no existe: ahora se usa la copia propia '
                    'de la app.')
