"""Image converter, Spanish (Mexico)."""

TITLE = 'Convertidor de imágenes'
DESCRIPTION = 'HEIC, WebP, AVIF, JPG y PNG entre sí, una o muchas a la vez'

# ----- the command line -----
ADD = 'Agregar imágenes…'
CLEAR = 'Vaciar la lista'
FORMATS = {'jpg': 'JPG', 'png': 'PNG', 'webp': 'WEBP', 'avif': 'AVIF', 'heic': 'HEIC'}
FORMAT_TIPS = {'jpg': 'Se abre en todas partes. Sin partes transparentes.',
               'png': 'Conserva cada píxel tal cual. Archivos pesados.',
               'webp': 'Archivos ligeros para páginas web.',
               'avif': 'Archivos muy ligeros. Los programas antiguos no lo abren.',
               'heic': 'El que usan los iPhone. Archivos ligeros.'}
CONVERT_NONE = 'Convertir'
CONVERT_ONE = 'Convertir 1 imagen'
CONVERT_MANY = 'Convertir {count} imágenes'
STOP = 'Detener'

# ----- the list -----
COLUMNS = {'name': 'Imagen', 'pixels': 'Medidas', 'size': 'Peso', 'result': 'Resultado'}
DROP = 'Arrastra aquí imágenes o carpetas'
CHOOSE_TITLE = 'Elige imágenes'
PICTURES = 'Imágenes'
ALL_FILES = 'Todos los archivos'
PIXELS = '{width} × {height}'
READING = 'Leyendo…'
WORKING = 'Convirtiendo…'
WAITING = 'En espera'
DONE = '{size}'
DONE_NOTES = '{size}, {notes}'
FAILED = 'Sin convertir'
REMOVE = 'Quitar de la lista'
LIST_NAME = 'Imágenes por convertir'

# ----- the settings at the side -----
QUALITY = 'Calidad'
LEVELS = {'small': 'Archivo ligero', 'good': 'Buena', 'high': 'Alta'}
EXACT = 'PNG conserva cada píxel tal cual.'
RESIZE = 'Medidas'
AS_IS = 'Como están'
LONGEST = 'Lado largo de {side} px'
OTHER_SIDE = 'Otra medida'
SIDE_NAME = 'Lado largo en px'
LIMIT = 'Peso máximo'
NO_LIMIT = 'Sin límite'
OTHER_LIMIT = 'Otro límite'
LIMIT_NAME = 'Peso máximo en KB'
KEPT = 'Los datos de la cámara, como la fecha y el lugar, se quedan en los archivos nuevos.'
FLATTEN = 'Las partes transparentes quedan blancas en JPG.'

# ----- notes on a converted picture -----
NOTES = {'flattened': 'transparencia en blanco', 'first_frame': 'solo el primer cuadro', 'shrunk': 'quedó de {width} × {height}',
         'lower_quality': 'con menos calidad para caber', 'no_details': 'sin los datos de la cámara'}

# ----- what happened -----
ADDED = 'Se agregaron {count} a la lista.'
ADDED_NONE = 'No se encontraron imágenes nuevas en lo que elegiste.'
ALL_DONE_ONE = '1 imagen convertida.'
ALL_DONE = '{count} imágenes convertidas.'
SOME_FAILED = '{count} convertidas, {failed} no. Haz clic en una imagen para ver por qué.'
STOPPED = 'Se detuvo. Convertidas: {count}.'
SHOW_FILE = 'Mostrar archivo'

# ----- what went wrong -----
NOT_READABLE = '“{name}” no se pudo leer como imagen.'
TOO_BIG = '“{name}” es demasiado grande para abrirla.'
CANNOT_FIT = '“{name}” no se puede hacer tan ligera como pide este límite. Elige uno mayor.'
NOT_WRITTEN = '“{name}” no se pudo escribir en este formato.'
UNEXPECTED = '“{name}” no se pudo convertir.'

# ----- jobs -----
JOB_ADD = 'Leer imágenes'
JOB_CONVERT = 'Convertir imágenes'
STATUS = 'Convirtiendo la imagen {number} de {count}.'
