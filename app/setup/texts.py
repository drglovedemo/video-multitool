"""Every text of the program setup: the setup window (with its language step), the Install buttons in
Settings › Advanced, the installer's messages and log lines. English; the Spanish (Mexico) texts are in
``texts_es_mx.py`` (``core.language``). Words in braces are filled in by the code.
"""
from core import language

# Everything here is read by people who may know little about computers: what a thing does comes first, its real name in
# brackets, and what a technician needs goes to the log only (the LOG_ texts).

# ----- the setup window's first step: the language; the choices are written in their own language -----
WELCOME_TITLE = 'Welcome to Video Multitool'
WELCOME_INTRO = ('Convert, trim, join and play the videos on this computer. Your originals stay as they are '
                 'unless you choose to change them.')
STEP = 'Step {number} of {count}'
LANGUAGE_TITLE = 'Language'
LANGUAGE_INTRO = 'You can change it later in Settings › General.'

# ----- the second step: light or dark -----
LOOK_TITLE = 'Light or dark'
APPEARANCE_CHOICES = {'system': 'Same as this computer', 'light': 'Light', 'dark': 'Dark'}
LOOK_LATER = 'You can change it later in Settings › Look.'
BUTTON_BACK = 'Back'

# ----- the third step: options -----
OPTIONS_TITLE = 'Options'
OPTION_MOVE = 'Move the app to {place}'
OPTION_MOVE_NOTE = 'The app restarts. The old folder then goes to the {bin}.'
OPTION_START_MENU = 'Show in the Start menu and Windows search'
OPTION_TRAY = 'Close button keeps the app running in the tray'
OPTION_START = 'Start with Windows'
OPTION_OPEN_WITH = 'Open video files with Video Multitool'
OPEN_WITH_THEN = 'Windows’ own page opens at the end. You choose it there once.'
OPEN_WITH_THEN_MAC = 'macOS may ask you to confirm it.'
OPTION_RIGHT_CLICK = '“Add to queue” in Explorer’s right-click menu'
RIGHT_CLICK_LABEL = 'Add to Video Multitool’s queue'          # the line in Explorer's menu
RIGHT_CLICK_MORE = 'More entries, one for each page: Settings › Windows.'
OPTION_REOPEN = 'Reopen the last list in the Player'
OPTIONS_LATER = 'You can change these later in Settings.'
OPTIONS_WORKING = 'Setting up…'
OPTIONS_JOB = 'Setup options'
OPTIONS_FAILED = 'Not done: {what}. Try again in Settings.'
NOT_DONE = {'start_menu': 'Start menu', 'start': 'start with Windows', 'open_with': 'opening video files', 'right_click': 'Explorer’s menu'}

# ----- the setup window -----
WINDOW_TITLE = 'Get the app ready'
INTRO = 'To work with videos, the app needs a free helper program. It goes into the app\'s own folder; nothing else changes.'
INTRO_READY = 'These free helpers do part of the work for the app.'
UNIT_NAMES = {'ffmpeg': 'Video engine (ffmpeg)'}
PURPOSE = {'ffmpeg': 'The app uses it to open, change and save videos.'}
NEEDED = 'Needed'                                   # stands before the size: "Needed, about 265 MB"
OPTIONAL = 'Optional'
ABOUT_SIZE = '{kind}, about {size}'
FROM = 'Free, from {publisher}'
# Publishers as shown (a recipe's publisher in app/setup/sources.py → its words here); a web address is shown as it is.
PUBLISHERS = {"Gyan's GitHub releases": 'Gyan, on GitHub', 'ffmpeg.martin-riedl.de': 'Martin Riedl'}
STATUS_INSTALLED = 'Installed'
STATUS_MISSING = 'Not installed yet'
STATUS_BROKEN = 'Installed, but it does not start. Click Reinstall.'
STATUS_MISSING_MANUAL = 'Not installed yet. {manual}'
STATUS_WAITING = 'Starting…'
STATUS_CANCELLED = 'Cancelled. Nothing was installed.'
WITHOUT = 'Without the video engine the app cannot work on videos.'
GOES_ON = 'You can go on now. The download continues.'
APP_READY = 'The app is ready to use.'              # what it needs is there, something optional is not
ALL_READY = 'Everything is ready.'
UNEXPECTED = 'This did not work, so nothing was installed. Check the internet connection and press Try again.'
DETAILS_NAME = 'Why {unit} was not installed'         # for a screen reader: the button Details…
BUTTON_INSTALL = 'Install'
BUTTON_REINSTALL = 'Reinstall'                     # a copy that is there but does not start
BUTTON_UPDATE = 'Update'                            # get the newest version
BUTTON_TRY_AGAIN = 'Try again'
BUTTON_CANCEL = 'Cancel'
BUTTON_CONTINUE = 'Continue'
CONTINUE_TIP = 'Installs that are running carry on.'
INSTALL_NAME = 'Install {unit}'                    # screen-reader names of the buttons
REINSTALL_NAME = 'Reinstall {unit}'
UPDATE_NAME = 'Update {unit}'
CANCEL_NAME = 'Cancel installing {unit}'
PROGRESS_NAME = '{unit} progress'

# ----- installing on a system the app has no downloads for (Intel Mac, Linux) -----
MANUAL_MAC = ('Open the app called Terminal, type this and press Enter: brew install {package}. If that does not work, first get '
              'the free Homebrew from brew.sh.')
MANUAL_OTHER = 'Look for “ffmpeg” in the app you use to add programs to this computer.'
# ----- progress (shown in the window, Settings and Activity) -----
JOB_TITLE = 'Install {unit}'
JOB_TITLE_UPDATE = 'Update {unit}'
STATUS_CONNECTING = 'Connecting…'
STATUS_DOWNLOADING = 'Downloading… {done} of {total} MB'
STATUS_DOWNLOADING_SIZE_UNKNOWN = 'Downloading… {done} MB'
STATUS_CHECKING = 'Checking the download…'
STATUS_TESTING = 'Trying it out…'
STATUS_PLACING = 'Installing…'
JOB_INSTALLED = 'Installed: {unit}'

# ----- Settings → Advanced -----
INSTALL_TIP = 'From {publisher}, into the app\'s own folder.'
REPLACE_TIP = 'From {publisher}. The copy you have is replaced once the new one has been tried out.'

# ----- why an install failed (nothing is left behind in any of these cases) -----
NOT_HERE = 'The app cannot install the video engine (ffmpeg) on this computer by itself. {manual}'
NO_CONNECTION = 'The download site could not be reached: {reason}. Check the internet connection, then try again.'
NOT_SECURE = ('The connection to the download site was not safe, so nothing was downloaded. Check that the date and time of this '
              'computer are right, then try again.')
HTTP_ERROR = ('The download site has a problem right now, so nothing was installed. Try again in a while. If it keeps '
              'happening, look for a newer Video Multitool in Settings › General.')
MOVED = ('The download has moved to another website, so to be safe nothing was downloaded. Look for a newer Video Multitool in '
         'Settings › General.')
NOT_HTTPS = 'The download site used a connection that is not safe, so the download was stopped. Try again later.'
TOO_BIG = 'The download is much bigger than it should be, so it was stopped. Try again later.'
CUT_OFF = 'The download stopped before the end. Check the internet connection, then try again.'
NO_CHECKSUM = 'The app could not make sure that this is the real download, so it was not installed. Try again later.'
BAD_CHECKSUM = 'The download arrived damaged or changed, so it was not installed. Try again.'
BAD_ARCHIVE = ('The download is not what the app expected, so it was not installed. Try again later, or look for a newer Video '
               'Multitool in Settings › General.')
BAD_SIGNATURE = 'The app could not make sure who made this download, so it was not installed. Try again later.'
DOES_NOT_RUN = ('The video engine was downloaded but does not start on this computer, so it was not installed. A virus scanner may be '
                'stopping it. Restart the computer, then try again.')
NO_RELEASE_FILE = ('The download is no longer where it used to be, so nothing was downloaded. Try again later, or look for a newer '
                   'Video Multitool in Settings › General.')
BUSY = ('The video engine is in use right now, so it was left as it is. Wait until the app has finished your videos, then try '
        'again.')
ALREADY_NEWEST = 'You already have the newest video engine.'
ALREADY_THERE = 'The video engine is already in the app\'s own folder. It was left as it is.'
# ----- Activity → Log -----
LOG_DETAIL = 'Why: {detail}'                        # what a technician needs, after one of the messages above
LOG_SOURCE = 'Downloading {file} from {url}'
LOG_CHECKSUM_OK = '{file}: checksum matches ({sha256})'
LOG_SIGNATURE_OK = '{program}: signed by the publisher (team {team})'
LOG_RUNS = '{program} starts: {version}'
LOG_PLACED = 'Installed {program} in {folder}'
LOG_ALREADY_NEWEST = '{program} is already the newest version: {version}'
LOG_NOT_PUT_BACK = 'The old {program} could not be put back ({reason}). It is in {folder}; press Install for a new one.'
REASON_HTTP = 'error {code}'                       # short reasons, for the log line below
REASON_CERTIFICATE = 'its certificate could not be checked'
REASON_CUT_OFF = 'the download stopped before the end'
# what went wrong with the connection, in plain words (the system's own text goes to the log only)
REASON_TIMED_OUT = 'it did not answer in time'
REASON_NO_NAME = 'this computer seems to be offline'
REASON_DROPPED = 'the connection was cut'
REASON_REFUSED = 'it turned the connection down'
REASON_NO_ANSWER = 'it did not answer'
LOG_MIRROR = '{publisher} could not be reached ({reason}); downloading the smaller build from {mirror} instead.'
LOG_NOTHING_TO_DO = 'Nothing to install: {unit} is already found.'
LOG_CLEARED_PATH = 'Cleared the {program} path in Settings, which no longer exists: the app\'s own copy is used now.'

language.register(__name__)
