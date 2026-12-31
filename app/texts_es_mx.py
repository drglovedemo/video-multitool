"""Spanish (Mexico) texts of ``app/texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

# ----- restarting -----
LANGUAGE_RESTART = 'Reinicia Video Multitool para usar {language}.'
BUTTON_RESTART = 'Reiniciar ahora'
RESTART_TIP = 'Cierra Video Multitool y lo vuelve a abrir.'
RESTART_FAILED = 'Video Multitool no pudo volver a abrirse solo ({reason}). Ábrelo tú de nuevo.'

# ----- the app could not start (app/startfail.py): a system message box, before any window -----
START_FAILED_TITLE = 'Video Multitool no pudo iniciar'
START_FAILED = 'Video Multitool no pudo iniciar.\n\nMotivo: {reason}'
START_FIX_SOURCE = ('Falta instalar algo que necesita. Abre una terminal en la carpeta de la app ({folder}), ejecuta '
                    'esta línea y vuelve a abrir la app:\n\n{command}')
START_FIX_PACKAGED = ('Una parte de la app falta o está dañada (quizá la quitó un antivirus). Descarga la app de '
                      'nuevo y reemplaza su carpeta:\n\n{page}')
START_FIX_OTHER = ('Ábrela una vez más. Si vuelve a fallar, quizá la causa sea uno de tus ajustes: cambia el nombre '
                   'de este archivo y la app iniciará con los ajustes estándar:\n\n{settings}')
START_LOG = 'Los detalles, para mostrárselos a quien te ayude con la app, están en:\n\n{log}'

# ----- the tray menu -----
TRAY_SHOW = 'Mostrar Video Multitool'
TRAY_QUIT = 'Salir'
TRAY_SMALL = 'Ventana pequeña'

# ----- a file the app was replacing when it was stopped (app/lostfiles.py) -----
LOST_TITLE = 'Un archivo no está en su carpeta'
LOST_SUMMARY = Plural('“{name}” no está en su carpeta.', '{count} archivos no están en sus carpetas.')
LOST_WHY = ('Video Multitool se detuvo (una falla, un corte de luz…) mientras ponía una versión modificada en lugar '
            'del original. La app no ha movido nada desde entonces; aquí está cada versión.')
LOST_FILE = ('{name}\n{folder}\n\nVersión anterior, como estaba antes:\n{old}\n\n'
             'Versión nueva, con los cambios y un nombre temporal:\n{new}')
LOST_OLD_IN_BIN = 'Búscala en la Papelera de reciclaje (Papelera en Mac)'
LOST_WHAT_NOW = ('Para recuperar un archivo, ponle a su versión nueva el nombre del archivo, o copia la versión '
                 'anterior a su carpeta. Este mensaje vuelve a salir cada vez que abres la app hasta que el archivo '
                 'esté de nuevo en su carpeta. Si ya lo resolviste de otra forma, borra el archivo con el nombre '
                 'temporal.')
