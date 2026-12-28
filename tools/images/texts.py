"""Texts of the image converter. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are
filled in by the code."""
from core import language

TITLE = 'Image converter'
DESCRIPTION = 'HEIC, WebP, AVIF, JPG and PNG into each other, one or many at a time'

# ----- the command line -----
ADD = 'Add pictures…'
CLEAR = 'Clear list'
FORMATS = {'jpg': 'JPG', 'png': 'PNG', 'webp': 'WebP', 'avif': 'AVIF', 'heic': 'HEIC'}
FORMAT_TIPS = {'jpg': 'Opens everywhere. No see-through parts.',
               'png': 'Keeps every pixel exactly. Large files.',
               'webp': 'Small files for web pages.',
               'avif': 'Very small files. Older programs cannot open it.',
               'heic': 'What iPhones use. Small files.'}
CONVERT_NONE = 'Convert'
CONVERT_ONE = 'Convert 1 picture'
CONVERT_MANY = 'Convert {count} pictures'
CONVERTED = 'Every picture is converted like this. Change a choice to convert them again.'
STOP = 'Stop'

# ----- the list -----
COLUMNS = {'name': 'Picture', 'pixels': 'Picture size', 'size': 'File size', 'result': 'Result'}
DROP = 'Drop pictures or folders here'
CHOOSE_TITLE = 'Choose pictures'
PICTURES = 'Pictures'
ALL_FILES = 'All files'
PIXELS = '{width} × {height}'
READING = 'Reading…'
WORKING = 'Converting…'
WAITING = 'Waiting'
DONE = '{size}'
DONE_NOTES = '{size}, {notes}'
FAILED = 'Failed'
REMOVE = 'Remove from the list'
LIST_NAME = 'Pictures to convert'

# ----- the settings at the side -----
QUALITY = 'Quality'
LEVELS = {'small': 'Small file', 'good': 'Good', 'high': 'High'}
EXACT = 'PNG keeps every pixel exactly.'
RESIZE = 'Picture size'
AS_IS = 'As they are'
LONGEST = 'Longest side {side} px'
OTHER_SIDE = 'Another side length'
SIDE_NAME = 'Longest side in px'
LIMIT = 'Fit under'
NO_LIMIT = 'No limit'
OTHER_LIMIT = 'Another limit'
LIMIT_NAME = 'Fit under, in KB'
KEPT = 'Camera details, such as the date and the place, stay in the new files.'
FLATTEN = 'See-through parts become white in JPG.'

# ----- notes on a converted picture -----
NOTES = {'flattened': 'see-through parts made white', 'first_frame': 'first frame only', 'no_hdr': 'without the extra brightness for HDR screens',
         'hdr_colours': 'made for HDR screens, so its colours look dull', 'shrunk': 'made {width} × {height}',
         'lower_quality': 'quality lowered to fit', 'no_details': 'camera details left out'}

# ----- what happened -----
ADDED = '{count} added to the list.'
ADDED_NONE = 'No new pictures were found in what you chose.'
ALL_DONE_ONE = '1 picture converted.'
ALL_DONE = '{count} pictures converted.'
SOME_FAILED = '{count} converted, {failed} not. Click a picture to see why.'
STOPPED = 'Stopped. {count} converted.'

# ----- what went wrong -----
NOT_READABLE = '“{name}” could not be read as a picture.'
TOO_BIG = '“{name}” is too large to open.'
CANNOT_FIT = '“{name}” cannot be made small enough for this limit. Give a larger one.'
NOT_WRITTEN = '“{name}” could not be saved in this format.'
UNEXPECTED = '“{name}” could not be converted.'

# ----- jobs -----
JOB_ADD = 'Read pictures'
JOB_CONVERT = 'Convert pictures'
STATUS = 'Converting picture {number} of {count}.'

__getattr__ = language.register(__name__)
