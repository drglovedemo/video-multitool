"""Library in Spanish (Mexico)."""
from core.language import Plural

TITLE = 'Biblioteca'
DESCRIPTION = 'Tus videos y sus datos'
EXPLORER = 'Abrir en la Biblioteca de Video Multitool'

# ----- la línea de arriba -----
SEARCH = 'Buscar'
SEARCH_NAME = 'Buscar en títulos, series, nombres de archivo y carpetas'
CLEAR_SEARCH = 'Borrar la búsqueda'
COUNT = Plural('{count} video, {size}', '{count} videos, {size}')
COUNT_OF = Plural('{found} de {count} video', '{found} de {count} videos')
ONLY = {'': 'Todos', 'unsaved': 'Sin guardar', 'failed': 'Fallaron', 'no_cover': 'Sin portada', 'same_title': 'Mismo título', 'unreadable': 'Ilegibles',
        'missing': 'No están'}
ONLY_NAME = 'Qué videos se muestran'
ADD_FOLDER = 'Agregar carpeta…'
FOLDERS = 'Carpetas'
FOLDERS_TIP = 'Las carpetas de esta lista'
SHOW_FOLDER = 'Mostrar carpeta'
FORGET_FOLDER = 'Quitar de la lista'
FORGET_TIP = 'La carpeta y sus videos se quedan como están'
LOOK_AGAIN = 'Volver a revisar'
LOOK_AGAIN_TIP = 'Buscar videos nuevos y cambiados'
CHOOSE_FOLDER_TITLE = 'Elegir una carpeta de videos'
MORE = 'Más'
MORE_TIP = 'Nombres, números y la lista como archivo'
TIDY = 'Ordenar nombres…'
NUMBER = 'Numerar episodios…'
RENAME = 'Renombrar archivos…'
SAVE_ALL = Plural('Guardar {count} video editado', 'Guardar los {count} videos editados')
SAVE_ALL_NONE = 'Guardar los videos editados'
SAVE_LIST = 'Guardar lista como CSV'

# ----- nada que mostrar -----
DROP_HERE = 'Arrastra aquí una carpeta de videos'
CHOOSE_FOLDER = 'Elegir carpeta…'
LOOKING = 'Buscando videos…'
NOTHING_FOUND = 'Ningún video coincide con “{words}”.'
NONE_OF_THESE = {'unreadable': 'Se pudieron leer todos los videos.', 'no_cover': 'Todos los videos tienen portada.',
                 'missing': 'No falta ningún video.', 'unsaved': 'Todos los cambios están guardados.', 'failed': 'Nada falló.',
                 'same_title': 'No hay dos videos con el mismo título.'}
NO_VIDEOS = 'No hay videos en estas carpetas.'
MISSING_ONE = 'No se encontró “{name}”. Conecta su unidad y vuelve a revisar.'
MISSING_MORE = 'No se encontraron {count} carpetas: {names}. Conecta sus unidades y vuelve a revisar.'
MISSING_TIP = 'Sus videos siguen en la lista como se vieron la última vez.'
GONE_ONE = '“{name}” ya no está ahí.'
GONE_MORE = '{count} videos ya no están ahí: {names}.'
GONE_TIP = 'Se borró, se movió o cambió de nombre. En Carpetas puedes quitarlo de la lista.'

# ----- cambios que interrumpió un cierre inesperado -----
LEFT = Plural('La última vez no se guardaron los cambios de {count} video.', 'La última vez no se guardaron los cambios de {count} videos.')
BRING_BACK = 'Recuperar'
BRING_BACK_TIP = 'Vuelven como cambios sin guardar'
DISCARD = 'Descartar'
LEFT_BEHIND = Plural('{count} video ya no está en la lista, así que sus cambios quedaron fuera.',
                     '{count} videos ya no están en la lista, así que sus cambios quedaron fuera.')

# ----- la lista -----
COLUMNS = {'cover': 'Portada', 'title': 'Título', 'year': 'Año', 'show': 'Serie', 'season': 'Temp.', 'episode': 'Episodio',
           'length': 'Duración', 'picture': 'Tamaño de imagen', 'codec': 'Tipo de video', 'size': 'Peso', 'added': 'Agregado',
           'file': 'Nombre del archivo', 'folder': 'Carpeta'}
LIST_NAME = 'Lista de videos'
NOT_READ = 'Ilegible'
STATE = {'unsaved': 'Cambios sin guardar', 'failed': 'No se pudo guardar', 'saved': 'Copia editada'}
WENT_WRONG = 'Algo salió mal dentro de la app. Usa Volver a revisar. El motivo está en Actividad, en Registro.'
AWAY = 'No está'
AWAY_TIP = 'Su carpeta o unidad no está disponible ahora.'
GONE = '“{name}” ya no está ahí: se borró, se movió o cambió de nombre.'
GONE_CHOSEN = Plural('{count} de los videos elegidos ya no está ahí.', '{count} de los videos elegidos ya no están ahí.')
AWAY_CHOSEN = Plural('La carpeta o unidad de {count} video elegido no está disponible ahora.',
                     'Las carpetas o unidades de {count} videos elegidos no están disponibles ahora.')
FROM_NAME = 'Sin título: este es el nombre del archivo'
HAS_COVER = 'Portada'
NO_COVER = 'Sin portada: esta imagen es del video'
NO_PICTURE = 'Este archivo tiene sonido, pero no imagen.'

# ----- el menú del clic derecho -----
PLAY = 'Reproducir'
EDIT_MENU = 'Editar datos…'
SHOW_FILE = 'Mostrar archivo'
DROP_EDITS = 'Quitar cambios'
PUT_BACK_MENU = 'Regresar la versión anterior…'

# ----- un video -----
CHOOSE_ONE = 'Elige un video.'
SEVERAL = Plural('{count} video elegido, {size}', '{count} videos elegidos, {size}')
READING = 'Leyendo el archivo…'
NO_DETAILS = 'Aún no tiene datos'
SHOW_SEASON_EPISODE = '{show}, temporada {season}, episodio {episode}'
SHOW_SEASON = '{show}, temporada {season}'
SHOW_EPISODE = '{show}, episodio {episode}'
SEASON_EPISODE = 'Temporada {season}, episodio {episode}'
ONLY_SEASON = 'Temporada {season}'
ONLY_EPISODE = 'Episodio {episode}'
EDIT = 'Editar datos…'
CONVERT = 'Convertir…'
CONVERT_TIP = 'Abre Convertir con este video'
IS_COPY = 'Copia editada, en “{folder}”'
IS_ORIGINAL = 'El original, sin tus cambios'
USE_ORIGINAL = 'Usar el original'
USE_ORIGINAL_TIP = 'Reproduce, envía y edita el original'
USE_COPY = 'Usar la copia editada'
PLAYS = {'phone': 'Se ve en casi cualquier celular', 'tv': 'Se ve en la mayoría de las TV'}
MAY_NOT_PLAY = {'phone': 'Quizá no se vea bien en un celular', 'tv': 'Quizá no se vea bien en una TV'}
WHY_FILE_PHONE = 'No todos los celulares abren archivos {kind}.'
WHY_FILE_TV = 'No todas las TV abren archivos {kind}.'
WHY_NEW_PHONE = '{codec} solo se ve en celulares más nuevos.'
WHY_NEW_TV = '{codec} solo se ve en TV más nuevas.'
WHY_NEWEST_TV = '{codec} solo se ve en las TV más recientes.'
WHY_CODEC_PHONE = 'Casi ningún celular reproduce {codec}.'
WHY_CODEC_TV = 'Casi ninguna TV actual reproduce {codec}.'
WHY_COLOURS = 'Sus colores están guardados con más detalle del que leen casi todos los aparatos.'
WHY_4K = 'Su imagen es más grande que Full HD y necesita una TV 4K.'
WHY_HUGE = 'Su imagen es más grande que 4K.'
WHY_FAST = 'Tiene más de 60 cuadros por segundo.'
WHY_HDR = 'Tiene colores HDR: en una pantalla sin HDR se ven pálidos.'
WHY_SOUND_PHONE = 'Quizá no se oiga: casi ningún celular reproduce {codec}.'
WHY_SOUND_TV = 'Quizá no se oiga: muchas TV no reproducen {codec}.'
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
CHOOSE_PICTURE_TITLE = 'Elegir una portada'
CHOOSE_PICTURE_TIP = 'También puedes arrastrar una imagen a la portada'
PASTE = 'Pegar'
PASTE_TIP = 'La imagen que copiaste'
NOTHING_COPIED = 'No hay ninguna imagen copiada.'
READING_PICTURE = 'Leyendo la imagen…'
PICTURES = 'Imágenes'
TAKE_OUT = 'Quitar'
NO_COVER_YET = 'Sin portada'
COVERS_REPLACED = 'El archivo trae {count} portadas. La nueva reemplaza todas.'
COVERS_OUT = 'El archivo trae {count} portadas. Se quitan todas.'
CANCEL = 'Cancelar'
CANCEL_TIP = 'Quita estos cambios. Deshacer los regresa.'
SAVE_COPY = 'Guardar copia'
SAVE_COPY_TIP = 'El original se queda como está.'
UPDATE_COPY = 'Actualizar copia'
UPDATE_COPY_TIP = 'Solo cambia tu copia editada. El original se queda como está.'
KEEP_FOLDERS = 'Con carpetas'
KEEP_FOLDERS_TIP = 'Las copias nuevas van a carpetas con los nombres de las de los videos.'
SAVE_ORIGINAL = 'En el original…'
SAVE_ORIGINAL_TIP = 'Cambia el archivo mismo. La versión anterior se conserva.'
ORIGINAL_FIRST = 'Esta es la copia editada. Primero elige “Usar el original”.'
CHANGE_FIRST = 'Primero cambia algo'
BUSY = 'Se está guardando otro video.'
DIFFERENT = 'Varía'
SEVERAL_NOTE = Plural('Se aplica a {count} video.', 'Se aplica a los {count} videos.')
LEFT_OUT = Plural('{count} más no está o es ilegible.', '{count} más no están o son ilegibles.')
ONE_AT_A_TIME = 'Un video a la vez'
SAVE_COPIES = Plural('Guardar {count} copia', 'Guardar {count} copias')
SAVE_COPIES_TIP = 'Los originales se quedan como están.'
SAVE_ORIGINALS = 'En los originales…'
SAVE_ORIGINALS_TIP = 'Cambia los archivos mismos. Las versiones anteriores se conservan.'
BEFORE_FIELD = 'La misma casilla, video anterior'
NEXT_FIELD = 'La misma casilla, video siguiente'

# ----- guardar -----
CONFIRM_TITLE = 'Guardar en el original'
CONFIRM = ('¿Cambiar “{name}” directamente?\n\nSolo se cambia si la imagen y el sonido quedan exactamente iguales. La versión anterior va a la {bin} y '
           'puedes regresarla aquí.')
CONFIRM_SEVERAL_TITLE = 'Guardar en los originales'
CONFIRM_SEVERAL = Plural(
    '¿Cambiar {count} archivo directamente?\n\nSolo se cambia si la imagen y el sonido quedan exactamente iguales. La versión anterior va a la '
    '{bin} y puedes regresarla aquí.',
    '¿Cambiar {count} archivos directamente?\n\nCada uno solo se cambia si la imagen y el sonido quedan exactamente iguales. Las versiones '
    'anteriores van a la {bin} y puedes regresar cada una aquí.')
CONFIRM_SEVERAL_YES = 'Cambiar los archivos'
BINS = {'windows': 'Papelera de reciclaje', 'mac': 'Papelera'}
CONFIRM_YES = 'Cambiar el archivo'
OTHER_NAME = 'Este archivo tiene otro nombre en su unidad. Con ese nombre queda la versión anterior.'
STOP = 'Detener'
STOPPING = 'Deteniendo…'
JOB_COPY = 'Guardar una copia con datos'
JOB_ORIGINAL = 'Guardar los datos en el original'
JOB_COPIES = 'Guardar copias con datos'
JOB_ORIGINALS = 'Guardar los datos en los originales'
JOB_BACK = 'Regresar la versión anterior'
JOB_RENAME = 'Renombrar archivos'
JOB_LIST = 'Guardar la lista'
JOB_LOOK = 'Revisar la biblioteca'
WORKING = {'copy': 'Guardando una copia', 'original': 'Guardando en el original', 'back': 'Regresando la versión anterior'}
WORKING_NOTE = {'copy': 'Se comprueba antes de conservarla.', 'original': 'El archivo solo cambia cuando la versión nueva está comprobada.',
                'back': 'El archivo solo cambia cuando la versión anterior está lista.'}
LINE = {'copy': 'Guardando una copia de {name}: {percent}%', 'original': 'Guardando en {name}: {percent}%',
        'back': 'Regresando {name}: {percent}%'}
SEVERAL_WORKING = {'copy': 'Guardando copias', 'original': 'Guardando en los originales', 'rename': 'Renombrando archivos'}
SEVERAL_WORKING_NOTE = {'copy': 'Cada una se comprueba antes de conservarla.',
                        'original': 'Cada archivo solo cambia cuando su versión nueva está comprobada.', 'rename': 'Solo archivos que hizo esta app.'}
SEVERAL_AT = '{number} de {count}: {name}'
SEVERAL_LINE = {'copy': 'Guardando copias, {number} de {count}: {percent}%',
                'original': 'Guardando en los originales, {number} de {count}: {percent}%',
                'rename': 'Renombrando archivos, {number} de {count}: {percent}%'}
LINE_READING = 'Leyendo {done} de {count} videos'
DONE = {'copy': 'Copia guardada', 'updated': 'Copia actualizada', 'original': 'Guardado en el original', 'back': 'La versión anterior está de vuelta'}
DONE_NOTE = {'copy': '{name}', 'rebuilt': '{name}. Se armó de nuevo; la imagen y el sonido son iguales.',
             'bin': 'La versión anterior está en la {bin}.', 'kept': 'La versión anterior está en “{folder}”, en tu carpeta de salida.',
             'back': 'La versión con tus cambios está en la {bin}.'}
FAILED = {'copy': 'No se guardó ninguna copia', 'original': 'El original no cambió', 'back': 'No se regresó la versión anterior',
          'rename': 'No se renombró ningún archivo'}
SEVERAL_DONE = {'copy': Plural('{count} copia guardada', '{count} copias guardadas'),
                'original': Plural('{count} original cambiado', '{count} originales cambiados'),
                'rename': Plural('{count} archivo renombrado', '{count} archivos renombrados')}
SEVERAL_SOME = {'copy': '{done} de {count} copias guardadas', 'original': '{done} de {count} originales cambiados',
                'rename': '{done} de {count} archivos renombrados'}
SEVERAL_STOPPED = {'copy': 'Se detuvo. {done} de {count} copias guardadas.', 'original': 'Se detuvo. {done} de {count} originales cambiados.',
                   'rename': 'Se detuvo. {done} de {count} archivos renombrados.'}
SEVERAL_SAME = Plural('{count} ya tenía estos datos.', '{count} ya tenían estos datos.')
SEVERAL_NOT = {'copy': 'Sin guardar:', 'original': 'Sin guardar:', 'rename': 'Para revisar:'}
SEVERAL_FAILED = '{name}: {reason}'
SEVERAL_BIN = 'Las versiones anteriores están en la {bin}.'
SEVERAL_KEPT = 'Hay versiones anteriores en “{folder}”, en tu carpeta de salida.'
SEVERAL_OTHER_NAMES = Plural(
    '{count} archivo tiene además otro nombre en su unidad. Con ese nombre queda la versión anterior.',
    '{count} archivos tienen además otro nombre en su unidad. Con ese nombre queda la versión anterior.')
STOPPED = {'copy': 'Se detuvo. No se guardó ninguna copia.', 'original': 'Se detuvo. El original no cambió.',
           'back': 'Se detuvo. No cambió nada.', 'rename': 'Se detuvo. No se renombró ningún archivo.'}
OTHER_FILE = '“{name}” no es igual que cuando escribiste esto. Revísalo y vuelve a guardar.'
HAS_COPY = '“{name}” ya tiene una copia editada. Revísala y vuelve a guardar.'
COPY_AWAY = 'La copia editada de “{name}” está en una unidad que no está disponible. Guarda otra vez para partir del original.'
TWO_LINES = 'Dos líneas de la lista son este archivo, con cambios distintos. Guarda otra vez para usar estos.'
CHANGED_HERE = 'Cambiaste este archivo aquí el {date}.'
PUT_BACK = 'Regresar la versión anterior…'
PUT_BACK_TITLE = 'Regresar la versión anterior'
PUT_BACK_CONFIRM = '¿Regresar la versión anterior de “{name}”?\n\nLa versión que está ahora va a la {bin}.'
PUT_BACK_YES = 'Regresarla'
CLOSE_TITLE = 'Datos sin guardar'
CLOSE_QUESTION = Plural('Los cambios de {count} video no están guardados. ¿Cerrar de todos modos?',
                        'Los cambios de {count} videos no están guardados. ¿Cerrar de todos modos?')
CLOSE_YES = 'Cerrar sin guardar'
CLOSE_NO = 'Seguir trabajando'

# ----- enviar y quitar con cambios sin guardar -----
UNSAVED_TITLE = 'Cambios sin guardar'
SEND_QUESTION = Plural('Los cambios de {count} video no están guardados.', 'Los cambios de {count} videos no están guardados.')
SEND_SAVE = 'Guardar y enviar'
SEND_AS_IS = 'Enviar lo ya guardado'
SEND_WRONG = 'No se envió: “{name}” tiene un cambio que no se puede guardar. {reason}'
SEND_NOT = 'No se envió: no se pudieron guardar todos los cambios.'
REMOVE_QUESTION = Plural('Los cambios de {count} video en “{name}” no están guardados. ¿Quitarla de la lista y perderlos?',
                         'Los cambios de {count} videos en “{name}” no están guardados. ¿Quitarla de la lista y perderlos?')
REMOVE_YES = 'Quitar y perder los cambios'

# ----- las ventanas de nombres -----
BEFORE = 'Ahora'
AFTER = 'Nuevo'
FILE = 'Archivo'
CHANGES_LIST = 'Lo que cambia'
LOOKING_AT = 'Leyendo…'
NOTHING_TO_CHANGE = 'Nada que cambiar'
TICK_ALL = 'Todos'
TICK_NONE = 'Ninguno'
APPLY = Plural('Cambiar {count} video', 'Cambiar {count} videos')
APPLY_NONE = 'Cambiar'
NOT_SAVED_NOTE = 'Quedan como cambios sin guardar. Ningún archivo cambia hasta que guardes.'
FIELD_IS = '{field}: {value}'
SEASON_AND_EPISODE = 'S{season:0>2}E{episode:0>2}'
EMPTY = 'vacío'
TIDY_TITLE = 'Ordenar nombres'
TIDY_CLEAN = 'Limpiar títulos'
TIDY_CLEAN_TIP = 'Quita “1080p”, “WEB-DL”, “(Video oficial)” y cosas así'
TIDY_FILL = 'Completar con el nombre del archivo'
TIDY_FILL_TIP = 'Solo donde falta un dato'
FIND = 'Buscar'
REPLACE = 'Reemplazar con'
WHERE = 'Dónde'
WHERE_NAMES = {'both': 'Título y serie', 'title': 'Título', 'show': 'Serie'}
GUESS = 'Es una suposición: revísala primero'
NUMBER_TITLE = 'Numerar episodios'
NUMBER_FROM = 'Primer número'
NUMBER_NOTE = 'En el orden de la lista.'
NUMBER_LEFT_OUT = Plural('{count} archivo no tiene lugar para un episodio.', '{count} archivos no tienen lugar para un episodio.')
RENAME_TITLE = 'Renombrar archivos'
RENAME_HOW = 'Nombre'
RENAME_PATTERNS = {'episode': 'Serie - S01E02 - Título', 'film': 'Título (Año)', 'title': 'Título'}
RENAME_NOTE = 'Solo archivos que hizo esta app. Los tuyos conservan su nombre.'
RENAME_APPLY = Plural('Renombrar {count} archivo', 'Renombrar {count} archivos')
RENAME_NONE = 'Renombrar'
STAYS_ORIGINAL = 'Es tu archivo: conserva su nombre'
STAYS_BACKUP = 'Es una copia de seguridad: conserva su nombre'
STAYS_CHANGED = 'Lo cambió otro programa: conserva su nombre'
STAYS_GONE = 'Ya no está ahí'
STAYS_UNSAVED = 'Primero guarda sus cambios'
STAYS_MISSING = 'Falta: {fields}'
STAYS_NAMED = 'Ya se llama así'
STAYS_TWICE = 'Ya está arriba en la lista'
STAYS_IN_USE = 'Abierto en otro programa: ciérralo ahí e inténtalo de nuevo'
STAYS_BOTH = 'Abierto en otro programa, así que el nombre anterior también sigue ahí'

# ----- la lista como archivo -----
CSV_NAME = 'Lista de la biblioteca.csv'
CSV_SAVED = 'Se guardó “{name}” en la carpeta Library.'
CSV_COLUMNS = {'title': 'Título', 'show': 'Serie', 'season': 'Temporada', 'episode': 'Episodio', 'year': 'Año', 'length': 'Duración',
               'picture': 'Tamaño de imagen', 'codec': 'Tipo de video', 'size': 'Tamaño en bytes', 'added': 'Agregado', 'state': 'Estado',
               'file': 'Nombre del archivo', 'folder': 'Carpeta'}
