"""Texts of the image converter. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are
filled in by the code."""
from core import language

TITLE = 'Image converter'
DESCRIPTION = 'Change format, shape or size'
EXPLORER = 'Convert pictures with Video Multitool'

# ----- the command line -----
ADD = 'Add pictures…'
CLEAR = 'Clear list'
FORMATS = {'jpg': 'JPG', 'png': 'PNG', 'webp': 'WebP', 'avif': 'AVIF', 'heic': 'HEIC'}
FORMAT_TIPS = {'jpg': 'Opens everywhere. No transparency.',
               'png': 'Exact. Large files.',
               'webp': 'Small files for the web.',
               'avif': 'Very small. Older programs cannot open it.',
               'heic': 'The iPhone format. Small files.'}
CONVERT_NONE = 'Convert'
CONVERT_ONE = 'Convert 1 picture'
CONVERT_MANY = 'Convert {count} pictures'
CONVERTED = 'Already converted. Change a choice to redo.'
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
SHOW_ORIGINAL = 'Show original'
CLEARED = 'List cleared. {keys} brings it back.'
LIST_NAME = 'Pictures to convert'

# ----- the settings at the side -----
QUALITY = 'Quality'
LEVELS = {'small': 'Small file', 'good': 'Good', 'high': 'High'}
EXACT = 'PNG keeps every pixel.'
SHAPE = 'Shape'
OWN_SHAPE = 'As they are'
SHAPES = {'1:1': '1:1, square, covers', '4:3': '4:3, classic photo', '3:2': '3:2, camera photo',
          '16:9': '16:9, screens', '21:9': '21:9, films', '4:5': '4:5, posts',
          '3:4': '3:4, tall photo', '2:3': '2:3, posters', '9:16': '9:16, phones'}
FRAME = 'Frame of what stays'
FRAME_HELP = 'Drag or use the arrow keys. Outside is cut off.'
FRAME_DRAG = 'Drag to choose what stays'
FRAME_FITS = 'Already this shape'
RESIZE = 'Picture size'
AS_IS = 'As they are'
LONGEST = 'Longest side {side} px'
OTHER_SIDE = 'Another side length'
SIDE_NAME = 'Longest side in px'
LIMIT = 'Fit under'
NO_LIMIT = 'No limit'
OTHER_LIMIT = 'Another limit'
LIMIT_NAME = 'Fit under, in KB'
KEPT = 'Camera details (date, place) stay in the new files.'
FLATTEN = 'See-through parts become white in JPG.'

# ----- notes on a converted picture -----
NOTES = {'cut': 'cut to {width} × {height}', 'flattened': 'see-through parts made white', 'first_frame': 'first frame only',
         'no_hdr': 'without the extra brightness for HDR screens',
         'hdr_colours': 'made for HDR screens, so its colours look dull', 'shrunk': 'made {width} × {height}',
         'lower_quality': 'quality lowered to fit', 'no_details': 'camera details left out'}

# ----- what happened -----
ADDED = '{count} added to the list.'
ADDED_NONE = 'No new pictures found.'
ALL_DONE_ONE = '1 picture converted.'
ALL_DONE = '{count} pictures converted.'
SOME_FAILED = '{count} converted, {failed} not. Click one to see why.'
STOPPED = 'Stopped. {count} converted.'

# ----- what went wrong -----
NOT_READABLE = '“{name}” could not be read as a picture.'
TOO_BIG = '“{name}” is too large to open.'
CANNOT_FIT = '“{name}” cannot get that small. Raise the limit.'
NOT_WRITTEN = '“{name}” could not be saved in this format.'
UNEXPECTED = '“{name}” could not be converted.'

# ----- jobs -----
JOB_ADD = 'Read pictures'
JOB_CONVERT = 'Convert pictures'
STATUS = 'Converting {number} of {count}.'

__getattr__ = language.register(__name__)
