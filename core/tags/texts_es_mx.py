"""Spanish (Mexico) texts of ``core/tags/texts.py``: same names, same {fields}."""

NO_PLACE = ('Este tipo de archivo no puede guardar datos. Conviértelo a MP4 o MKV para ponerle título, portada y lo demás.')
NOT_THESE = 'Este tipo de archivo no puede guardar: {fields}.'
UNUSUAL = 'Este archivo está armado de una forma poco común, así que sus datos no se pueden cambiar ahí mismo.'
NOT_READ_BACK = 'La app no pudo leer los datos en el archivo nuevo, así que no se conservó.'
COVER_NOT_PICTURE = 'Este archivo no es una imagen que la app pueda leer.'
COVER_TOO_BIG = 'Esa imagen es demasiado grande para una portada ({size}).'
BAD_YEAR = 'El año debe tener cuatro cifras, como 2024.'
BAD_NUMBER = 'La temporada y el episodio deben ser números enteros de 0 a 9999.'
FIELD_NAMES = {'title': 'título', 'year': 'año', 'show': 'serie', 'season': 'temporada', 'episode': 'episodio',
               'cover': 'portada'}

NOT_PROVEN = ('La app no pudo asegurarse de que la imagen y el sonido quedan exactamente igual ({what}), así que no se tocó '
              'el original. Mejor guarda una copia.')
DIFFERS = {'tracks': 'las pistas no son las mismas', 'data': 'la imagen o el sonido guardados no son los mismos',
           'times': 'los tiempos no son los mismos', 'about': 'algo sobre una pista no es lo mismo',
           'chapters': 'los capítulos no son los mismos', 'attachments': 'los archivos adjuntos no son los mismos',
           'details': 'cambió un dato que no editaste', 'build': 'el archivo está armado de una forma poco común',
           'reading': 'el archivo no se puede leer completo'}
COPY_DIFFERS = 'La copia no tenía la misma imagen y el mismo sonido, así que no se conservó.'
COPY_OPEN = '“{name}” está abierto en otro programa. Ciérralo ahí e inténtalo de nuevo.'
NOT_OURS = '“{name}” se cambió con otro programa, así que se queda como está.'

SWITCHED_OFF = 'Esta versión de la app todavía no puede cambiar los originales. Mejor guarda una copia.'
READ_ONLY = '“{name}” o su carpeta es de solo lectura, así que no se cambió. Mejor guarda una copia.'
OPEN_ELSEWHERE = '“{name}” está abierto en otro programa, así que no se cambió. Ciérralo ahí e inténtalo de nuevo.'
NO_ROOM = ('Para cambiar el original se necesitan por un rato unos {needed} GB libres, y ahí hay {free} GB. Libera espacio o '
           'mejor guarda una copia.')
OLD_VERSION_GONE = 'La versión anterior de “{name}” ya no está, así que no se puede regresar.'
CHANGED_SINCE = '“{name}” se volvió a cambiar después de guardarlo, así que no se regresó la versión anterior.'
