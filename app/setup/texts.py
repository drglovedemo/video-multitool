"""Every text of the program setup: the setup window (with its language step), the Install buttons in
Settings → Programs, the installer's messages and log lines. English; the Spanish (Mexico) texts are in
``texts_es_mx.py`` (``core.language``). Words in braces are filled in by the code.
"""
from core import language
from core.language import Plural

# ----- the setup window's first step: the language; the choices are written in their own language -----
LANGUAGE_TITLE = 'Language'
LANGUAGE_INTRO = 'Choose the language for Video Multitool. You can change it later in Settings → App.'

# ----- the setup window -----
WINDOW_TITLE = 'Set up ffmpeg'
INTRO = ("Video Multitool works with ffmpeg, a free program. Install downloads it from its publisher into the app's "
         "own folder; nothing else on this computer changes.")
UNIT_NAMES = {'ffmpeg': 'ffmpeg and ffprobe'}
PURPOSE = {'ffmpeg': 'Reads and makes videos'}
FROM = '{purpose} · from {publisher}'
# Publishers as shown (a recipe's publisher in app/setup/sources.py → its words here); a web address is shown as it is.
PUBLISHERS = {"Gyan's GitHub releases": "Gyan's GitHub releases"}
STATUS_FOUND = 'Found'
STATUS_INSTALLED = 'Installed'
STATUS_MISSING = 'Not found'
STATUS_BROKEN = 'Found, but it does not start.'
STATUS_MISSING_MANUAL = 'Not found. {manual}'
STATUS_WAITING = 'Starting…'
STATUS_CANCELLED = 'Cancelled'
ALL_READY = 'Everything is ready.'
BUTTON_INSTALL = 'Install'
BUTTON_REINSTALL = 'Reinstall'                     # a copy that is there but does not start
BUTTON_UPDATE = 'Update'                            # get the newest version
BUTTON_TRY_AGAIN = 'Try again'
BUTTON_CANCEL = 'Cancel'
BUTTON_CONTINUE = 'Continue'
CONTINUE_TIP = 'Close this window. Installs that are running carry on; Activity shows them.'
INSTALL_NAME = 'Install {unit}'                    # screen-reader names of the buttons
REINSTALL_NAME = 'Reinstall {unit}'
UPDATE_NAME = 'Update {unit}'
CANCEL_NAME = 'Cancel installing {unit}'
PROGRESS_NAME = '{unit} progress'

# ----- installing on a system the app has no downloads for (Intel Mac, Linux) -----
MANUAL_MAC = 'Install it in Terminal with Homebrew: brew install {package}'
MANUAL_OTHER = 'Install it with this computer\'s package manager.'

# ----- progress (shown in the window, Settings and Activity) -----
JOB_TITLE = 'Install {unit}'
JOB_TITLE_UPDATE = 'Update {unit}'
STATUS_DOWNLOADING = 'Downloading… {done} of {total} MB'
STATUS_DOWNLOADING_SIZE_UNKNOWN = 'Downloading… {done} MB'
STATUS_CHECKING = 'Checking the download…'
STATUS_TESTING = 'Testing {program}…'
STATUS_PLACING = 'Installing…'
JOB_INSTALLED = 'Installed: {unit}'

# ----- Settings → Programs -----
RUN_SETUP_AGAIN = 'Run setup again'
RUN_SETUP_AGAIN_TIP = 'Choose the language, and install ffmpeg if it is missing.'
INSTALL_TIP = 'Download {unit} from {publisher} into the app\'s own programs folder.'
REINSTALL_TIP = ('Download {unit} from {publisher} again. The copy that does not work is replaced once the new one is '
                 'checked.')
UPDATE_TIP = ("Get the newest {unit} from {publisher}. The app's own copy is replaced once the new one is downloaded "
              "and checked.")
BAR_MISSING = Plural('Missing: {names}. Install it in Settings → Programs.',
                     'Missing: {names}. Install them in Settings → Programs.')   # count = how many are missing
BAR_BROKEN = Plural('{names} does not start. Install it again in Settings → Programs.',
                    '{names} do not start. Install them again in Settings → Programs.')   # count = how many

# ----- why an install failed (nothing is left behind in any of these cases) -----
NOT_HERE = 'Video Multitool cannot install {unit} on this computer. {manual}'
NO_CONNECTION = 'Could not reach {host} ({reason}). Check the internet connection and try again.'
NOT_SECURE = ('The connection to {host} could not be checked as secure, so nothing was downloaded. Check that the '
              'computer\'s date and time are right, then try again.')
HTTP_ERROR = ('{host} answered with an error ({code}). Try again later; if it keeps happening, the publisher may have '
              'moved the file and a newer Video Multitool is needed.')
MOVED = ('The download address of {unit} now leads to another site ({host}), so nothing was downloaded. A newer '
         'Video Multitool may be needed.')
NOT_HTTPS = 'The download from {host} was sent to an address that is not secure (not https), so it was stopped.'
TOO_BIG = 'The download of {unit} is much larger than expected, so it was stopped.'
CUT_OFF = 'The download of {unit} stopped before the end. Try again.'
NO_CHECKSUM = '{publisher} did not publish a checksum for {file}, so it was not installed.'
BAD_CHECKSUM = ('The download of {unit} does not match the checksum {publisher} published, so it was not installed '
                '(it may have been damaged on the way). Try again.')
BAD_ARCHIVE = 'The download of {unit} is not the expected archive ({problem}), so it was not installed.'
ARCHIVE_DAMAGED = 'it is damaged'
ARCHIVE_MISSING = '{file} is not in it'
ARCHIVE_TWICE = '{file} is in it more than once'
BAD_SIGNATURE = '{program} is not signed by its publisher, so it was not installed.'
DOES_NOT_RUN = '{program} was downloaded but does not start on this computer, so it was not installed: {output}'
NO_RELEASE_FILE = '{publisher} has no single release file named like {pattern}, so nothing was downloaded.'
BUSY = '{program} is being used right now, so it was left as it is. Wait until the jobs have finished, then try again.'
ALREADY_NEWEST = 'The newest version of {unit} is already installed.'
ALREADY_THERE = '{program} is already in the app\'s programs folder ({folder}); it was left as it is.'

# ----- Activity → Log -----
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
REASON_TIMED_OUT = 'the connection timed out'
REASON_NO_NAME = 'the address could not be looked up: is this computer online?'
REASON_DROPPED = 'the connection was dropped'
REASON_REFUSED = 'the connection was refused'
REASON_NO_ANSWER = 'no answer'
LOG_MIRROR = '{publisher} could not be reached ({reason}); downloading the smaller build from {mirror} instead.'
LOG_NOTHING_TO_DO = 'Nothing to install: {unit} is already found.'
LOG_CLEARED_PATH = 'Cleared the {program} path in Settings, which no longer exists: the app\'s own copy is used now.'

language.register(__name__)
