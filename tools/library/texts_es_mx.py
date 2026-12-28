"""Library in Spanish (Mexico)."""
from core.language import Plural

TITLE = 'Biblioteca'
DESCRIPTION = 'Tus carpetas de videos: qué hay en cada archivo y sus datos'

# ----- la línea de arriba -----
SEARCH = 'Buscar'
SEARCH_NAME = 'Buscar en títulos, series, nombres de archivo y carpetas'
CLEAR_SEARCH = 'Borrar la búsqueda'
COUNT = Plural('{count} video, {size}', '{count} videos, {size}')
COUNT_OF = Plural('{found} de {count} video', '{found} de {count} videos')
ONLY = {'': 'Todos', 'unreadable': 'Ilegibles', 'no_cover': 'Sin portada', 'missing': 'No están'}
ONLY_NAME = 'Qué videos se muestran'
ADD_FOLDER = 'Agregar carpeta…'
FOLDERS = 'Carpetas'
FOLDERS_TIP = 'Las carpetas de esta lista'
SHOW_FOLDER = 'Mostrar carpeta'
FORGET_FOLDER = 'Quitar de la lista'
FORGET_TIP = 'La carpeta y sus videos se quedan como están'
LOOK_AGAIN = 'Volver a revisar'
LOOK_AGAIN_TIP = 'Buscar videos nuevos, cambiados o quitados'
CHOOSE_FOLDER_TITLE = 'Elige una carpeta de videos'

# ----- nada que mostrar -----
DROP_HERE = 'Suelta aquí una carpeta de videos'
CHOOSE_FOLDER = 'Elegir carpeta…'
LOOKING = 'Buscando videos…'
NOTHING_FOUND = 'Ningún video coincide con “{words}”.'
NONE_OF_THESE = {'unreadable': 'Se pudieron leer todos los videos.', 'no_cover': 'Todos los videos tienen portada.',
                 'missing': 'No falta ningún video.'}
NO_VIDEOS = 'No hay videos en estas carpetas.'
MISSING_ONE = 'No se encontró “{name}”. Conecta su unidad y vuelve a revisar.'
MISSING_MORE = 'No se encontraron {count} carpetas: {names}. Conecta sus unidades y vuelve a revisar.'
MISSING_TIP = 'Sus videos siguen en la lista como se vieron la última vez.'
GONE_ONE = '“{name}” ya no está ahí.'
GONE_MORE = '{count} videos ya no están ahí: {names}.'
GONE_TIP = 'Se borró, se movió o cambió de nombre. En Carpetas puedes quitarlo de la lista.'

# ----- la lista -----
COLUMNS = {'cover': 'Portada', 'title': 'Título', 'year': 'Año', 'show': 'Serie', 'season': 'Temp.', 'episode': 'Episodio',
           'length': 'Duración', 'picture': 'Imagen', 'codec': 'Códec', 'size': 'Tamaño', 'added': 'Agregado',
           'file': 'Nombre del archivo', 'folder': 'Carpeta'}
LIST_NAME = 'Lista de videos'
NOT_READ = 'Ilegible'
WENT_WRONG = 'Algo salió mal dentro de la app. Usa Volver a revisar. Si vuelve a pasar, lo que ocurrió está en Actividad, en Registro.'
AWAY = 'No está'
AWAY_TIP = 'Esta carpeta o unidad no está disponible ahora.'
GONE = '“{name}” ya no está ahí: se borró, se movió o cambió de nombre.'
GONE_CHOSEN = Plural('{count} de los videos elegidos ya no está ahí.', '{count} de los videos elegidos ya no están ahí.')
AWAY_CHOSEN = Plural('La carpeta o unidad de {count} video elegido no está disponible ahora.',
                     'Las carpetas o unidades de {count} videos elegidos no están disponibles ahora.')
FROM_NAME = 'El archivo no tiene título; este es su nombre.'
HAS_COVER = 'La portada que trae el archivo'
NO_COVER = 'El archivo no tiene portada; esta es una imagen del video.'
NO_PICTURE = 'Este archivo tiene sonido, pero no imagen.'

# ----- el menú del clic derecho -----
PLAY = 'Reproducir'
EDIT_MENU = 'Editar datos…'
SHOW_FILE = 'Mostrar archivo'
PUT_BACK_MENU = 'Regresar la versión anterior…'

# ----- un video -----
CHOOSE_ONE = 'Elige un video para ver qué contiene.'
SEVERAL = Plural('{count} video elegido, {size}', '{count} videos elegidos, {size}')
READING = 'Leyendo el archivo…'
NO_DETAILS = 'Este archivo aún no tiene título, año ni serie.'
SHOW_SEASON_EPISODE = '{show}, temporada {season}, episodio {episode}'
SHOW_SEASON = '{show}, temporada {season}'
SHOW_EPISODE = '{show}, episodio {episode}'
SEASON_EPISODE = 'Temporada {season}, episodio {episode}'
ONLY_SEASON = 'Temporada {season}'
ONLY_EPISODE = 'Episodio {episode}'
EDIT = 'Editar datos…'
CONVERT = 'Convertir…'
CONVERT_TIP = 'Abre Convertir con este video en su lista'
PLAYS = {'phone': 'Se ve en prácticamente cualquier teléfono', 'tv': 'Se ve desde una memoria USB en la mayoría de las teles'}
MAY_NOT_PLAY = {'phone': 'Quizá no se vea bien en un teléfono', 'tv': 'Quizá no se vea bien en una tele'}
WHY_FILE_PHONE = 'No todos los teléfonos abren archivos {kind}.'
WHY_FILE_TV = 'No todas las teles abren archivos {kind}.'
WHY_NEW_PHONE = '{codec} solo se ve en teléfonos más nuevos.'
WHY_NEW_TV = '{codec} solo se ve en teles más nuevas.'
WHY_NEWEST_TV = '{codec} solo se ve en las teles más recientes.'
WHY_CODEC_PHONE = 'Casi ningún teléfono reproduce {codec}.'
WHY_CODEC_TV = 'Casi ninguna tele actual reproduce {codec}.'
WHY_COLOURS = 'Sus colores están guardados con más detalle del que leen casi todos los aparatos.'
WHY_4K = 'Su imagen es más grande que Full HD y necesita una tele 4K.'
WHY_HUGE = 'Su imagen es más grande que 4K.'
WHY_FAST = 'Tiene más de 60 cuadros por segundo.'
WHY_HDR = 'Es HDR: en una pantalla sin HDR los colores se ven pálidos.'
WHY_SOUND_PHONE = 'Quizá no se oiga: casi ningún teléfono reproduce {codec}.'
WHY_SOUND_TV = 'Quizá no se oiga: muchas teles no reproducen {codec}.'
VIDEO = 'Imagen'
SOUND = 'Sonido'
SUBTITLES = 'Subtítulos'
CHAPTERS = 'Capítulos'
NO_SOUND = 'No tiene'
FOLDER = 'Carpeta'
RATE = '{rate} cuadros por segundo'
ABOUT_RATE = 'unos {rate} cuadros por segundo'
BITS = 'color de {bits} bits'
INTERLACED = 'entrelazado'
TURNED = 'girado {degrees}°'
CHANNELS = '{count} canales'
AS_PICTURES = 'como imágenes'
MORE_TRACKS = Plural('y {count} más', 'y {count} más')
LANGUAGES = {'en': 'inglés', 'es': 'español', 'fr': 'francés', 'de': 'alemán', 'it': 'italiano', 'pt': 'portugués', 'nl': 'neerlandés',
             'ja': 'japonés', 'ko': 'coreano', 'zh': 'chino', 'ru': 'ruso', 'uk': 'ucraniano', 'pl': 'polaco', 'sv': 'sueco',
             'nb': 'noruego', 'no': 'noruego', 'da': 'danés', 'fi': 'finés', 'tr': 'turco', 'ar': 'árabe', 'he': 'hebreo',
             'hi': 'hindi', 'cs': 'checo', 'hu': 'húngaro', 'ro': 'rumano', 'el': 'griego', 'ca': 'catalán', 'th': 'tailandés',
             'vi': 'vietnamita', 'id': 'indonesio', 'la': 'latín'}

# ----- editar -----
FIELDS = {'title': 'Título', 'show': 'Serie', 'season': 'Temporada', 'episode': 'Episodio', 'year': 'Año', 'cover': 'Portada'}
ONLY_SOME = 'Los archivos {kind} solo pueden guardar: {fields}.'
CANNOT_HOLD = 'Los archivos {kind} no tienen lugar para esto'
CHOOSE_PICTURE = 'Elegir imagen…'
CHOOSE_PICTURE_TITLE = 'Elige una portada'
PICTURES = 'Imágenes'
TAKE_OUT = 'Quitar'
NO_COVER_YET = 'Sin portada'
COVERS_REPLACED = 'El archivo trae {count} portadas. La nueva reemplaza todas.'
COVERS_OUT = 'El archivo trae {count} portadas. Se quitan todas.'
CANCEL = 'Cancelar'
SAVE_COPY = 'Guardar copia'
SAVE_COPY_TIP = 'Un archivo nuevo en la carpeta Library de tu carpeta de salida. El original se queda como está.'
SAVE_ORIGINAL = 'En el original…'
SAVE_ORIGINAL_TIP = 'Cambia el archivo mismo, después de comprobar que la imagen y el sonido siguen iguales. La versión anterior se conserva.'
CHANGE_FIRST = 'Primero cambia algo'
BUSY = 'Se está guardando otro video. Espera a que termine.'
DIFFERENT = 'Varía'
SEVERAL_NOTE = Plural('Lo que cambies aquí se guarda en {count} video. El título, el episodio y la portada se editan video por video.',
                      'Lo que cambies aquí se guarda en los {count} videos. El título, el episodio y la portada se editan video por video.')
LEFT_OUT = Plural('{count} video elegido no está o no se puede leer, y queda fuera.',
                  '{count} videos elegidos no están o no se pueden leer, y quedan fuera.')
ONE_AT_A_TIME = 'Solo con un video a la vez'
SAVE_COPIES = Plural('Guardar {count} copia', 'Guardar {count} copias')
SAVE_COPIES_TIP = 'Archivos nuevos en la carpeta Library de tu carpeta de salida. Los originales se quedan como están.'
SAVE_ORIGINALS = 'En los originales…'
SAVE_ORIGINALS_TIP = 'Cambia los archivos mismos, después de comprobar que la imagen y el sonido siguen iguales. Las versiones anteriores se conservan.'

# ----- guardar -----
CONFIRM_TITLE = 'Guardar en el original'
CONFIRM = ('¿Cambiar “{name}” directamente?\n\nPrimero la versión nueva se compara con el original. Solo si la imagen y el sonido son '
           'exactamente iguales ocupa su lugar. La versión anterior va a la {bin} y puedes regresarla aquí.\n\n'
           'Un archivo grande se lee varias veces, así que puede tardar unos minutos.')
CONFIRM_SEVERAL_TITLE = 'Guardar en los originales'
CONFIRM_SEVERAL = Plural(
    '¿Cambiar {count} archivo directamente?\n\nPrimero la versión nueva se compara con el original. Solo si la imagen y el sonido son '
    'exactamente iguales ocupa su lugar. La versión anterior va a la {bin} y puedes regresarla aquí.\n\n'
    'Un archivo grande se lee varias veces, así que puede tardar unos minutos.',
    '¿Cambiar {count} archivos directamente?\n\nPrimero cada versión nueva se compara con su original. Solo si la imagen y el sonido son '
    'exactamente iguales ocupa su lugar. Las versiones anteriores van a la {bin} y puedes regresar cada una aquí.\n\n'
    'Los archivos grandes se leen varias veces, así que puede tardar mucho. Puedes detenerlo después de cualquier archivo.')
CONFIRM_SEVERAL_YES = 'Cambiar los archivos'
BINS = {'windows': 'Papelera de reciclaje', 'mac': 'Papelera'}
CONFIRM_YES = 'Cambiar el archivo'
OTHER_NAME = 'Este archivo tiene además otro nombre en la unidad (un enlace físico). Con ese nombre queda la versión anterior.'
STOP = 'Detener'
STOPPING = 'Deteniendo…'
JOB_COPY = 'Guardar una copia con datos'
JOB_ORIGINAL = 'Guardar los datos en el original'
JOB_COPIES = 'Guardar copias con datos'
JOB_ORIGINALS = 'Guardar los datos en los originales'
JOB_BACK = 'Regresar la versión anterior'
JOB_LOOK = 'Revisar la biblioteca'
WORKING = {'copy': 'Guardando una copia', 'original': 'Guardando en el original', 'back': 'Regresando la versión anterior'}
WORKING_NOTE = {'copy': 'La copia se compara con el original antes de conservarla.',
                'original': 'El archivo sigue como está hasta comprobar que la versión nueva tiene la misma imagen y el mismo sonido.',
                'back': 'El archivo sigue como está hasta que la versión anterior esté lista.'}
LINE = {'copy': 'Guardando una copia de {name}: {percent}%', 'original': 'Guardando en {name}: {percent}%',
        'back': 'Regresando {name}: {percent}%'}
SEVERAL_WORKING = {'copy': 'Guardando copias', 'original': 'Guardando en los originales'}
SEVERAL_WORKING_NOTE = {'copy': 'Cada copia se compara con su original antes de conservarla.',
                        'original': 'Cada archivo sigue como está hasta comprobar que su versión nueva tiene la misma imagen y el mismo sonido.'}
SEVERAL_AT = '{number} de {count}: {name}'
SEVERAL_LINE = {'copy': 'Guardando copias, {number} de {count}: {percent}%',
                'original': 'Guardando en los originales, {number} de {count}: {percent}%'}
LINE_READING = 'Leyendo {done} de {count} videos'
DONE = {'copy': 'Copia guardada en la carpeta Library', 'original': 'Guardado en el original', 'back': 'La versión anterior está de vuelta'}
DONE_NOTE = {'copy': '{name}', 'rebuilt': '{name}. El archivo se armó de nuevo; la imagen y el sonido son iguales.',
             'bin': 'La versión anterior está en la {bin}.', 'kept': 'La versión anterior está en “{folder}”, en tu carpeta de salida.',
             'back': 'La versión con tus cambios está en la {bin}.'}
FAILED = {'copy': 'No se guardó ninguna copia', 'original': 'El original no cambió', 'back': 'No se regresó la versión anterior'}
SEVERAL_DONE = {'copy': Plural('{count} copia guardada en la carpeta Library', '{count} copias guardadas en la carpeta Library'),
                'original': Plural('{count} original cambiado', '{count} originales cambiados')}
SEVERAL_SOME = {'copy': '{done} de {count} copias guardadas', 'original': '{done} de {count} originales cambiados'}
SEVERAL_STOPPED = {'copy': 'Detenido. {done} de {count} copias guardadas.', 'original': 'Detenido. {done} de {count} originales cambiados.'}
SEVERAL_SAME = Plural('{count} ya tenía estos datos.', '{count} ya tenían estos datos.')
SEVERAL_NOT = 'Sin guardar:'
SEVERAL_FAILED = '{name}: {reason}'
SEVERAL_BIN = 'Las versiones anteriores están en la {bin}.'
SEVERAL_KEPT = 'Hay versiones anteriores en “{folder}”, en tu carpeta de salida.'
SEVERAL_OTHER_NAMES = Plural(
    '{count} archivo tiene además otro nombre en la unidad (un enlace físico). Con ese nombre queda la versión anterior.',
    '{count} archivos tienen además otro nombre en la unidad (un enlace físico). Con ese nombre queda la versión anterior.')
STOPPED = {'copy': 'Detenido. No se guardó ninguna copia.', 'original': 'Detenido. El original no cambió.',
           'back': 'Detenido. No cambió nada.'}
CHANGED_HERE = 'Cambiaste este archivo aquí el {date}.'
PUT_BACK = 'Regresar la versión anterior…'
PUT_BACK_TITLE = 'Regresar la versión anterior'
PUT_BACK_CONFIRM = '¿Regresar la versión anterior de “{name}”?\n\nLa versión que está ahora va a la {bin}.'
PUT_BACK_YES = 'Regresarla'
CLOSE_TITLE = 'Datos sin guardar'
CLOSE_QUESTION = Plural('Cambiaste los datos de {count} video y no los guardaste. ¿Cerrar de todos modos?',
                        'Cambiaste los datos de {count} videos y no los guardaste. ¿Cerrar de todos modos?')
CLOSE_YES = 'Cerrar sin guardar'
CLOSE_NO = 'Seguir trabajando'
