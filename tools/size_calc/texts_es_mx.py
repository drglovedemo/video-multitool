"""Size calculator, Spanish (Mexico)."""

TITLE = 'Calculadora de tamaño'
DESCRIPTION = 'Cuánto video cabe, o cuánto pesa'

MODES = {'fits': 'Cuánto cabe', 'size': 'Cuánto pesa'}

# ----- what is asked -----
LARGEST = 'Peso máximo'
TARGETS = {'free': 'Discord gratis: {size}', 'basic': 'Discord Nitro Basic: {size}', 'nitro': 'Discord Nitro: {size}',
           'boosted_50': 'Discord servidor nivel 2: {size}', 'boosted_100': 'Discord servidor nivel 3: {size}',
           'custom': 'Otro peso'}
TARGET_TIP = 'Límites de Discord al {date}; pueden cambiar.'
CUSTOM_NAME = 'Peso máximo en MB'
LENGTH = 'Duración'
HOURS = 'Horas'
MINUTES = 'Minutos'
SECONDS = 'Segundos'
PICTURE = 'Tamaño de imagen'
FOUR_K = '4K'
RATE = 'Cuadros por segundo'
CODEC = 'Tipo de video'
CODEC_TIPS = {'h264': 'Se reproduce en todo', 'hevc': 'Más ligero; solo aparatos nuevos',
              'av1': 'El más ligero; lento, solo aparatos nuevos'}
SOUND = 'Con sonido'

# ----- what comes out -----
ABOUT_LONG = 'Duración estimada'
ABOUT_BIG = 'Peso estimado'
QUALITIES = {'high': 'Alta', 'good': 'Buena', 'small': 'Archivo ligero'}
MOST = 'Como máximo'
MOST_WORDS = 'Solo con una imagen más chica y menos nítida.'
ROUGH = 'Solo una guía: puede pesar la mitad o el doble.'
UNDER_A_SECOND = 'menos de 1 s'
NOT_ONE_SECOND = 'No cabe ni 1 s. Sube el límite.'
NO_LENGTH = 'Escribe la duración.'
