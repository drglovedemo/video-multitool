"""Spanish (Mexico) texts of ``texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Códigos QR'
DESCRIPTION = 'Códigos QR para enlaces, texto, Wi-Fi y contactos'

# ----- the command line -----
KINDS = {'link': 'Enlace', 'text': 'Texto', 'wifi': 'Red Wi-Fi', 'contact': 'Contacto'}
KIND_TIPS = {'link': 'Abre una página web', 'text': 'Muestra tus palabras', 'wifi': 'Conecta a tu Wi-Fi',
             'contact': 'Guarda un contacto'}
FORMATS = {'png': 'PNG', 'svg': 'SVG'}
FORMAT_TIPS = {'png': 'Imagen del tamaño que elijas', 'svg': 'Nítido a cualquier tamaño, para imprimir'}
SIZE_NAME = 'Tamaño de imagen'
SIZE_CHOICE = '{size} píxeles'
ANY_SIZE = 'cualquier tamaño'
SAVE = 'Guardar código'
SAVING = 'Guardando…'
NOTHING_YET = 'Llena el formulario'

# ----- the form -----
LINK = 'Enlace'
LINK_HINT = 'ejemplo.com/pagina'
LINK_OPENS = 'Abre {url}'
LINK_MAILS = 'Correo nuevo para {address}'
TEXT = 'Texto'
TEXT_HINT = 'Escribe o pega tu texto'
CHARACTERS = Plural('{count} carácter', '{count} caracteres')
NETWORK = 'Nombre de la red'
PASSWORD = 'Contraseña'
SHOW_PASSWORD = 'Ver'
HIDE_PASSWORD = 'Ocultar'
SECURITY = 'Seguridad'
SECURITIES = {'WPA': 'Normal (WPA)', 'WEP': 'Antigua (WEP)', 'nopass': 'Sin contraseña'}
HIDDEN_NETWORK = 'Red oculta'
KEPT_PRIVATE = 'Lo que escribes no se recuerda ni se registra.'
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
REMOVE_LOGO = 'Quitar logo'
LOGO_TITLE = 'Elegir un logo'
PICTURES = 'Imágenes'
ALL_FILES = 'Todos los archivos'
LOGO_IS = 'Tu logo: {name}'
LOGO_READING = 'Leyendo el logo…'

# ----- the preview and what is said under it -----
PREVIEW_NAME = 'Vista previa del código QR'
EMPTY = 'Aquí aparece tu código'
MAKING = 'Creando el código…'
READS_BACK = 'Comprobado: el código se lee bien.'
SAVED = 'Guardado como {name}.'
LIGHT_ON_DARK = 'Muchos celulares no leen claro sobre oscuro. Invierte los colores.'
WEAK_CONTRAST = 'Colores parecidos: quizá algunos celulares no lo lean.'
DENSE = 'Muy denso: imprímelo grande o acórtalo.'
QUIET_ADVICE = 'Pruébalo en tu celular antes de imprimir.'

# ----- problems: the form is not finished -----
LINK_SPACES = 'Un enlace no lleva espacios. Para palabras, elige Texto.'
LINK_UNFINISHED = 'Termina el enlace, como ejemplo.com.'
WIFI_NEEDS_NAME = 'Escribe el nombre de la red.'
WIFI_NAME_LONG = 'Nombre de la red: máximo 32 caracteres.'
WIFI_WPA_SHORT = 'Contraseña WPA: mínimo 8 caracteres.'
WIFI_WPA_LONG = 'Contraseña WPA: máximo 63 caracteres.'
WIFI_NEEDS_PASSWORD = 'Escribe la contraseña o elige Sin contraseña.'
CONTACT_NEEDS_NAME = 'Escribe un nombre o una empresa.'
CONTACT_EMAIL = 'Termina el correo.'
WEBSITE_SPACES = 'Una dirección web no lleva espacios.'

# ----- problems: the code cannot be made or saved -----
SAME_COLOURS = 'Colores muy parecidos. Oscurece el código o aclara el fondo.'
TOO_MUCH = 'Demasiado largo: caben unos {count} caracteres sencillos.'
TOO_MUCH_LOGO = 'Demasiado largo con logo: caben unos {count}. Acórtalo o quita el logo.'
UNREADABLE = 'No se guardó: el código no se pudo leer. Oscurécelo o aclara el fondo.'
UNREADABLE_LOGO = 'No se guardó: con este logo no se lee. Quítalo, cambia colores o acorta el contenido.'
BAD_LOGO = 'No sirve como logo. Elige un PNG o JPG.'
UNEXPECTED = 'No se pudo crear el código. No se guardó nada.'

# ----- jobs, the bottom bar and file names -----
JOB_SAVE = 'Guardar código QR'
STATUS_SAVING = 'Guardando código QR.'
FILE_NAMES = {'link': 'Código QR, enlace', 'text': 'Código QR, texto', 'wifi': 'Código QR, Wi-Fi',
              'contact': 'Código QR, contacto'}
FILE_NAME_LINK = 'Código QR, {host}'
