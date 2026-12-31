"""Image converter, Spanish (Mexico)."""

TITLE = 'Convertidor de imágenes'
DESCRIPTION = 'Cambia formato, forma o tamaño'
EXPLORER = 'Convertir imágenes con Video Multitool'

# ----- the command line -----
ADD = 'Agregar imágenes…'
CLEAR = 'Vaciar lista'
FORMATS = {'jpg': 'JPG', 'png': 'PNG', 'webp': 'WebP', 'avif': 'AVIF', 'heic': 'HEIC'}
FORMAT_TIPS = {'jpg': 'Se abre en todas partes. Sin transparencia.',
               'png': 'Exacto. Archivos pesados.',
               'webp': 'Archivos ligeros para la web.',
               'avif': 'Muy ligeros. Programas antiguos no lo abren.',
               'heic': 'El de los iPhone. Archivos ligeros.'}
CONVERT_NONE = 'Convertir'
CONVERT_ONE = 'Convertir 1 imagen'
CONVERT_MANY = 'Convertir {count} imágenes'
CONVERTED = 'Ya están convertidas. Cambia una opción para repetir.'
STOP = 'Detener'

# ----- the list -----
COLUMNS = {'name': 'Imagen', 'pixels': 'Tamaño de imagen', 'size': 'Peso', 'result': 'Resultado'}
DROP = 'Arrastra aquí imágenes o carpetas'
CHOOSE_TITLE = 'Elegir imágenes'
PICTURES = 'Imágenes'
ALL_FILES = 'Todos los archivos'
PIXELS = '{width} × {height}'
READING = 'Leyendo…'
WORKING = 'Convirtiendo…'
WAITING = 'En espera'
DONE = '{size}'
DONE_NOTES = '{size}, {notes}'
FAILED = 'Falló'
REMOVE = 'Quitar de la lista'
SHOW_ORIGINAL = 'Ver el original'
CLEARED = 'Lista vaciada. {keys} la recupera.'
LIST_NAME = 'Imágenes por convertir'

# ----- the settings at the side -----
QUALITY = 'Calidad'
LEVELS = {'small': 'Archivo ligero', 'good': 'Buena', 'high': 'Alta'}
EXACT = 'PNG conserva cada píxel.'
SHAPE = 'Forma'
OWN_SHAPE = 'Como están'
SHAPES = {'1:1': '1:1, cuadrada, portadas', '4:3': '4:3, foto clásica', '3:2': '3:2, foto de cámara',
          '16:9': '16:9, pantallas', '21:9': '21:9, cine', '4:5': '4:5, publicaciones',
          '3:4': '3:4, foto vertical', '2:3': '2:3, pósters', '9:16': '9:16, celulares'}
FRAME = 'Marco de lo que se queda'
FRAME_HELP = 'Arrastra o usa las flechas. Lo de afuera se recorta.'
FRAME_DRAG = 'Arrastra para elegir qué se queda'
FRAME_FITS = 'Ya tiene esta forma'
RESIZE = 'Tamaño de imagen'
AS_IS = 'Como están'
LONGEST = 'Lado largo de {side} px'
OTHER_SIDE = 'Otra medida'
SIDE_NAME = 'Lado largo en px'
LIMIT = 'Peso máximo'
NO_LIMIT = 'Sin límite'
OTHER_LIMIT = 'Otro límite'
LIMIT_NAME = 'Peso máximo en KB'
KEPT = 'Datos de la cámara (fecha, lugar) se quedan en los archivos nuevos.'
FLATTEN = 'Las partes transparentes quedan blancas en JPG.'

# ----- notes on a converted picture -----
NOTES = {'cut': 'recortada a {width} × {height}', 'flattened': 'transparencia en blanco', 'first_frame': 'solo el primer cuadro',
         'no_hdr': 'sin el brillo extra para pantallas HDR', 'shrunk': 'quedó de {width} × {height}',
         'hdr_colours': 'hecha para pantallas HDR, por eso sus colores se ven apagados',
         'lower_quality': 'con menos calidad para caber', 'no_details': 'sin los datos de la cámara'}

# ----- what happened -----
ADDED = 'Se agregaron {count} a la lista.'
ADDED_NONE = 'No hay imágenes nuevas.'
ALL_DONE_ONE = '1 imagen convertida.'
ALL_DONE = '{count} imágenes convertidas.'
SOME_FAILED = '{count} convertidas, {failed} no. Haz clic en una para ver por qué.'
STOPPED = 'Se detuvo. {count} convertidas.'

# ----- what went wrong -----
NOT_READABLE = '“{name}” no se pudo leer como imagen.'
TOO_BIG = '“{name}” es demasiado grande para abrirla.'
CANNOT_FIT = '“{name}” no puede pesar tan poco. Sube el límite.'
NOT_WRITTEN = '“{name}” no se pudo guardar en este formato.'
UNEXPECTED = '“{name}” no se pudo convertir.'

# ----- jobs -----
JOB_ADD = 'Leer imágenes'
JOB_CONVERT = 'Convertir imágenes'
STATUS = 'Convirtiendo {number} de {count}.'
