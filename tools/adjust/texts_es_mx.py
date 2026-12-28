"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""

TITLE = 'Ajustar'
DESCRIPTION = 'Recorta el cuadro, gira, voltea o reduce un video, cambia su velocidad o su sonido'

# ----- nothing open -----
DROP_HERE = 'Arrastra aquí un video'
CHOOSE_FILE = 'Elegir archivo…'
CHOOSE_TITLE = 'Elegir un video'
VIDEO_FILES = 'Videos'
ALL_FILES = 'Todos los archivos'
OPENING = 'Abriendo…'
SOUND_ONLY = '{name} no tiene imagen, solo sonido.'
LENGTH_UNKNOWN = 'No se puede leer cuánto dura {name}, así que no se puede ajustar.'
ONE_AT_A_TIME = 'Ajustar trabaja con un video a la vez. Se abrió el primero.'
OTHER_TITLE = '¿Abrir otro video?'
OTHER_QUESTION = 'Los cambios que hiciste todavía no están guardados y se olvidarán.'
OTHER_YES = 'Abrir sin guardar'
OTHER_KEPT = 'Sigue abierto el video que ya estaba.'
CLOSE_TITLE = '¿Cerrar sin guardar los cambios?'
CLOSE_YES = 'Cerrar'
CLOSE_NO = 'Seguir trabajando'

# ----- left -----
RATE = '{rate} cuadros/s'
OPEN_ANOTHER = 'Abrir otro…'
NOW = 'En qué momento va el video'
TO_START = 'Ir al principio'
FRAME_BACK = 'Un cuadro atrás'
PLAY = 'Reproducir'
PAUSE = 'Pausar'
FRAME_ON = 'Un cuadro adelante'
TO_END = 'Ir al final'
SECOND_BACK = 'Un segundo atrás'
SECOND_ON = 'Un segundo adelante'

# ----- the choices -----
TURN = 'Girar'
TURN_TIPS = {0: 'Como está', 90: 'Un cuarto de vuelta a la derecha', 180: 'De cabeza', 270: 'Un cuarto de vuelta a la izquierda'}
MIRROR = 'Espejo'
MIRROR_TIP = 'La izquierda y la derecha cambian de lugar. Para videos tipo selfie en los que las letras salen al revés.'
CROP = 'Encuadre'
CROP_OFF = 'Completo'
CROP_ANY = 'Cualquier forma'
CROP_PLACE = '{width}×{height}, a {x} de la izquierda y {y} de arriba'
CROP_DRAG = 'Arrastra el marco o sus esquinas.'
CROP_HELP = ('Arrastra el marco o sus esquinas sobre la imagen. Las flechas lo mueven; Ctrl y flechas cambian su tamaño.')
SIZE = 'Tamaño'
SIZE_SAME = 'Como está'
SPEED = 'Velocidad'
SPEED_NORMAL = 'Sin cambio'
SOUND = 'Sonido'
SOUNDS = {'keep': 'Como está', 'volume': 'Más fuerte o más bajo', 'level': 'Emparejar el volumen',
          'music': 'Agregar música', 'mute': 'Sin sonido',
          'replace': 'Otro archivo de sonido'}
VOLUME = 'Volumen en porcentaje'
CHOOSE_SOUND = 'Elegir sonido…'
CHOOSE_SOUND_TITLE = 'Elegir el sonido nuevo'
CHOOSE_SONG = 'Elegir canción…'
CHOOSE_SONG_TITLE = 'Elegir la música'
MUSIC = 'Música'
MUSIC_LOUD = 'Qué tan fuerte suena la música'
MUSIC_TIP = 'Qué tan fuerte suena la música. A la mitad queda bastante más baja que el sonido del video.'
LISTENING = 'Midiendo qué tan fuertes son los dos…'
SOUND_FILES = 'Archivos de sonido y video'
NO_SOUND_HERE = 'Este video no tiene sonido.'
LEVEL_NOTE = 'Deja los videos bajos y fuertes con el mismo volumen. Se escucha en el archivo guardado.'
LOUDER_NOTE = 'La vista previa no puede sonar más fuerte que el original.'
NO_SOUND_IN = '{name} no tiene sonido.'
NEW_SOUND_CUT = 'El sonido nuevo dura más que el video, así que su final se queda fuera.'
NEW_SOUND_SHORT = 'El sonido nuevo dura menos que el video, así que el resto queda en silencio.'
TOO_QUIET = 'Una pista en silencio no se puede emparejar, así que quedó como estaba.'

# ----- the result -----
RESULT = 'Resultado: {width}×{height}, {length}'
COPIED = 'Solo cambia el sonido. La imagen se copia con la misma calidad.'
NOTHING_YET = 'Todavía no hay ningún cambio.'
COPIED_TURNED = 'Solo se gira: la imagen se copia con la misma calidad.'
MAKE_ANEW = '¿Reproductor viejo? Mejor convertirlo'
MAKE_ANEW_TIP = ('Algunos reproductores muy viejos muestran acostado un video copiado. Convertido se ve derecho en todos, '
                 'pero tarda más y pierde un poco de calidad.')
COPY_INSTEAD = 'Copiar con la misma calidad'
HDR_STAYS = 'Los colores vivos de HDR se conservan.'
HDR_LOST = 'Los colores vivos de HDR pasan a normales: este tipo de video no los puede conservar aquí.'
CHOOSE_SOUND_FIRST = 'Primero elige el sonido nuevo.'
CHOOSE_SONG_FIRST = 'Primero elige la música.'
SAVE = 'Guardar video'
STOP = 'Detener'
STOPPING = 'Deteniendo…'
SAVED = 'Guardado como {name}.'

# ----- the picture and the strip -----
PICTURE = 'Imagen del resultado'
CROP_FRAME = 'Marco del encuadre'
STRIP = 'El video de principio a fin'
STRIP_HELP = 'Haz clic o arrastra para ir a un momento.'

# ----- jobs and the bottom bar -----
JOB = 'Ajustar un video'
STATUS = 'Ajustando el video.'
