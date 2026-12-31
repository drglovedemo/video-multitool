"""Spanish (Mexico) texts of ``app/settings/files/texts.py``."""
from core.language import Plural

OUTPUT_FOLDER = 'Carpeta de salida'
OUTPUT_FOLDER_NOTE = 'Aquí van los archivos nuevos. Tus originales se quedan como están, a menos que elijas otra cosa en una página.'
OUTPUT_FOLDER_WORDS = 'guardar ubicación directorio ruta destino dónde resultados'
BUTTON_OPEN = 'Abrir'
OPEN_NAME = 'Abrir la carpeta de salida'
BUTTON_CHOOSE = 'Elegir…'
CHOOSE_NAME = 'Elegir la carpeta de salida'
CHECKING = 'Revisando…'
OUTPUT_PROBLEM = '{problem} La carpeta de salida sigue siendo {folder}.'
OUTPUT_CHANGED = ('Los archivos nuevos van aquí desde ahora. Los ya creados se quedan donde están, y los trabajos en curso terminan en la '
                  'carpeta anterior.')
LOG_OUTPUT_SET = 'Se cambió la carpeta de salida.'
KEEP_DATE = 'Dar a los archivos nuevos la fecha del original'
KEEP_DATE_NOTE = 'Apagado: llevan la fecha de hoy, como siempre en “Quitar datos privados”.'
KEEP_DATE_WORDS = 'día hora modificado creado ordenar conservar'
CREATED = 'Archivos creados en esta carpeta de salida'
CREATED_WORDS = 'historial lista hechos resultados'
CREATED_COLUMNS = ('Fecha y hora', 'Tipo', 'Archivo (dentro de la carpeta de salida)', 'Origen')
CREATED_TIP = 'Haz doble clic en un archivo para mostrarlo en {manager}.'
CREATED_EMPTY = 'Nada todavía.'
CREATED_NONE = 'Ninguno todavía'
CREATED_COUNT = Plural('{count} archivo', '{count} archivos, los más nuevos primero')
BUTTON_REFRESH = 'Recargar'
REFRESH_NAME = 'Recargar la lista de archivos creados'
NOW_KEEP_DATE = 'fechas originales'
