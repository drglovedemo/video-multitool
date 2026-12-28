"""Textos de Subtítulos en español de México. Los nombres y las palabras entre llaves son los de ``texts.py``."""
from core.language import Plural

TITLE = 'Subtítulos'
DESCRIPTION = 'Pon subtítulos en un video, grábalos en la imagen o sácalos'

DROP_HERE = 'Suelta aquí un video'
DROP_MORE = 'También sus subtítulos, si los tienes en un archivo: SRT, VTT o ASS. Si no los tienes, la app puede escribirlos desde la voz.'
CHOOSE_FILE = 'Elegir archivos…'
CHOOSE_TITLE = 'Elige un video y sus subtítulos'
CHOOSE_WORDS_TITLE = 'Elige archivos de subtítulos'
ALL_KINDS = 'Videos y subtítulos'
SUBTITLE_FILES = 'Subtítulos'
ALL_FILES = 'Todos los archivos'
OPENING = 'Abriendo…'
VIDEO_FIRST = 'Agrega primero el video y luego sus subtítulos.'
SOUND_ONLY = '{name} no tiene imagen, solo sonido.'
ONE_AT_A_TIME = 'Subtítulos trabaja con un video a la vez. Se abrió el primero.'
NOTHING_FOUND = 'No hay ningún video ni archivo de subtítulos en lo que agregaste.'

ADD_FILE = 'Agregar subtítulos…'
OPEN_ANOTHER = 'Abrir otro…'
IN_VIDEO = 'En el video'
FROM_FILE = 'Archivo'
TRACK = 'Pista {number}'
NO_TRACKS = 'Este video no trae subtítulos. Agrega un archivo de subtítulos o escríbelos desde la voz.'
READING_TRACK = 'Leyendo los subtítulos…'
PICTURES_ONLY = 'Imágenes, sin texto'
MADE_OF_PICTURES = ('Estos subtítulos son imágenes, no texto (así funcionan en Blu-ray, DVD y TV). No se pueden convertir en texto '
                    'ni usar aquí.')
LINES = Plural('{count} línea', '{count} líneas')
TAKE_OFF = 'Quitar de la lista'
LEFT_OUT = Plural('{count} parte del archivo no se entendió y se dejó fuera.', '{count} partes del archivo no se entendieron y se dejaron fuera.')
READ_AS = 'Letras leídas como'
GUESSED = 'El archivo no dice cómo están guardadas sus letras. Esta es la opción más probable: si se ven mal, elige otra.'

HOW = 'Qué hacer'
HOWS = {'put': 'Poner', 'burn': 'Grabar', 'take': 'Sacar'}
HOW_NOTES = {'put': 'Se activan y desactivan en el reproductor. La imagen y el sonido quedan como están.',
             'burn': 'Siempre visibles, en cualquier teléfono y sitio. El video se convierte, y eso tarda un poco.',
             'take': 'Guarda los subtítulos en un archivo junto a tus otros archivos.'}
LANGUAGE = 'Idioma'
NOT_STATED = 'Sin indicar'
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
ENCODINGS = {'utf-8': 'Moderna (UTF-8)', 'cp1252': 'Occidental', 'cp1250': 'Europa Central', 'cp1251': 'Cirílico', 'cp1253': 'Griego',
             'cp1254': 'Turco', 'cp1255': 'Hebreo', 'cp1256': 'Árabe', 'cp874': 'Tailandés', 'cp932': 'Japonés',
             'gb18030': 'Chino simplificado', 'big5': 'Chino tradicional', 'cp949': 'Coreano'}
OTHER_ENCODING = 'Moderna (UTF-16)'
HDR_NOTE = 'Este video es HDR. Al grabarlos queda con colores normales, que se ven bien en cualquier pantalla.'

DO = {'put': 'Ponerlos', 'burn': 'Grabarlos', 'take': 'Guardar archivo'}
STOP = 'Detener'
STOPPING = 'Deteniendo…'
OPEN_FIRST = 'Primero abre un video'
PICK_FIRST = 'Primero elige subtítulos de texto'
STATUS = {'put': 'Poniendo los subtítulos…', 'burn': 'Grabando los subtítulos…', 'take': 'Guardando los subtítulos…'}
DONE = 'Guardado como {name}'
STOPPED = 'Se detuvo. No se guardó nada.'
SHOW_FILE = 'Ver archivo'
JOB = {'put': 'Poner subtítulos', 'burn': 'Grabar subtítulos', 'take': 'Sacar subtítulos'}
PUT_NAME = '{name} con subtítulos'
BURNED_NAME = '{name} con subtítulos grabados'
WHEN, SAID = 'Tiempo', 'Texto'
STILL = 'La imagen en la línea elegida'

NOT_SUBTITLES = '{name} no se puede leer como subtítulos. Aquí se abren archivos SRT, VTT y ASS.'
EMPTY_FILE = '{name} está vacío.'
EMPTY_TRACK = 'Estos subtítulos no tienen texto.'
VIDEO_CHANGED = 'El video cambió después de abrirlo. Ábrelo otra vez.'
ALL_LATE = 'Todos estos subtítulos empiezan después del final del video. Quizá son de otro.'
SOME_LATE = Plural('{count} línea empieza después del final del video y se dejó fuera.',
                   '{count} líneas empiezan después del final del video y se dejaron fuera.')
LOOK_LOST = 'Este tipo de video solo admite subtítulos sencillos: se dejaron fuera sus colores y lugares. Grábalos para conservar el aspecto.'
NO_LETTERS = ('La app no trae una fuente para estas letras, así que no las puede grabar: {letters}  '
              'Mejor pon los subtítulos: entonces los dibuja el reproductor.')
PUT_DIFFERS = 'El video terminado no coincidió en todo con el original, así que no se guardó.'

# ----- líneas corregidas -----
CORRECT_HERE = 'Texto (haz doble clic en una línea para corregirla)'
EDIT_TIP = 'Haz doble clic en una línea o presiona F2. " / " significa renglón nuevo.'
MOVE = 'Mover'
WHOSE = {'all': 'Todas las líneas', 'on': 'Esta y las que siguen', 'chosen': 'Las elegidas'}
WHOSE_NAME = 'Qué líneas se mueven'
STEPS = {'0.1': '0.1 s', '0.5': '0.5 s', '1': '1 s', '10': '10 s'}
STEP_NAME = 'Cuánto se mueven'
EARLIER, LATER = 'Antes', 'Después'
SPLIT, DELETE, UNDO = 'Dividir', 'Borrar', 'Deshacer'
SPLIT_TIP = 'Hacer dos líneas de la elegida'
DELETE_TIP = 'Borrar las líneas elegidas'
UNDO_TIP = 'Deshacer el último cambio'
CHANGED = 'Con cambios. Nada se guarda hasta que los pongas, los grabes o guardes el archivo.'
ASS_CHANGED = 'Con cambios. Se quitaron los colores y lugares de este archivo; "Deshacer" los recupera.'
ALL_DELETED = 'Se borraron todas las líneas.'
LOSE_TITLE = 'Subtítulos corregidos'
LOSE_QUESTION = 'Los subtítulos corregidos todavía no se guardan. ¿Seguir sin ellos?'
LOSE_YES, LOSE_NO = 'Seguir', 'Volver'

# ----- desde la voz -----
SPEECH = 'Escribir desde la voz…'
SPEECH_TITLE = 'Escribir desde la voz'
SPEECH_ABOUT = ('Escribe lo que se dice en el video, con Whisper. Todo ocurre en esta computadora: ni el video ni el sonido salen de '
                'ella.')
FIRST_TRACK = 'Este video tiene {count} pistas de sonido. Solo se escucha la primera.'
EXACT = 'Qué tan exacto'
EXACTS = {'small': 'Normal', 'turbo': 'Más exacto, más lento'}
SPOKEN = 'Idioma que se habla'
FIND_OUT = 'Averiguarlo'
ONLY_SPEECH = 'Escuchar solo donde alguien habla'
ONLY_SPEECH_NOTE = 'Da tiempos exactos. Desactívalo solo si faltan palabras dichas en voz baja: pueden aparecer palabras que nadie dijo.'
FETCH_NOTE = 'Whisper se descarga una sola vez, {size}, de {hosts}. Se queda hasta que lo quites.'
HERE_NOTE = 'Whisper ya está en esta computadora. No se descarga nada.'
FETCH_AND_WRITE = 'Descargar {size} y escribir'
WRITE_NOW = 'Escribir'
CANCEL = 'Cancelar'
REMOVE = 'Quitar Whisper'
REMOVE_ONE = '{name}, {size}'
REMOVE_ALL = 'Todo, {size}'
REMOVED = 'Se quitó.'
AND = '{first} y {second}'
FROM_SPEECH = 'Desde la voz'
BY_COMPUTER = 'Escrito por la computadora, revísalo'
CHECK_IT = 'Tiene errores, sobre todo en nombres. Léelo antes de usarlo.'
SPEECH_JOB = 'Escribir desde la voz'
FETCHING = 'Descargando Whisper…'
LISTENING = 'Escribiendo lo que se dice…'
NO_SOUND = 'Este video no tiene sonido.'
NOBODY_SPEAKS = 'Parece que nadie habla en este video. Si alguien habla, desactiva "Escuchar solo donde alguien habla" e inténtalo de nuevo.'
NOT_FETCHED = 'Whisper todavía no está en esta computadora.'
NO_WHISPER = 'Esta copia de la app vino sin Whisper, así que no puede escribir desde la voz.'
SPEECH_FAILED = 'Whisper se detuvo antes de terminar (código {code}). Inténtalo de nuevo; si se repite, quita Whisper y descárgalo otra vez.'
NO_ROOM = 'No hay suficiente espacio libre para Whisper: necesita {size} MB.'
WRONG_FILE = 'La descarga llegó dañada o cambiada, así que se descartó. Inténtalo más tarde.'
REFUSED = 'El sitio de descarga tiene un problema en este momento, así que no se descargó nada. Inténtalo en un rato.'
NOT_REACHED = 'La descarga se cortó. Revisa la conexión a internet e inténtalo de nuevo. No se guardó nada.'
DOES_NOT_START = 'Whisper se descargó pero no arranca en esta computadora, así que se quitó.'
FETCHING_NOW = 'Whisper se está descargando en este momento. Detén eso primero o espera a que termine.'

# ----- la fila en la configuración inicial -----
EXTRA_NAME = 'Subtítulos desde la voz (Whisper)'
EXTRA_ABOUT = 'Escribe lo que la gente dice en un video. Funciona en esta computadora: tus videos no se envían a ningún lado.'
EXTRA_PUBLISHER = 'OpenAI y los creadores de whisper.cpp'
EXTRA_LATER = 'No instalado. También puedes conseguirlo después, en la página Subtítulos.'
