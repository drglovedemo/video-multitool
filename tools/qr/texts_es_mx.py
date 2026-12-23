"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Códigos QR'
DESCRIPTION = 'Haz un código QR para un enlace, un texto, una red Wi-Fi o un contacto'

# ----- the command line -----
KINDS = {'link': 'Enlace', 'text': 'Texto', 'wifi': 'Red Wi-Fi', 'contact': 'Contacto'}
KIND_TIPS = {'link': 'Una página web o una dirección', 'text': 'Palabras que el celular muestra al leer el código',
             'wifi': 'El celular entra a tu red con solo mirar el código',
             'contact': 'El celular ofrece guardar un contacto'}
FORMATS = {'png': 'PNG', 'svg': 'SVG'}
FORMAT_TIPS = {'png': 'Una imagen, del tamaño que elijas',
               'svg': 'Un dibujo que se ve nítido a cualquier tamaño, para imprimir'}
SIZE_NAME = 'Tamaño de la imagen'
SIZE_CHOICE = '{size} píxeles'
ANY_SIZE = 'cualquier tamaño'
SAVE = 'Guardar código'
SAVING = 'Guardando…'
NOTHING_YET = 'Primero llena el formulario'

# ----- the form -----
LINK = 'Enlace'
LINK_HINT = 'ejemplo.com/pagina'
LINK_OPENS = 'El código abre {url}'
LINK_MAILS = 'El código empieza un correo para {address}'
TEXT = 'Texto'
TEXT_HINT = 'Lo que quieras que guarde el código'
CHARACTERS = Plural('{count} carácter', '{count} caracteres')
NETWORK = 'Nombre de la red'
PASSWORD = 'Contraseña'
SHOW_PASSWORD = 'Ver'
HIDE_PASSWORD = 'Ocultar'
SECURITY = 'Seguridad'
SECURITIES = {'WPA': 'Normal (WPA)', 'WEP': 'Antigua (WEP)', 'nopass': 'Sin contraseña'}
HIDDEN_NETWORK = 'Red oculta'
KEPT_PRIVATE = 'Lo que escribas aquí no se recuerda ni se anota en ningún registro.'
FIRST_NAME = 'Nombre'
LAST_NAME = 'Apellidos'
PHONE = 'Teléfono'
EMAIL = 'Correo'
COMPANY = 'Empresa'
WEBSITE = 'Sitio web'
ADDRESS = 'Dirección'
NOTE = 'Nota'

# ----- the look -----
CODE_COLOUR = 'Código'
BACKGROUND = 'Fondo'
CHOOSE_CODE_COLOUR = 'Color del código'
CHOOSE_BACKGROUND = 'Color del fondo'
COLOUR_NAME = '{what}: {colour}'
BLACK_WHITE = 'Blanco y negro'
ADD_LOGO = 'Agregar logo…'
REMOVE_LOGO = 'Quitar el logo'
LOGO_TITLE = 'Elige una imagen para el centro'
PICTURES = 'Imágenes'
ALL_FILES = 'Todos los archivos'
LOGO_IS = 'Tu logo: {name}'
LOGO_READING = 'Leyendo el logo…'

# ----- the preview and what is said under it -----
PREVIEW_NAME = 'Vista previa del código QR'
EMPTY = 'Aquí aparece tu código'
MAKING = 'Haciendo el código…'
READS_BACK = 'Leído de vuelta: guarda exactamente lo que escribiste.'
SAVED = 'Guardado como {name}.'
SHOW_FILE = 'Mostrar archivo'
LIGHT_ON_DARK = 'Código claro en fondo oscuro: muchas cámaras de celular no lo leen. Cambia los dos colores entre sí.'
WEAK_CONTRAST = ('Estos colores se parecen: algunas cámaras de celular no leerán el código. Usa un código más '
                 'oscuro o un fondo más claro.')
DENSE = 'Código muy denso: imprímelo grande o acorta lo que guarda.'
QUIET_ADVICE = 'Pruébalo con tu celular antes de imprimir muchos.'

# ----- problems: the form is not finished -----
LINK_SPACES = 'Un enlace no lleva espacios. Para palabras, elige Texto.'
LINK_UNFINISHED = 'Termina el enlace, por ejemplo ejemplo.com/pagina.'
WIFI_NEEDS_NAME = 'Escribe el nombre de la red.'
WIFI_NAME_LONG = 'El nombre de la red es demasiado largo: 32 caracteres como máximo.'
WIFI_WPA_SHORT = 'Una contraseña WPA tiene al menos 8 caracteres.'
WIFI_WPA_LONG = 'Una contraseña WPA tiene 63 caracteres como máximo.'
WIFI_NEEDS_PASSWORD = 'Escribe la contraseña o elige Sin contraseña.'
CONTACT_NEEDS_NAME = 'Escribe un nombre o una empresa.'
CONTACT_EMAIL = 'El correo está incompleto.'
WEBSITE_SPACES = 'Una dirección web no lleva espacios.'

# ----- problems: the code cannot be made or saved -----
SAME_COLOURS = 'Los dos colores se parecen demasiado para leerse. Usa un código más oscuro o un fondo más claro.'
TOO_MUCH = 'Es demasiado para un solo código QR. Acórtalo: caben unos {count} caracteres sencillos.'
TOO_MUCH_LOGO = ('Es demasiado para un código con logo. Caben unos {count} caracteres sencillos: acórtalo o quita '
                 'el logo.')
UNREADABLE = 'El código no se pudo leer de vuelta, así que no se guardó. Usa un código más oscuro y un fondo más claro.'
UNREADABLE_LOGO = ('Con este logo el código no se pudo leer de vuelta, así que no se guardó. Quita el logo, cambia '
                   'los colores o acorta lo que guarda.')
BAD_LOGO = 'Esa imagen no se pudo usar como logo. Elige una imagen PNG o JPEG.'
UNEXPECTED = 'No se pudo hacer el código y no se guardó nada. Intenta de nuevo.'

# ----- jobs, the bottom bar and file names -----
JOB_SAVE = 'Guardar un código QR'
STATUS_SAVING = 'Guardando el código QR.'
FILE_NAMES = {'link': 'Código QR, enlace', 'text': 'Código QR, texto', 'wifi': 'Código QR, Wi-Fi',
              'contact': 'Código QR, contacto'}
FILE_NAME_LINK = 'Código QR, {host}'
