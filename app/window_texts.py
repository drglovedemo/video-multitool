"""Texts of the window itself: the bar at the top, the bar at the bottom, Activity, the list of shortcuts and the window's own
messages. English; the Spanish (Mexico) texts are in ``window_texts_es_mx.py`` (``core.language``). Words in braces are filled
in by the code. A page's name is not here: it stands in the page's own texts.
"""
from core import language
from core.language import Plural

# ----- the bar at the top -----
SETTINGS = 'Settings'
EXTRAS = 'Extras'
MORE = 'More'
MORE_TIP = 'Pages that do not fit in this window'
TAB_LEFT = 'Move left'                      # a tab's right-click menu
TAB_RIGHT = 'Move right'
TAB_FIRST = 'Move to the front'
TAB_TO_BAR = 'Show in the bar'
TAB_TO_EXTRAS = 'Put under Extras'
TAB_STANDARD = 'Standard order'
TAB_PLACE = '{page}: {place} of {count}'     # for a screen reader, once a tab was moved
TAB_IN_EXTRAS = '{page}: under Extras'
MINIMIZE = 'Minimize'
MAXIMIZE = 'Maximize'
RESTORE = 'Restore'
CLOSE = 'Close'
FULLSCREEN = 'Full screen, on or off'

# ----- the menu at the top of a Mac's screen (app/macmenu.py) -----
MENU_FILE = 'File'
MENU_OPEN = 'Open…'
MENU_CLOSE = 'Close Window'
MENU_SETTINGS = 'Settings…'
MENU_WINDOW = 'Window'
MENU_HELP = 'Help'

# ----- the bar at the bottom -----
SAVE_TO = 'Save to {folder}'
SAVE_TO_SHORT = 'Save to…'
CHANGE = 'Change…'
CHANGE_TIP = 'Choose the folder where results are saved'

# ----- Activity: every job and the technical log -----
CLOSE_ACTIVITY = 'Close Activity'
ACTIVITY = 'Activity'
ACTIVITY_TIP = 'Show everything the app is working on, and its log.'
MESSAGE_TIP = 'Click to open Activity.'
COPY_MESSAGE = 'Copy message'
ACTIVITY_RUNNING = 'Activity · {count} running'
ACTIVITY_WAITING = 'Activity · {count} waiting'
ACTIVITY_BOTH = 'Activity · {running} of {count} running'
ACTIVITY_SHOWN = ', shown'
ACTIVITY_HIDDEN = ', hidden'
TAB_JOBS = 'Jobs'
TAB_LOG = 'Log'
JOBS_COLUMNS = ('Job', 'Status', 'Progress')
JOBS_NAME = 'Jobs'
JOBS_EMPTY = 'Nothing yet. What the app works on is listed here.'
LOG_NAME = 'Log'
LOG_EMPTY = 'Nothing yet. Notes that help to find a problem are kept here.'
LOG_COPY = 'Copy'
LOG_COPY_TIP = 'Copy the whole log, to paste it elsewhere.'
LOG_COPY_NAME = 'Copy the log'
LOG_COPIED = 'Copied'
LOG_OPEN = 'Open file'
LOG_OPEN_TIP = ('Open the log file. It also has the lines of earlier runs, with their dates, and stays on this computer '
                '({path}).')
LOG_OPEN_NAME = 'Open the log file'
LOG_NO_FILE = 'There is no log file yet.'
JOB_TOOLTIP = '{tool}: {title}'
JOB_PROGRESS_NAME = 'Progress of {title}'
JOB_CANCEL = 'Cancel'
JOB_CANCEL_NAME = 'Cancel job: {title}'
JOB_CANCEL_TIP = 'Cancel: {title}'
JOB_SHOW_FILE = 'Show file'
JOB_SHOW_FILES = 'Show files'              # it made several
JOB_SHOW_NAME = '{show}: {title}'           # for a screen reader
JOB_STATUS = '{state} · {message}'
JOB_RUNNING_LINE = '{title} · {message}'
JOB_FAILED_LINE = '{title} failed: {message}'
JOB_DETAILS_TITLE = 'Job details'
JOB_OPEN_SETTINGS = 'Open Settings'
CANCEL_ALL = 'Cancel all'
CANCEL_ALL_NAME = 'Cancel all running jobs'
CLEAR_FINISHED = 'Clear finished'
CLEAR_FINISHED_NAME = 'Clear finished jobs from the list'

# ----- the list of keyboard shortcuts (F1) -----
SHORTCUTS = 'Keyboard shortcuts'
SHORTCUTS_NOTE = 'A page’s shortcuts work while that page is open.'
SHORTCUTS_COLUMNS = ('What it does', 'Keys')
SHORTCUTS_EVERYWHERE = 'Everywhere'

# ----- the window's own messages -----
PAGE_FAILED = 'The page “{name}” could not be loaded. The other pages still work.'
NO_PAGE_TAKES = 'No page can use these files.'
NO_SUCH_PAGE = 'This version of the app does not have that page. No files were opened.'
LET_GO = 'Let go to open in {page}'          # files are held over the window
LET_GO_TO_TRY = 'Not a known kind of file. Let go to try it in {page}'
READY = 'Ready'
BAR_MISSING = 'The video engine is missing. Install it in Settings › Advanced.'
BAR_BROKEN = 'The video engine does not start. Install it again in Settings › Advanced.'
SETTINGS_DAMAGED = ('Your settings file was damaged, so Video Multitool started with the standard settings. '
                    'The old file was kept as “{name}” in the same folder.')
SETTINGS_DAMAGED_NOT_KEPT = ('Your settings file was damaged and could not be set aside, so Video Multitool started '
                             'with the standard settings and will not save changes this time. Close the app and '
                             'check the file “{name}”.')
SETTINGS_UNREADABLE = ('Your settings file could not be read right now (another program may be using it), so '
                       'Video Multitool started with the standard settings and will not save changes this time. '
                       'Close the app and open it again.')
SETTINGS_WRONG_VALUES = 'Some settings had values that cannot be used, so their standard values are used: {names}.'
SETTINGS_NOT_SAVED = ('Your settings could not be saved: another program may be using the settings file, or the disk is '
                      'full. They stay as you set them while the app is open, and saving is tried again with your next '
                      'change and when you close the app.')
FILES_NOT_ADDED = 'The files could not be added. Activity › Log says why.'
CLOSE_QUESTION = Plural('{count} job is not finished. Cancel it and close?',
                        '{count} jobs are not finished. Cancel them and close?')
UNEXPECTED_ERROR = ('Something went wrong inside the app. If it happens again, open Activity › Log, copy it and send it to '
                    'whoever helps you with the app.')

language.register(__name__)
