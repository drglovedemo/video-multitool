"""Texts of "Remove private info". English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are
filled in by the code."""
from core import language

TITLE = 'Remove private info'
DESCRIPTION = 'A copy of a picture, video or sound without the place, device, dates and names in it'

# ----- the command line -----
CHOOSE = 'Choose a file…'
SAVE = 'Save a clean copy'
SAVING = 'Saving…'
NOTHING_YET = 'Choose a file first'
NOTHING_TO_REMOVE = 'There is nothing to remove'

# ----- the page -----
DROP = 'Drop a picture, video or sound file here'
CHOOSE_TITLE = 'Choose a file'
FILES = 'Pictures, videos and sound'
ALL_FILES = 'All files'
READING = 'Reading the file…'
FOUND_ONE = 'This file tells 1 thing about you or your device'
FOUND_MANY = 'This file tells {count} things about you or your device'
FOUND_NONE = 'No private details were found in this file'
COLUMNS = {'what': 'What', 'says': 'What it says'}
LIST_NAME = 'What the file tells'
FOUND_NONE_PARTIAL = 'This file cannot be looked at fully'
PARTIAL_NOTE = 'Only what could be read is listed. A copy leaves that out, but something else may stay in it.'
NAME_STAYS = 'The copy keeps the file’s name. If the name itself says something, rename it before you share it.'

KINDS = {'place': 'Place', 'device': 'Device', 'date': 'Date', 'name': 'Name', 'serial': 'Serial number', 'text': 'Text',
         'program': 'Program used', 'track': 'Extra track', 'picture': 'Extra picture', 'file': 'Attached file',
         'path': 'File path', 'other': 'Other details'}

# ----- what a finding says, where the file gives no words of its own -----
IN_BLOCK = 'in a block of extra details'
BLOCK_DETAILS = 'a block of extra details (XMP)'
BLOCK_PRESS = 'a block of caption and author fields (IPTC)'
BLOCK_CAMERA = 'camera settings'
BLOCK_UNKNOWN = 'a hidden block of unknown use'
PREVIEW_PICTURE = 'a small preview of the picture, which may show what was cut off'
EXTRA_PICTURES = 'data stored after the picture, such as depth, extra brightness or a short video'
COVER = 'a cover picture'
DATA_TRACK = 'a data track, which can hold places and movements'
PLACE_TRACK = 'places written into a subtitle track'
CHAPTERS = 'chapter names'
UNREAD = 'data this app cannot read ({where})'
END_OF_FILE = 'end of the file'
OUTSIDE_FILE = 'where another file is kept on a computer'
APP_DATA = 'private data of a program ({owner})'

# ----- the proof -----
SAVED = 'Saved as {name}. The copy was read again: none of this is in it, and {same}'
SAVED_PARTIAL = ('Saved as {name}. The copy was read again: none of what could be read is in it, and {same} '
                 'This file cannot be looked at fully.')
SAME_PICTURE = 'the picture is exactly the same.'
SAME_STREAMS = 'the picture and sound are exactly the same.'
SHOW_FILE = 'Show file'
STILL_THERE = 'This could not be removed, so nothing was saved: {what}.'
CHANGED = 'The copy would not be the same picture or sound, so nothing was saved.'

# ----- what cannot be done -----
CANNOT_KIND = 'This kind of file cannot be cleaned here, because it cannot be done without encoding it again.'
CANNOT_PICTURE = 'For a picture, convert it to JPG or PNG in Image converter first.'
NOT_READABLE = '“{name}” could not be read. It may be damaged or not be a picture, video or sound file.'
NOT_WRITTEN = 'A clean copy of “{name}” could not be made, so nothing was saved.'
NOT_HERE = 'No picture, video or sound file was found in what you chose.'

# ----- jobs -----
JOB_SAVE = 'Save a clean copy'
JOB_READ = 'Read a file’s details'
STATUS_READING = 'Reading the file’s details.'
STATUS_SAVING = 'Saving a clean copy.'
FILE_NAME = '{name} (clean)'

__getattr__ = language.register(__name__)
