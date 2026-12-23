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
ACCESS = ('The app was not allowed to open “{name}”. Check that the file or folder is not protected, or choose another '
          'output folder in Settings.')
IN_USE = '“{name}” is open in another program. Close it there and try again.'
TOO_LONG = ('The name or folder path of “{name}” is too long. Use a shorter file name or an output folder closer to the '
            'top of the drive.')
READ_ONLY = 'The drive is read-only, so “{name}” could not be written. Choose another output folder in Settings.'
FILE_GONE = ('“{name}” could not be found. If it is on an external or network drive, check that the drive is connected, then '
             'try again.')
CONNECTION_LOST = 'The connection was lost while working with “{name}”. Check the network or the drive and try again.'
DRIVE_ERROR = ('The drive reported an error while working with “{name}”. Check its cable and the drive itself, then try '
               'again.')
BAD_NAME = ('The system does not accept the name “{name}”. It may be too long or have a character that is not allowed there: '
            'rename the file or folder and try again.')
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
OLD_VERSION_AT = ('“{name}” could not be put back. Its old version is safe at {where}.')
TAKEN_MEANWHILE = ('Another program put a new file at “{name}” while it was being replaced, so that file was left alone and '
                   'your edit was not saved there. The old version is safe at {where}.')

# ----- core.proc: finding and starting ffmpeg and ffprobe -----
PATH_GONE = '{name}: the path set in Settings does not exist: {path}'
NOT_FOUND = '{name} was not found. Install it in Settings → Programs, or set its full path there.'
CANNOT_START = 'Cannot start {program}: {reason}'
NOT_A_PROGRAM = 'the file is damaged or is not a program. Install it again.'
TOO_SLOW = '{program} took longer than {seconds} s and was stopped.'
FAILED = '{program} failed (exit code {code}): {output}'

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

# ----- core.intake: when adding files brings nothing, or leaves some out -----
INTAKE_READING = 'Reading files…'
INTAKE_CANCELLED = 'Cancelled. Nothing was added.'
INTAKE_FAILED = 'Adding files failed: {reason} (Activity → Details… has more).'
INTAKE_UNKNOWN = 'unknown problem'
INTAKE_SKIPPED_TITLE = 'Skipped files'
INTAKE_SKIPPED = Plural('Skipped {count} file:\n\n{listing}', 'Skipped {count} files:\n\n{listing}')
INTAKE_MORE = '\n…and {count} more'

# ----- core.sendto: "Send to ▸" in the lists' right-click menus -----
SEND_TO = 'Send to'
SEND_SENT = Plural('Sent {count} file to {tool}.', 'Sent {count} files to {tool}.')
SEND_NOTHING = 'There is nothing to send.'

# ----- reading media (core/media.py): messages that reach a page -----
MEDIA_NOT_FOUND = '{name} (not found)'
MEDIA_NOT_A_FILE = 'Not a file: {path}'
MEDIA_EMPTY = '{name} is empty (0 bytes).'
MEDIA_NOT_MEDIA = '{name} could not be read: it is damaged, incomplete, or not a video.'
MEDIA_FFPROBE_FAILED = 'ffprobe could not read {name}: {reason}'
MEDIA_FFPROBE_UNREADABLE = 'ffprobe returned unreadable data for {name}'

# ----- jobs (core/jobs.py, shown in Activity and Details) -----
JOB_STATES = {'Queued': 'Queued', 'Running': 'Running', 'Done': 'Done', 'Failed': 'Failed',
              'Cancelled': 'Cancelled'}             # a job's state is kept in English; these are the shown words
JOB_CANCELLING = 'Cancelling…'
JOB_FAILED = 'Failed'

# ----- core.safety: a folder typed for Settings → Output folder that cannot be used -----
FOLDER_EMPTY = 'Type a folder, or use Choose….'
FOLDER_NOT_WHOLE_WINDOWS = 'Type the whole path, starting with a drive letter (such as C:\\).'
FOLDER_NOT_WHOLE_MAC = 'Type the whole path, starting with / (or ~ for your home folder).'
FOLDER_IS_A_FILE = '“{name}” is a file, not a folder.'
FOLDER_NOT_ALLOWED = 'This app is not allowed to write in “{folder}”. Choose another folder.'

language.register(__name__)
