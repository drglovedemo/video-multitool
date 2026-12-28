"""Spanish (Mexico) texts for ``core/encode/texts.py``: the same names and {fields}."""
from ..language import Plural

CANNOT_FIT = ('{length} de video no caben en {wanted} con una calidad aceptable. Se necesitan al menos {smallest}, o una parte '
              'más corta.')
DAMAGED_AT = 'Dañado en {time}. No se guardó nada.'
TOO_SHORT = 'El resultado terminó a los {made} en lugar de {wanted}, así que no se guardó.'
NO_PICTURE = 'Este archivo tiene sonido, pero no video.'
NOTHING_BETWEEN = 'No hay nada entre el inicio y el final.'
LENGTH_UNKNOWN = 'No se puede leer la duración de este video, así que no se puede ajustar a un tamaño.'
DOLBY_VISION_ONLY = ('Este es un tipo de video Dolby Vision (perfil 5) cuyos colores no se pueden convertir. No se hizo nada, '
                     'porque saldría verde y morado.')
NO_HDR_FILTER = 'Este ffmpeg no puede cambiar el HDR a colores normales. Instala otro en Configuración › Programas.'
CHECK_UNREADABLE = 'No se pudo volver a leer el video terminado, así que no se guardó.'
CHECK_NO_PICTURE = 'El archivo terminado no tenía imagen, así que no se guardó.'
CHECK_TOO_BIG = 'El video terminado pesó {made}, más de {wanted}, así que no se guardó. Prueba con un tamaño un poco mayor.'
CHECK_SHAPE = 'El video terminado tenía un tamaño de imagen incorrecto, así que no se guardó.'
CHECK_NO_SOUND = 'El video terminado no tenía sonido, así que no se guardó.'
CHECK_SOUND = 'El video terminado tenía un sonido que no debía estar ahí, así que no se guardó.'
CHECK_TOO_LONG = 'El video terminado duró más de lo debido, así que no se guardó.'
CHECK_DAMAGED = 'El video terminado no se pudo reproducir hasta el final, así que no se guardó.'
CHECK_SOUND_UNREADABLE = 'El archivo de sonido terminado no se pudo reproducir hasta el final, así que no se guardó.'
NO_SOUND = 'Este video no tiene sonido.'
CANNOT_HOLD = '{format} no admite este tipo de imagen tal cual. Elige MKV u otra calidad.'
COPY_FAILED = 'Este video no se puede dejar tal cual. Elige otra calidad y se hará de nuevo.'

ALREADY_FITS = 'Ya pesa menos de {limit}: se copió tal cual, sin perder calidad.'
SOUND_COPIED = 'El sonido se copió tal cual, sin perder calidad.'
ALREADY_PLAYS = 'Ya se ve en estos aparatos: se copió tal cual, sin perder calidad.'
ONLY_THE_KIND = 'Solo cambió el tipo de archivo: la imagen y el sonido son los mismos.'
ONLY_THE_SOUND = 'La imagen se copió sin perder calidad. Solo se convirtió el sonido.'
CAME_OUT_BIGGER = 'Quedó más grande que el original, que ya ocupaba muy poco para su calidad.'
FITS_ALREADY = 'Ya pesaba menos de {limit}, pero no se podía dejar tal cual, así que se convirtió.'
MADE_SMALLER = 'Se redujo para que se vea bien con este tamaño: {width} × {height}, {fps} imágenes por segundo.'
HDR_TO_NORMAL = 'El HDR se cambió a colores normales, que se ven bien en todas partes.'
DOLBY_VISION_LEFT = 'Se quitó Dolby Vision; se conservó la imagen HDR normal.'
GRAPHICS_FAILED = 'La tarjeta gráfica no pudo hacer este video, así que lo hizo el procesador.'
SMALL_DAMAGE_AT = 'El video tiene un pequeño daño en {time}. La imagen o el sonido pueden saltar ahí.'
SMALL_DAMAGE = 'El video tiene un pequeño daño. La imagen o el sonido pueden saltar ahí.'
SOUND_UNREADABLE = Plural('Se dejó fuera {count} pista de sonido: es de un tipo que aquí no se puede leer.',
                          'Se dejaron fuera {count} pistas de sonido: son de un tipo que aquí no se puede leer.')
SUBTITLES_NOT_KEPT = Plural('No se pudo conservar {count} pista de subtítulos.',
                            'No se pudieron conservar {count} pistas de subtítulos.')
SOUND_TRACKS_LEFT = Plural('Se dejó fuera {count} pista de sonido más.', 'Se dejaron fuera {count} pistas de sonido más.')
SUBTITLES_LEFT = Plural('Se dejó fuera {count} pista de subtítulos hechos de imágenes. Solo MKV la admite.',
                        'Se dejaron fuera {count} pistas de subtítulos hechos de imágenes. Solo MKV las admite.')
PLACE_LEFT = 'Se quitó el lugar donde se grabó.'
COVER_LEFT = 'Se dejó fuera la imagen de portada.'

NO_KEYFRAMES = 'Este video no tiene ningún punto donde pueda empezar un corte sin pérdida. Usa un corte exacto.'
CUT_DIFFERS = ('El corte sin pérdida no salió idéntico al original, así que no se guardó. Usa un corte exacto.')
