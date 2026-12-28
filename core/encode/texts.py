"""Texts about making videos (``core/encode``). English; the Spanish (Mexico) texts are in ``texts_es_mx.py``."""
from .. import language
from ..language import Plural

# ----- why nothing was made -----
CANNOT_FIT = ('{length} of video does not fit under {wanted} and still look good. At least {smallest} is needed, or a '
              'shorter part.')
DAMAGED_AT = 'Damaged at {time}. Nothing was saved.'
TOO_SHORT = 'The result ended after {made} instead of {wanted}, so it was not saved.'
NO_PICTURE = 'This file has sound but no video.'
NOTHING_BETWEEN = 'There is nothing between the start and the end.'
LENGTH_UNKNOWN = 'The length of this video cannot be read, so it cannot be made to fit under a size.'
DOLBY_VISION_ONLY = ('The colours of this kind of Dolby Vision video cannot be converted: it would come out green and '
                     'purple. Nothing was made.')
NO_HDR_FILTER = 'The video engine on this computer cannot change HDR to normal colours. Install it again in Settings › Programs.'
CHECK_UNREADABLE = 'The finished video could not be read, so it was not saved.'
CHECK_NO_PICTURE = 'The finished file had no picture, so it was not saved.'
CHECK_TOO_BIG = 'The finished video was {made}, more than {wanted}, so it was not saved. Try a slightly bigger size.'
CHECK_SHAPE = 'The finished video had the wrong picture size, so it was not saved.'
CHECK_NO_SOUND = 'The finished video had no sound, so it was not saved.'
CHECK_SOUND = 'The finished video had sound that should not be there, so it was not saved.'
CHECK_TOO_LONG = 'The finished video was longer than it should be, so it was not saved.'
CHECK_DAMAGED = 'The finished video could not be played to the end, so it was not saved.'

CHECK_SOUND_UNREADABLE = 'The finished sound file could not be played to the end, so it was not saved.'
NO_SOUND = 'This video has no sound.'
CANNOT_HOLD = '{format} cannot hold this kind of picture as it is. Choose MKV, or another quality.'
COPY_FAILED = 'This video cannot be kept as it is. Choose another quality, and it is converted.'

# ----- good to know -----
ALREADY_FITS = 'Already under {limit}: copied as it is, with no loss of quality.'
SOUND_COPIED = 'The sound was copied as it is, with no loss of quality.'
ALREADY_PLAYS = 'It already plays on these devices: copied as it is, with no loss of quality.'
ONLY_THE_KIND = 'Only the kind of file changed: picture and sound are as they were.'
ONLY_THE_SOUND = 'The picture was copied with no loss of quality. Only the sound was converted.'
CAME_OUT_BIGGER = 'It came out bigger than the original, which was already very small for its quality.'
FITS_ALREADY = 'It was already under {limit}, but it could not be kept as it is, so it was converted.'
MADE_SMALLER = 'Made smaller to look good at this size: {width} × {height}, {fps} frames per second.'
HDR_TO_NORMAL = 'HDR was changed to normal colours, which play everywhere.'
DOLBY_VISION_LEFT = 'Dolby Vision was left out; the HDR colours were kept.'
GRAPHICS_FAILED = 'The graphics card could not make this video, so the processor did.'
SMALL_DAMAGE_AT = 'The video has a small damaged spot at {time}. The picture or sound may jump there.'
SMALL_DAMAGE = 'The video has a small damaged spot. The picture or sound may jump there.'
SOUND_UNREADABLE = Plural('{count} sound track was left out: it is of a kind that cannot be read here.',
                          '{count} sound tracks were left out: they are of a kind that cannot be read here.')
SUBTITLES_NOT_KEPT = Plural('{count} subtitle track could not be kept.', '{count} subtitle tracks could not be kept.')
SOUND_TRACKS_LEFT = Plural('{count} more sound track was left out.', '{count} more sound tracks were left out.')
SUBTITLES_LEFT = Plural('{count} subtitle track made of pictures was left out. Only MKV can hold it.',
                        '{count} subtitle tracks made of pictures were left out. Only MKV can hold them.')
PLACE_LEFT = 'The place where it was taken was left out.'
COVER_LEFT = 'The cover picture was left out.'
SUBTITLES_CHAPTERS_LEFT = 'Subtitles and chapters were left out: they do not fit a video made of parts.'

# ----- lossless cuts -----
NO_KEYFRAMES = 'This video has no place where a fast cut can start. Use an exact cut instead.'
CUT_DIFFERS = 'The fast cut did not come out identical to the original, so it was not saved. Use an exact cut instead.'

language.register(__name__)
