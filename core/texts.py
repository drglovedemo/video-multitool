"""Texts of the shared ``core`` parts that people read: file problems (``core.errors``), programs that cannot be found or
started (``core.proc``), the few words of the shared widgets, the Details window, and the notes after files are added or
refused (``core.bus``). English; the Spanish (Mexico) texts are in ``texts_es_mx.py`` (``core.language``). Words in braces
are filled in by the code; ``Plural`` texts pick their form from ``count``.
"""
from . import language
from .language import Plural

# ----- core.errors: expected file problems (FileProblem); {name} is the file it happened to -----
CANCELLED = 'Cancelled'
DISK_FULL = 'The drive is full, so “{name}” could not be written. Free up some space and try again.'
TOO_LARGE = ('“{name}” would be larger than 4 GB, and this drive (FAT32) cannot hold such a file. Choose an output folder on another drive '
             'in Settings.')
ACCESS = ('The app was not allowed to open “{name}”. Check that the file or folder is not protected, or choose another '
          'output folder in Settings.')
IN_USE = '“{name}” is open in another program. Close it there and try again.'
TOO_LONG = ('The name or folder path of “{name}” is too long. Use a shorter file name, or an output folder that lies inside '
            'fewer folders.')
READ_ONLY = 'Nothing can be written to this drive, so “{name}” could not be saved. Choose another output folder in Settings.'
FILE_GONE = ('“{name}” could not be found. If it is on an external or network drive, check that the drive is connected, then '
             'try again.')
CONNECTION_LOST = 'The connection was lost while working with “{name}”. Check the network or the drive and try again.'
DRIVE_ERROR = ('The drive reported an error while working with “{name}”. Check its cable and the drive itself, then try '
               'again.')
BAD_NAME = ('The system does not accept the name “{name}”. It may be too long or have a character that is not allowed there: '
            'rename the file or folder and try again.')
SOURCE_DAMAGED = ('The file is damaged or incomplete, so nothing was made from it. Check that it plays to the end, or get a new '
                  'copy of it.')
NOT_MADE = ('This could not be made. The original was not changed. Try again; if it happens again, try another file or '
            'other choices.')
UNEXPECTED = ('Something went wrong inside the app, so this was not finished. Try again. If it happens again, open Details, '
              'copy everything and send it to whoever helps you with the app.')
UNKNOWN_FILE_PROBLEM = 'Something went wrong with “{name}”: {reason}'
A_FILE = 'a file'                                   # {name} when the system did not say which file
A_TEMPORARY_FILE = 'a temporary file in {folder}'   # {name} for a file in the app's own temporary folder

# ----- core.safety: changing the user's own files ("Save to original", "Convert next to originals"); {name} = the file -----
ORIGINAL_GONE = '“{name}” is no longer there, so nothing was changed.'
ORIGINAL_CHANGED = ('“{name}” was changed by another program after it was loaded, so it was not changed. Load it again '
                    'and try once more.')
ORIGINAL_READ_ONLY = ('“{name}” or its folder is read-only (or locked), so it was not changed. Use the normal Save, which '
                      'makes a copy instead.')
NOT_TRASHED = ('The old version of “{name}” could not be moved to the Recycle Bin (Trash on a Mac), so the file was not '
               'changed. It may be open in another program.')
SWAP_FAILED = '“{name}” could not be replaced, so the old version was put back ({reason}).'
NOT_THE_CHECKED_ONE = 'the new version is not the one that was checked'
COPY_DIFFERS = 'the copy did not match'
OLD_VERSION_AT = ('“{name}” could not be put back. Its old version is safe at {where}.')
TAKEN_MEANWHILE = ('Another program put a new file at “{name}” while it was being replaced, so that file was left alone and '
                   'your edit was not saved there. The old version is safe at {where}.')

# ----- core.proc: finding and starting ffmpeg and ffprobe -----
PATH_GONE = '{name} is not where Settings says: {path}'
NOT_FOUND = 'The video engine (ffmpeg) is missing. Install it in Settings › Advanced.'
CANNOT_START = '{program} is damaged or cannot start on this computer. Install it again in Settings › Advanced.'
CANNOT_START_DETAILS = 'Cannot start {program}: {reason}'     # for the log and the Details window
NOT_A_PROGRAM = 'the file is damaged or is not a program.'
TOO_SLOW = '{program} took longer than {seconds} s and was stopped.'
FAILED = '{program} failed (error {code}): {output}'     # never shown as it is: core.errors.plain_failure

# ----- core.widgets -----
SHORTCUT = 'Shortcut: {keys}'                       # added to a button's tooltip
OPEN = 'Open'                                       # screen readers: a fold-out's state
CLOSED = 'Closed'
OPENS_MENU = 'Opens a menu'                         # screen readers: a button with a menu
STEP_LESS = 'Less'                                  # a number box's minus and plus buttons (core/stepper.py)
STEP_MORE = 'More'
NOT_FOUND_TITLE = 'Not found'                       # a file or folder that was moved or deleted
MISSING_FOLDER = 'The folder “{name}”'
MISSING_FILE = '“{name}”'
MISSING = '{what} was moved or deleted, so it cannot be shown in {manager}.'
FOLDER_STILL_THERE = 'The folder it was in is still there: {folder}'
FOLDER_GONE_TOO = 'The folder it was in is gone too: {folder}'
OPEN_CONTAINING_FOLDER = 'Open containing folder'
EXPLORER = 'Explorer'                               # the file manager's name: Windows (and Linux)
FINDER = 'Finder'                                   # on a Mac

# ----- core.details: the Details window -----
DETAILS = 'Details'                                 # the text box's screen-reader name
COPY_DETAILS = 'Copy details'
COPY_DETAILS_TIP = 'Copy everything shown here, to paste it elsewhere.'
COPIED = 'Copied'
COPIED_NAME = 'Details copied'
CLOSE = 'Close'
DETAILS_KEY = 'Details of the selected row'            # in the list of shortcuts (F1)
DETAILS_MENU = 'Details…'                           # right-click menu entry
JOB_LOG_HEADING = 'What this job wrote to the log:'

# ----- core.columns: the menu of a table's columns -----
RESET_COLUMNS = 'Reset columns'

# ----- core.bus: what a page says after files are handed or dropped to it -----
BUSY = '{tool} is busy. No files were added. Try again when it finishes.'
ADDED = Plural('Added {count} file.', 'Added {count} files.')
ALREADY_IN_LIST = Plural('{count} already in the list.', '{count} already in the list.')
SKIPPED_UNUSABLE = Plural('Skipped {count} that could not be used.', 'Skipped {count} that could not be used.')
ALL_ALREADY = Plural('That file is already in the list.', 'Those files are already in the list.')
NOTHING_USABLE = Plural('Nothing was added: {count} file could not be used (not a video, or unreadable).',
                        'Nothing was added: {count} files could not be used (not videos, or unreadable).')
NOTHING_FOUND = 'Nothing was added: no videos were found there.'
FILES_MISSING = '{names} could not be found (moved or deleted).'
FILES_MISSING_MORE = '{names} and more could not be found (moved or deleted).'

# ----- core.sendto: "Send to ▸" in the lists' right-click menus -----
SEND_TO = 'Send to'
SEND_SENT = Plural('Sent {count} file to {tool}.', 'Sent {count} files to {tool}.')
SEND_NOTHING = 'There is nothing to send.'

# ----- reading media (core/media.py): messages that reach a page -----
MEDIA_NOT_FOUND = '{name} (not found)'
MEDIA_NOT_A_FILE = '{path.name} is no longer where it was. Was it moved, renamed or deleted?'
MEDIA_EMPTY = '{name} is empty (0 bytes).'
MEDIA_NOT_MEDIA = '{name} could not be read: it is damaged, incomplete, or not a video.'
MEDIA_FFPROBE_FAILED = '{name} could not be read. It may be damaged or incomplete, or of a kind this app does not know.'
MEDIA_FFPROBE_UNREADABLE = MEDIA_FFPROBE_FAILED
MEDIA_NO_ROOM = ('There is not enough free space for this: about {needed} GB is needed and {free} GB is free. Free up some space '
                 'or choose another output folder in Settings.')

# ----- jobs (core/jobs.py, shown in Activity and Details) -----
JOB_STATES = {'Queued': 'Waiting', 'Running': 'Running', 'Done': 'Done', 'Failed': 'Failed',
              'Cancelled': 'Cancelled'}             # a job's state is kept in English; these are the shown words
JOB_CANCELLING = 'Cancelling…'
LIST_DAMAGED = ('The list of files the app created ({name} in the output folder) is damaged and could not be backed up, so it was '
                'not changed. Move that file somewhere safe, then try again.')
JOB_WAITING = 'Waiting until “{title}” is finished'     # one video is made at a time
JOB_START_NOW = 'Start now'                         # in Activity's right-click menu: do not wait
JOB_FAILED = 'Failed'

# ----- core.safety: a folder typed for Settings → Output folder that cannot be used -----
FOLDER_EMPTY = 'Type a folder, or use Choose….'
FOLDER_NOT_WHOLE_WINDOWS = 'Type the whole path, starting with a drive letter (such as C:\\).'
FOLDER_NOT_WHOLE_MAC = 'Type the whole path, starting with / (or ~ for your home folder).'
FOLDER_IS_A_FILE = '“{name}” is a file, not a folder.'
FOLDER_BAD_NAME = 'Windows does not allow a folder called “{name}”. Leave out < > : " | ? * or choose another name.'
FOLDER_IN_THE_APP = 'That is inside the app itself, which an update replaces. Choose another folder.'
FOLDER_NO_DRIVE = 'The drive “{drive}” cannot be found. Connect it, or choose another folder.'
FOLDER_NOT_ALLOWED = 'This app is not allowed to write in “{folder}”. Choose another folder.'

language.register(__name__)
