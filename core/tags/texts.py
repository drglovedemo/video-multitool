"""Texts about the details kept inside a video (``core.tags``) and the proof that nothing else changed (``core.proof``).
English; Spanish (Mexico) in ``texts_es_mx.py``."""
from .. import language

# ----- why details cannot be put into a file -----
NO_PLACE = 'This kind of file cannot hold details. Convert it to MP4 or MKV to give it a title, a cover and so on.'
NOT_THESE = 'This kind of file cannot hold: {fields}.'
UNUSUAL = 'This file is built in an unusual way, so its details cannot be changed in place.'
NOT_READ_BACK = 'The app could not read the details in the new file, so it was not kept.'
COVER_NOT_PICTURE = 'This file is no picture the app can read.'
COVER_TOO_BIG = 'That picture is too big for a cover ({size}).'
BAD_YEAR = 'The year has to be four figures, such as 2024.'
BAD_NUMBER = 'Season and episode have to be whole numbers from 0 to 9999.'
FIELD_NAMES = {'title': 'title', 'year': 'year', 'show': 'show', 'season': 'season', 'episode': 'episode', 'cover': 'cover'}

# ----- the proof: what is not the same ({what}), and why the original stays as it is -----
NOT_PROVEN = ('The app could not make sure that picture and sound stay exactly as they are ({what}), so the original was '
              'left alone. Save a copy instead.')
DIFFERS = {'tracks': 'the tracks are not the same', 'data': 'the stored picture or sound is not the same',
           'times': 'the times are not the same', 'about': 'something about a track is not the same',
           'chapters': 'the chapters are not the same', 'attachments': 'the attached files are not the same',
           'details': 'a detail you did not edit changed', 'build': 'the file is built in an unusual way',
           'reading': 'the file cannot be read completely'}
COPY_DIFFERS = 'The copy did not hold the same picture and sound, so it was not kept.'
COPY_OPEN = '“{name}” is open in another program. Close it there and try again.'
NOT_OURS = '“{name}” was changed by another program, so it was left as it is.'

# ----- changing an original, and taking that back -----
SWITCHED_OFF = 'This version of the app cannot change originals yet. Save a copy instead.'
READ_ONLY = '“{name}” or its folder is read-only, so it was not changed. Save a copy instead.'
OPEN_ELSEWHERE = '“{name}” is open in another program, so it was not changed. Close it there and try again.'
NO_ROOM = ('Changing the original needs about {needed} GB of free space for a while, and {free} GB is free there. Free up some '
           'space, or save a copy instead.')
OLD_VERSION_GONE = 'The old version of “{name}” is not there any more, so it cannot be put back.'
CHANGED_SINCE = '“{name}” was changed again after that save, so the old version was not put back.'

language.register(__name__)
