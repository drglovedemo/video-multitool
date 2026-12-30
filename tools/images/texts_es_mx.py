"""Image converter, Spanish (Mexico)."""

TITLE = 'Convertidor de imágenes'
DESCRIPTION = 'HEIC, WebP, AVIF, JPG y PNG entre sí, o con otra forma, como un cuadrado'

# ----- the command line -----
ADD = 'Agregar imágenes…'
CLEAR = 'Vaciar lista'
FORMATS = {'jpg': 'JPG', 'png': 'PNG', 'webp': 'WebP', 'avif': 'AVIF', 'heic': 'HEIC'}
FORMAT_TIPS = {'jpg': 'Se abre en todas partes. Sin partes transparentes.',
               'png': 'Conserva cada píxel tal cual. Archivos pesados.',
               'webp': 'Archivos ligeros para páginas web.',
               'avif': 'Archivos muy ligeros. Los programas antiguos no lo abren.',
               'heic': 'El que usan los iPhone. Archivos ligeros.'}
CONVERT_NONE = 'Convertir'
CONVERT_ONE = 'Convertir 1 imagen'
CONVERT_MANY = 'Convertir {count} imágenes'
CONVERTED = 'Todas las imágenes ya están convertidas así. Cambia una opción para convertirlas otra vez.'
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
LIST_NAME = 'Imágenes por convertir'

# ----- the settings at the side -----
QUALITY = 'Calidad'
LEVELS = {'small': 'Archivo ligero', 'good': 'Buena', 'high': 'Alta'}
EXACT = 'PNG conserva cada píxel tal cual.'
SHAPE = 'Forma'
OWN_SHAPE = 'Como están'
SHAPES = {'1:1': '1:1, cuadrada, portadas', '4:3': '4:3, ancha, foto clásica', '3:2': '3:2, ancha, foto de cámara',
          '16:9': '16:9, ancha, pantallas y videos', '21:9': '21:9, muy ancha, cine', '4:5': '4:5, alta, publicaciones',
          '3:4': '3:4, alta, foto clásica', '2:3': '2:3, alta, pósters', '9:16': '9:16, alta, celulares'}
FRAME = 'Marco de lo que se queda'
FRAME_HELP = 'Arrastra el marco o muévelo con las flechas. Lo que queda fuera se recorta.'
FRAME_DRAG = 'Arrastra el marco para elegir qué se queda'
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
KEPT = 'Los datos de la cámara, como la fecha y el lugar, se quedan en los archivos nuevos.'
FLATTEN = 'Las partes transparentes quedan blancas en JPG.'

# ----- notes on a converted picture -----
NOTES = {'cut': 'recortada a {width} × {height}', 'flattened': 'transparencia en blanco', 'first_frame': 'solo el primer cuadro',
         'no_hdr': 'sin el brillo extra para pantallas HDR', 'shrunk': 'quedó de {width} × {height}',
         'hdr_colours': 'hecha para pantallas HDR, por eso sus colores se ven apagados',
         'lower_quality': 'con menos calidad para caber', 'no_details': 'sin los datos de la cámara'}

# ----- what happened -----
ADDED = 'Se agregaron {count} a la lista.'
ADDED_NONE = 'No se encontraron imágenes nuevas en lo que elegiste.'
ALL_DONE_ONE = '1 imagen convertida.'
ALL_DONE = '{count} imágenes convertidas.'
SOME_FAILED = '{count} convertidas, {failed} no. Haz clic en una imagen para ver por qué.'
STOPPED = 'Se detuvo. {count} convertidas.'

# ----- what went wrong -----
NOT_READABLE = '“{name}” no se pudo leer como imagen.'
TOO_BIG = '“{name}” es demasiado grande para abrirla.'
CANNOT_FIT = '“{name}” no se puede hacer tan ligera como pide este límite. Elige uno mayor.'
NOT_WRITTEN = '“{name}” no se pudo guardar en este formato.'
UNEXPECTED = '“{name}” no se pudo convertir.'

# ----- jobs -----
JOB_ADD = 'Leer imágenes'
JOB_CONVERT = 'Convertir imágenes'
STATUS = 'Convirtiendo la imagen {number} de {count}.'
