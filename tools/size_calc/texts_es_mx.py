"""Size calculator, Spanish (Mexico)."""

TITLE = 'Calculadora de tamaño'
DESCRIPTION = 'Cuánto puede durar un video dentro de un tamaño, o cuánto va a pesar'

MODES = {'fits': 'Cuánto cabe', 'size': 'Cuánto pesa'}

# ----- what is asked -----
LARGEST = 'Archivo más grande'
TARGETS = {'free': 'Discord, cuenta gratis: {size}', 'basic': 'Discord, Nitro Basic: {size}', 'nitro': 'Discord, Nitro: {size}',
           'boosted_50': 'Discord, servidor mejorado (nivel 2): {size}',
           'boosted_100': 'Discord, servidor mejorado (nivel 3): {size}', 'custom': 'Otro tamaño'}
TARGET_TIP = 'Límites de Discord al {date}. Pueden cambiar.'
CUSTOM_NAME = 'Tamaño máximo en MB'
LENGTH = 'Duración del video'
HOURS = 'Horas'
MINUTES = 'Minutos'
SECONDS = 'Segundos'
PICTURE = 'Imagen'
RATE = 'Cuadros por segundo'
CODEC = 'Códec'
CODEC_TIPS = {'h264': 'Se reproduce en todas partes', 'hevc': 'Pesa menos con la misma calidad; solo en equipos nuevos',
              'av1': 'El que menos pesa, pero tarda en hacerse; solo en equipos nuevos'}
SOUND = 'Con sonido'

# ----- what comes out -----
ABOUT_LONG = 'Cabe más o menos este tiempo de video'
ABOUT_BIG = 'El archivo pesa más o menos esto'
QUALITIES = {'high': 'Alta', 'good': 'Buena', 'small': 'Archivo ligero'}
MOST = 'Como máximo'
MOST_WORDS = 'Convertir lo logra haciendo la imagen más chica y menos nítida.'
ROUGH = 'Es solo una guía: una imagen tranquila puede pesar la mitad, una con mucho movimiento el doble.'
UNDER_A_SECOND = 'menos de 1 s'
NOT_ONE_SECOND = 'No cabe ni un segundo. Elige un tamaño mayor.'
NO_LENGTH = 'Escribe cuánto dura el video.'
