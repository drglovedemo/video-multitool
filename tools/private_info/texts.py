"""Texts of "Remove private info". English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are
filled in by the code."""
from core import language

TITLE = 'Remove private info'
DESCRIPTION = 'Copies without place, device, dates or names'
EXPLORER = 'Remove private info with Video Multitool'

# ----- the command line -----
CHOOSE = 'Choose files…'
SAVE = 'Save clean copy'
SAVE_MANY = 'Save {count} clean copies'
STOP = 'Stop'
SAVING = 'Saving…'
NOTHING_YET = 'Choose a file first'
NOTHING_TO_REMOVE = 'Nothing to remove'
ALL_SAVED = 'Clean copies already saved'

# ----- the page -----
DROP = 'Drop pictures, videos or audio here'
CHOOSE_TITLE = 'Choose files'
FILES = 'Pictures, videos and sound'
ALL_FILES = 'All files'
READING = 'Reading…'
READING_MANY = 'Reading {number} of {count}…'
FOUND_ONE = '1 private detail found'
FOUND_MANY = '{count} private details found'
FOUND_NONE = 'No private details found'
TELL_MANY = '{telling} of {count} files have private details'
TELL_NONE = 'No private details found in {count} files'
CANNOT_ONE = '1 cannot be cleaned: first in the list.'
CANNOT_MANY = '{count} cannot be cleaned: first in the list.'
COLUMNS = {'what': 'What', 'says': 'What it says', 'file': 'File'}
LIST_NAME = 'Private details'
FOUND_NONE_PARTIAL = 'This file cannot be fully checked'
PARTIAL_NOTE = 'Only what could be read is listed and removed; more may stay in the copy.'
NAME_STAYS = 'The copy keeps the file name: check it before sharing.'

HEIC_STAYS = 'Any HEIC depth or brightness pictures stay in the copy, without place, date or name.'
FILM_STAYS = 'Text hidden in a video’s picture data is not listed and stays in the copy.'
NAMES_STAY = 'Copies keep the file names: check them before sharing.'
PROFILE_STAYS = 'Colour profile “{name}” stays, or colours would change.'
PROFILES_STAY = 'Colour profiles stay, or colours would change. One is “{name}”.'
PARTIAL_MANY = 'Some files cannot be fully checked; something may stay in their copies.'

# ----- one line for each of several files -----
ROW_NOTHING = 'nothing private found'
ROW_PARTIAL = 'cannot be fully checked'
ROW_ONE = '1 thing: {kinds}'
ROW_MANY = '{count} things: {kinds}'
ROW_CANNOT = 'Not cleaned'
ROW_WORKING = 'Saving…'
ROW_SAVED = 'Saved as {name}'

KINDS = {'place': 'Place', 'device': 'Device', 'date': 'Date', 'name': 'Name', 'serial': 'Serial number', 'text': 'Text',
         'program': 'Program used', 'track': 'Extra track', 'picture': 'Extra picture', 'file': 'Attached file',
         'path': 'File path', 'other': 'Other details'}

# ----- what a finding says, where the file gives no words of its own -----
IN_BLOCK = 'in an editing program’s data'
BLOCK_DETAILS = 'camera or editing program data'
BLOCK_PRESS = 'news photo caption and author'
BLOCK_CAMERA = 'camera settings'
BLOCK_UNKNOWN = 'hidden data of unknown use'
PREVIEW_PICTURE = 'small preview that may show cropped-off parts'
EXTRA_PICTURES = 'a hidden second picture or short video'
COVER = 'a cover picture'
DATA_TRACK = 'data track that can hold places and movements'
PLACE_TRACK = 'places in a subtitle track'
CHAPTERS = 'chapter names'
UNREAD_PLAIN = 'data this app cannot read'
UNREAD = 'data this app cannot read ({where})'
END_OF_FILE = 'end of the file'
OUTSIDE_FILE = 'another file’s location on a computer'
APP_DATA = 'program data ({owner})'
TRACK_NAME = 'track name: {name}'
SPOT = '{north}, {east} (where it was made)'
EXACT = 'In the file: {words}'
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November',
          'December')
DAY = '{day} {month} {year}'
DAY_TIME = '{day}, {time}'
WORLD_TIME = '{when} (world time, UTC)'

# ----- the proof -----
SAVED = 'Saved as {name}. Checked: none of this is left, and {same}'
SAVED_PARTIAL = ('Saved as {name}. Checked: nothing that could be read is left, and {same} The file cannot be fully '
                 'checked.')
SAVED_ONE_OF = '1 clean copy saved.'
SAVED_MANY = '{count} clean copies saved.'
PROVEN = 'Checked: these details are gone; picture and sound are identical.'
PROVEN_PARTIAL = 'Checked: what could be read is gone; picture and sound are identical.'
WITH_NOTHING = 'Files with nothing to remove have no copy.'
NOT_CLEANED = 'Not cleaned, details still inside: {names}.'
AND_MORE = '{names} and {count} more'
STOPPED = 'Stopped.'
SAME_PICTURE = 'the picture is identical.'
SAME_STREAMS = 'picture and sound are identical.'
STILL_THERE = 'Nothing saved, could not remove: {what}.'
CHANGED = 'Nothing saved: the copy’s picture or sound would differ.'

# ----- what cannot be done -----
CANNOT_KIND = 'This type cannot be cleaned without changing its picture or sound.'
CANNOT_PICTURE = 'For pictures, first convert to JPG or PNG in Image converter.'
NOT_READABLE = '“{name}” could not be read: damaged, or not a picture, video or sound file.'
NOT_WRITTEN = 'Could not clean “{name}”, so nothing was saved.'

# ----- jobs -----
JOB_SAVE = 'Save clean copy'
JOB_READ = 'Check files'
STATUS_READING = 'Reading details.'
STATUS_SAVING = 'Saving clean copy.'
STATUS_MANY = 'Saving clean copy {number} of {count}.'
FILE_NAME = '{name} (clean)'

__getattr__ = language.register(__name__)
