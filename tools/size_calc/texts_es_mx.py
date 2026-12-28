"""Size calculator, Spanish (Mexico)."""

TITLE = 'Calculadora de tamaño'
DESCRIPTION = 'Cuánto puede durar un video para no pasar de un peso, o cuánto va a pesar'

MODES = {'fits': 'Cuánto cabe', 'size': 'Cuánto pesa'}

# ----- what is asked -----
LARGEST = 'Peso máximo'
TARGETS = {'free': 'Discord, cuenta gratis: {size}', 'basic': 'Discord, Nitro Basic: {size}', 'nitro': 'Discord, Nitro: {size}',
           'boosted_50': 'Discord, servidor mejorado (nivel 2): {size}',
           'boosted_100': 'Discord, servidor mejorado (nivel 3): {size}', 'custom': 'Otro peso'}
TARGET_TIP = 'Límites de Discord al {date}. Pueden cambiar.'
CUSTOM_NAME = 'Peso máximo en MB'
LENGTH = 'Duración del video'
HOURS = 'Horas'
MINUTES = 'Minutos'
SECONDS = 'Segundos'
PICTURE = 'Tamaño de imagen'
FOUR_K = '4K'
RATE = 'Cuadros por segundo'
CODEC = 'Tipo de video'
CODEC_TIPS = {'h264': 'Se reproduce en todas partes', 'hevc': 'Más ligero con la misma calidad; solo en aparatos nuevos',
              'av1': 'El más ligero, pero tarda en hacerse; solo en aparatos nuevos'}
SOUND = 'Con sonido'

# ----- what comes out -----
ABOUT_LONG = 'Cabe más o menos este tiempo de video'
ABOUT_BIG = 'El archivo pesa más o menos esto'
QUALITIES = {'high': 'Alta', 'good': 'Buena', 'small': 'Archivo ligero'}
MOST = 'Como máximo'
MOST_WORDS = 'Convertir lo logra haciendo la imagen más chica y menos nítida.'
ROUGH = 'Es solo una guía: una imagen tranquila puede pesar la mitad, una con mucho movimiento el doble.'
UNDER_A_SECOND = 'menos de 1 s'
NOT_ONE_SECOND = 'No cabe ni un segundo. Elige un peso mayor.'
NO_LENGTH = 'Escribe cuánto dura el video.'
