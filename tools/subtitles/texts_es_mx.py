"""Textos de Subtítulos en español de México. Los nombres y las palabras entre llaves son los de ``texts.py``."""
from core.language import Plural

TITLE = 'Subtítulos'
DESCRIPTION = 'Agrega, escribe solos o guarda subtítulos'
EXPLORER = 'Agregar subtítulos con Video Multitool'

DROP_HERE = 'Arrastra aquí un video'
DROP_MORE = 'Agrega también su archivo SRT, VTT o ASS, o que la app los escriba.'
CHOOSE_FILE = 'Elegir archivos…'
CHOOSE_TITLE = 'Elegir un video y sus subtítulos'
CHOOSE_WORDS_TITLE = 'Elegir archivos de subtítulos'
ALL_KINDS = 'Videos y subtítulos'
SUBTITLE_FILES = 'Subtítulos'
ALL_FILES = 'Todos los archivos'
OPENING = 'Abriendo…'
VIDEO_FIRST = 'Agrega primero el video y luego sus subtítulos.'
SOUND_ONLY = '{name} solo tiene sonido.'
ONE_AT_A_TIME = 'Un video a la vez: se abrió el primero.'
NOTHING_FOUND = 'No agregaste ningún video ni archivo de subtítulos.'

ADD_FILE = 'Agregar archivo…'
OPEN_ANOTHER = 'Abrir otro…'
IN_VIDEO = 'En el video'
FROM_FILE = 'Archivo'
TRACK = 'Pista {number}'
NO_TRACKS = 'Sin subtítulos: agrega un archivo o escríbelos.'
FOUND_BESIDE = Plural('Se agregó {name}, que está junto al video.', 'Se agregaron {count} archivos de subtítulos que están junto al video.')
READING_TRACK = 'Leyendo subtítulos…'
PICTURES_ONLY = 'Imágenes, sin texto'
MADE_OF_PICTURES = 'Estos subtítulos son imágenes, no texto (Blu-ray, DVD, TV): no se pueden usar.'
LINES = Plural('{count} línea', '{count} líneas')
TAKE_OFF = 'Quitar de la lista'
LEFT_OUT = Plural('Se dejó fuera {count} parte ilegible.', 'Se dejaron fuera {count} partes ilegibles.')
READ_AS = 'Letras del archivo'
GUESSED = 'Letras adivinadas. Si se ven mal, elige otras.'

HOW = 'Qué hacer'
HOWS = {'put': 'Opcionales', 'burn': 'Siempre visibles', 'take': 'En un archivo'}
HOW_NOTES = {'put': 'Se activan o desactivan en el reproductor. Imagen y sonido igual.',
             'burn': 'Quedan en la imagen, se ven en todos lados. Convierte el video; tarda.',
             'take': 'Guarda solo un archivo de subtítulos.'}
LANGUAGE = 'Idioma'
NOT_STATED = 'Idioma sin indicar'
LANGUAGES = {'en': 'Inglés', 'es': 'Español', 'pt': 'Portugués', 'fr': 'Francés', 'de': 'Alemán', 'it': 'Italiano', 'nl': 'Neerlandés',
             'pl': 'Polaco', 'sv': 'Sueco', 'el': 'Griego', 'tr': 'Turco', 'ru': 'Ruso', 'uk': 'Ucraniano', 'ar': 'Árabe',
             'he': 'Hebreo', 'hi': 'Hindi (India)', 'th': 'Tailandés', 'ja': 'Japonés', 'zh': 'Chino', 'ko': 'Coreano'}
LOOK = 'Aspecto'
LOOKS = {'outline': 'Blanco, borde negro', 'box': 'Blanco en recuadro'}
LOOK_OWN = 'Como en el archivo'
SIZE = 'Tamaño'
SIZES = {'small': 'Chico', 'medium': 'Mediano', 'large': 'Grande'}
PLACE = 'Lugar'
PLACES = {'bottom': 'Abajo', 'top': 'Arriba'}
KIND = 'Tipo de archivo'
KINDS = {'srt': 'SRT, para todos', 'vtt': 'VTT, para sitios web', 'ass': 'ASS, con su aspecto'}
ENCODINGS = {'utf-8': 'Todos los idiomas', 'cp1252': 'Occidental', 'cp1250': 'Europa Central', 'cp1251': 'Cirílico', 'cp1253': 'Griego',
             'cp1254': 'Turco', 'cp1255': 'Hebreo', 'cp1256': 'Árabe', 'cp874': 'Tailandés', 'cp932': 'Japonés',
             'gb18030': 'Chino simplificado', 'big5': 'Chino tradicional', 'cp949': 'Coreano'}
OTHER_ENCODING = 'Todos los idiomas (UTF-16)'
HDR_NOTE = 'Los colores HDR pasan a normales.'

DO = {'put': 'Agregar subtítulos', 'burn': 'Agregar subtítulos', 'take': 'Guardar archivo'}
SAVE = 'Guardar'
STOP = 'Detener'
STOPPING = 'Deteniendo…'
OPEN_FIRST = 'Primero abre un video'
PICK_FIRST = 'Primero elige subtítulos de texto'
STATUS = {'put': 'Agregando los subtítulos…', 'burn': 'Agregando los subtítulos a la '
                                                      'imagen…', 'take': 'Guardando los subtítulos…'}
DONE = 'Guardado como {name}.'
STOPPED = 'Se detuvo. No se guardó nada.'
JOB = {'put': 'Agregar subtítulos', 'burn': 'Agregar subtítulos a la imagen', 'take': 'Guardar subtítulos en un archivo'}
PUT_NAME = '{name} con subtítulos'
BURNED_NAME = '{name} con subtítulos fijos'
SAID = 'Texto'
BEGINS, ENDS = 'Empieza', 'Termina'
STILL = 'Imagen de la línea elegida'
STOPS = 'Termina en {time}'
STOPS_TIP = 'Archivo incompleto (¿descarga cortada?): no hay nada después de {time}.'
PUT_STOPS = 'Video incompleto (¿descarga cortada?): termina en {time}.'

PLAY, PAUSE = 'Reproducir', 'Pausar'
PLAY_LINE = 'Reproducir esta línea'
PLAY_LINE_TIP = 'Reproduce solo la línea elegida'
NOW = 'Momento'
BAR = 'Línea de tiempo'
BAR_HELP = 'Lo claro tiene texto. Haz clic o arrastra para ir ahí.'

EMPTY_TRACK = 'Estos subtítulos no tienen texto.'
VIDEO_CHANGED = 'El video cambió después de abrirlo. Ábrelo otra vez.'
ALL_LATE = 'Todas las líneas empiezan después del final del video: ¿es otro archivo?'
SOME_LATE = Plural('Se dejó fuera {count} línea posterior al final del video.',
                   'Se dejaron fuera {count} líneas posteriores al final del video.')
LOOK_LOST = 'Se quitaron colores y lugares (por el tipo de video). “Siempre visibles” los conserva.'
NO_LETTERS = 'Sin fuente para: {letters}  Elige “Opcionales”: las dibuja el reproductor.'
PUT_DIFFERS = 'No se guardó: el resultado no coincidía con el original.'

# ----- líneas corregidas -----
CORRECT_HERE = 'Texto (doble clic para corregir)'
EDIT_TIP = 'Doble clic o F2. “ / ” = otro renglón; un tiempo es como 1:02.5.'
MOVE = 'Mover'
WHOSE = {'all': 'Todas las líneas', 'on': 'Esta y las que siguen', 'chosen': 'Las elegidas'}
WHOSE_NAME = 'Líneas a mover'
STEPS = {'0.1': '0.1 s', '0.5': '0.5 s', '1': '1 s', '10': '10 s'}
STEP_NAME = 'Cuánto mover'
EARLIER, LATER = 'Antes', 'Después'
ADD_LINE = 'Agregar línea'
ADD_LINE_TIP = 'Línea nueva aquí, o después de la que ves'
NO_TIME = '“{text}” no es un tiempo. Usa 1:02.5.'
TOO_LATE = 'La línea debe empezar antes de que termine el video ({length}).'
ENDS_TOO_EARLY = 'Una línea debe terminar después de empezar.'
OVERLAPS = 'No hay espacio: la línea nueva se encima con otra.'
SPLIT, DELETE, UNDO = 'Dividir', 'Borrar', 'Deshacer'
SPLIT_TIP = 'Hacer dos líneas de la elegida'
DELETE_TIP = 'Borrar las líneas elegidas'
UNDO_TIP = 'Deshacer el último cambio'
CHANGED = 'Cambios sin guardar.'
ASS_CHANGED = 'Con cambios. Se quitaron colores y lugares; “Deshacer” los recupera.'
ALL_DELETED = 'Se borraron todas las líneas.'
LOSE_TITLE = 'Subtítulos corregidos'
LOSE_QUESTION = 'Las correcciones sin guardar se perderán. ¿Seguir?'
LOSE_YES, LOSE_NO = 'Seguir', 'Volver'

# ----- a mano -----
BY_HAND_KEY = 'Escribirlos tú'
BY_HAND_TIP = 'Escribe tus subtítulos o un título'
BY_HAND = 'A mano'
MY_LINES = 'Tus líneas'
TYPE_IT = 'Escribe y presiona Enter. Esc quita la línea.'
WRITE_FIRST = 'Ve a un momento y presiona “Agregar línea”.'

# ----- lo que quedó de un cierre inesperado -----
NOT_SAVED_YET = 'Los subtítulos de {name} no se guardaron la última vez.'
BRING_BACK = 'Recuperar'
BRING_BACK_TIP = 'Abre el video con estas líneas; aún no se guarda nada'
FORGET = 'Descartar'
BROUGHT_BACK = 'Recuperados'

# ----- desde la voz -----
SPEECH = 'Escribir desde la voz…'
SPEECH_TITLE = 'Escribir desde la voz'
SPEECH_ABOUT = 'Escribe lo que se dice, con el programa gratuito Whisper. El video y el sonido no salen de esta computadora.'
SOUND_TRACK = 'Pista de sonido'
EXACT = 'Precisión'
EXACTS = {'small': 'Normal', 'turbo': 'Más exacto, más lento'}
SPOKEN = 'Idioma que se habla'
FIND_OUT = 'Detectar automáticamente'
ONLY_SPEECH = 'Saltar partes sin voz'
ONLY_SPEECH_NOTE = 'Tiempos exactos. Apagado: capta voz baja, pero puede inventar palabras.'
FETCH_NOTE = 'Una sola descarga, {size}, de {hosts}; queda hasta que la quites.'
HERE_NOTE = 'Whisper ya está aquí. No se descarga nada.'
FETCH_AND_WRITE = 'Descargar {size} y escribir'
WRITE_NOW = 'Escribir'
CANCEL = 'Cancelar'
REMOVE = 'Quitar Whisper'
REMOVE_ONE = '{name}, {size}'
REMOVE_ALL = 'Todo, {size}'
REMOVED = 'Se quitó.'
AND = '{first} y {second}'
FROM_SPEECH = 'Desde la voz'
BY_COMPUTER = 'Por computadora, revísalo'
CHECK_IT = 'Tiene errores, sobre todo en nombres. Revísalo antes de usarlo.'
SPEECH_JOB = 'Escribir desde la voz'
FETCHING = 'Descargando Whisper…'
LISTENING = 'Escribiendo lo que se dice…'
NO_SOUND = 'Este video no tiene sonido.'
NOBODY_SPEAKS = 'Parece que nadie habla. Si alguien habla, apaga “Saltar partes sin voz” e inténtalo de nuevo.'
NOT_FETCHED = 'Whisper todavía no está en esta computadora.'
NO_WHISPER = 'Esta copia no trae Whisper: no puede escribir desde la voz.'
SPEECH_FAILED = 'Whisper se detuvo (error {code}). Reintenta; si se repite, quítalo y descárgalo otra vez.'
NO_ROOM = 'Falta espacio libre: Whisper necesita {size} MB.'
WRONG_FILE = 'La descarga llegó dañada o cambiada y se descartó. Inténtalo más tarde.'
REFUSED = 'El sitio de descarga tiene un problema; no se descargó nada. Inténtalo más tarde.'
NOT_REACHED = 'La descarga se cortó; no se guardó nada. Revisa internet e inténtalo de nuevo.'
DOES_NOT_START = 'Whisper no arranca en esta computadora, así que se quitó.'
FETCHING_NOW = 'Whisper se está descargando. Detenlo o espera.'

# ----- la fila en la configuración inicial -----
EXTRA_NAME = 'Subtítulos desde la voz (Whisper)'
EXTRA_ABOUT = 'Escribe lo que se dice en un video. Funciona aquí; tus videos no se envían.'
EXTRA_PUBLISHER = 'OpenAI y los creadores de whisper.cpp'
EXTRA_LATER = 'No instalado. También puedes hacerlo después en Subtítulos.'
