"""Texts of "Remove private info". English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are
filled in by the code."""
from core import language

TITLE = 'Remove private info'
DESCRIPTION = 'A copy of a picture, video or sound without the place, device, dates and names in it'

# ----- the command line -----
CHOOSE = 'Choose files…'
SAVE = 'Save a clean copy'
SAVE_MANY = 'Save {count} clean copies'
STOP = 'Stop'
SAVING = 'Saving…'
NOTHING_YET = 'Choose a file first'
NOTHING_TO_REMOVE = 'There is nothing to remove'
ALL_SAVED = 'The clean copies are saved'

# ----- the page -----
DROP = 'Drop pictures, videos or sound files here'
CHOOSE_TITLE = 'Choose files'
FILES = 'Pictures, videos and sound'
ALL_FILES = 'All files'
READING = 'Reading the file…'
READING_MANY = 'Reading file {number} of {count}…'
FOUND_ONE = 'This file tells 1 thing about you or your device'
FOUND_MANY = 'This file tells {count} things about you or your device'
FOUND_NONE = 'No private details were found in this file'
TELL_MANY = '{telling} of {count} files tell something about you or your device'
TELL_NONE = 'No private details were found in these {count} files'
CANNOT_ONE = '1 of them cannot be cleaned here. It is first in the list, with the reason.'
CANNOT_MANY = '{count} of them cannot be cleaned here. They are first in the list, with the reason.'
COLUMNS = {'what': 'What', 'says': 'What it says', 'file': 'File'}
LIST_NAME = 'What the file tells'
FOUND_NONE_PARTIAL = 'This file cannot be looked at fully'
PARTIAL_NOTE = 'Only what could be read is listed. A copy leaves that out, but something else may stay in it.'
NAME_STAYS = 'The copy keeps the file’s name. If the name itself says something, rename it before you share it.'

HEIC_STAYS = ('If a phone photo (HEIC) has extra pictures for depth or brightness, they stay in the copy, without place, date '
              'or name.')
FILM_STAYS = ('Words that a camera or a program hid inside the picture data of a video are not listed here, and they stay in the '
              'copy.')
NAMES_STAY = 'The copies keep the files’ names. If a name itself says something, rename the file before you share it.'
PROFILE_STAYS = 'The colour profile stays, or the colours would change. It is called “{name}”.'
PROFILES_STAY = 'Colour profiles stay, or the colours would change. One is called “{name}”.'
PARTIAL_MANY = 'Some of these files cannot be looked at fully. A copy leaves out what could be read, but something else may stay in it.'

# ----- one line for each of several files -----
ROW_NOTHING = 'nothing private found'
ROW_PARTIAL = 'cannot be looked at fully'
ROW_ONE = '1 thing: {kinds}'
ROW_MANY = '{count} things: {kinds}'
ROW_CANNOT = 'Not cleaned'
ROW_WORKING = 'Saving a clean copy…'
ROW_SAVED = 'Clean copy saved as {name}'

KINDS = {'place': 'Place', 'device': 'Device', 'date': 'Date', 'name': 'Name', 'serial': 'Serial number', 'text': 'Text',
         'program': 'Program used', 'track': 'Extra track', 'picture': 'Extra picture', 'file': 'Attached file',
         'path': 'File path', 'other': 'Other details'}

# ----- what a finding says, where the file gives no words of its own -----
IN_BLOCK = 'in the extra details of an editing program'
BLOCK_DETAILS = 'extra details from a camera or an editing program'
BLOCK_PRESS = 'caption and author, as news photos have them'
BLOCK_CAMERA = 'camera settings'
BLOCK_UNKNOWN = 'a hidden block of unknown use'
PREVIEW_PICTURE = 'a small preview of the picture, which may show what was cut off'
EXTRA_PICTURES = ('a second picture or a short video hidden behind this one, such as for blurring the background or for '
                  'brighter colours')
COVER = 'a cover picture'
DATA_TRACK = 'a data track, which can hold places and movements'
PLACE_TRACK = 'places written into a subtitle track'
CHAPTERS = 'chapter names'
UNREAD_PLAIN = 'data this app cannot read'
UNREAD = 'data this app cannot read ({where})'
END_OF_FILE = 'end of the file'
OUTSIDE_FILE = 'where another file is kept on a computer'
APP_DATA = 'private data of a program ({owner})'
TRACK_NAME = 'name of a track: {name}'
SPOT = '{north}, {east} (where it was made)'
EXACT = 'In the file: {words}'
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November',
          'December')
DAY = '{day} {month} {year}'
DAY_TIME = '{day}, {time}'
WORLD_TIME = '{when} (world time, UTC)'

# ----- the proof -----
SAVED = 'Saved as {name}. The copy was read again: none of this is in it, and {same}'
SAVED_PARTIAL = ('Saved as {name}. The copy was read again: none of what could be read is in it, and {same} '
                 'This file cannot be looked at fully.')
SAVED_ONE_OF = '1 clean copy was saved.'
SAVED_MANY = '{count} clean copies were saved.'
PROVEN = 'Each was read again: none of these details are in it, and picture and sound are exactly the same.'
PROVEN_PARTIAL = 'Each was read again: none of what could be read is in it, and picture and sound are exactly the same.'
WITH_NOTHING = 'Files with nothing to remove have no copy.'
NOT_CLEANED = 'Not cleaned, so still with their details: {names}.'
AND_MORE = '{names} and {count} more'
STOPPED = 'Stopped.'
SAME_PICTURE = 'the picture is exactly the same.'
SAME_STREAMS = 'the picture and sound are exactly the same.'
STILL_THERE = 'This could not be removed, so nothing was saved: {what}.'
CHANGED = 'The copy would not be the same picture or sound, so nothing was saved.'

# ----- what cannot be done -----
CANNOT_KIND = 'This kind of file cannot be cleaned here without changing its picture or sound.'
CANNOT_PICTURE = 'For a picture, convert it to JPG or PNG in Image converter first.'
NOT_READABLE = '“{name}” could not be read. It may be damaged or not be a picture, video or sound file.'
NOT_WRITTEN = 'A clean copy of “{name}” could not be made, so nothing was saved.'

# ----- jobs -----
JOB_SAVE = 'Save a clean copy'
JOB_READ = 'Read what files tell'
STATUS_READING = 'Reading the file’s details.'
STATUS_SAVING = 'Saving a clean copy.'
STATUS_MANY = 'Saving clean copy {number} of {count}.'
FILE_NAME = '{name} (clean)'

__getattr__ = language.register(__name__)
