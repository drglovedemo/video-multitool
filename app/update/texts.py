"""Every text of the app's self-update: Settings › General › Updates, the bottom-bar note, the restart question, the
reasons an update stopped, and the log lines. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``
(``core.language``). Words in braces are filled in by the code.
"""
from core import language

# ----- Settings → General → Updates -----
GROUP_TITLE = 'Updates'
THIS_VERSION = 'This copy: {version}'
SOURCE_COPY = 'This copy runs from the project folder and is updated with git pull.'
NO_DOWNLOADS_HERE = 'There is no ready-made Video Multitool for this computer, so it cannot update itself.'
BUTTON_CHECK = 'Check for updates'
CHECK_TIP = 'Looks on GitHub. Nothing is downloaded yet.'
EVERY = 'Look for updates'
EVERY_CHOICES = {'start': 'At every start', 'day': 'Every day', 'week': 'Every 7 days', 'month': 'Every month', 'never': 'Never'}
EVERY_WORDS = 'automatic check how often frequency version new upgrade'
THEN = 'When the app finds an update'
THEN_CHOICES = {'ready': 'Download it', 'tell': 'Just tell me'}
THEN_WORDS = 'automatic download background install notify version new upgrade'
BUTTON_UPDATE = 'Update'
UPDATE_TIP = 'Your settings, videos and output folder are not touched.'
UPDATE_NAME = 'Update to version {version}'           # screen-reader name of the Update button
BUTTON_CANCEL = 'Cancel'
CANCEL_NAME = 'Cancel the update'
BUTTON_RESTART = 'Restart now'
RESTART_TIP = 'Closes the app and opens the new version.'
BUTTON_RELEASES = 'Open the releases page'
RELEASES_TIP = 'To download a version by hand.'
NOTES_NAME = 'What is new in version {version}'       # screen-reader name of the notes box

STATUS_CHECKING = 'Checking…'
STATUS_NEWEST = 'This is the newest version (checked {when}).'
STATUS_AVAILABLE = 'Version {version} is available.'
STATUS_CHECK_FAILED = 'Could not check for updates: {reason}'
STATUS_CANCELLED = 'Update cancelled. Nothing was changed.'
STATUS_FAILED = 'The update stopped and nothing was changed: {reason}'
STATUS_READY = 'Version {version} is ready. Restart to finish.'
STATUS_NOT_AS_TESTED = 'The files of version {version} are not the tested ones any more, so it is downloaded again.'
STATUS_HELD = 'Another program is using the files of version {version}. Try again in a moment.'
STATUS_UPDATED = 'Updated from version {old} to {new}.'
STATUS_NOT_FINISHED = 'The update to version {new} did not finish: {reason}'
WHEN = '{day} {month}, {time}'                       # e.g. "11 December, 14:02"
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December')

# ----- the update job (Activity and the Updates group) -----
JOB_TITLE = 'Update to version {version}'
STEP_CONNECTING = 'Connecting…'
STEP_DOWNLOADING = 'Downloading… {done} of {total} MB'
STEP_DOWNLOADING_SIZE_UNKNOWN = 'Downloading… {done} MB'
STEP_CHECKING = 'Checking the download…'
STEP_UNPACKING = 'Unpacking…'
STEP_TESTING = 'Testing the new version…'
STEP_READY = 'Ready: press Restart now to finish'

# ----- the restart question -----
RESTART_TITLE = 'Update ready'
RESTART_QUESTION = ('Version {version} is ready. Restart now to finish the update? If anything goes wrong, version {old} is put '
                    'back.')
BUTTON_LATER = 'Later'
LINE_READY = 'Version {version} is ready.'               # the quiet line above the bottom bar
LINE_RESTART = 'Restart to update'
LATER_TIP = 'Restart now stays in Settings › General.'

# ----- the bottom bar -----
NOTE_AVAILABLE = 'New version {version}'              # short: the bottom bar shares its line; the tooltip says where
NOTE_READY = 'Version {version} is ready'
NOTE_UPDATED = 'Updated to {version}'
NOTE_NOT_FINISHED = 'Update to {version} not finished'
NOTE_TIP = 'Open Settings › General.'

# ----- why an update cannot start or stopped (nothing is changed in any of these cases) -----
NOT_WRITABLE = ('Video Multitool cannot replace itself in {folder} ({reason}). Download the new version from the '
                'releases page instead.')
NOT_ALONE = ('There are other files in the app\'s folder {folder} ({names}), and an update replaces that whole folder. Move them '
             'somewhere else, then update.')
TRANSLOCATED = ('macOS runs this copy from a temporary place, because it was opened where it was downloaded. Move Video '
                'Multitool to Applications, open it from there, then update.')
NOT_A_LIST = 'GitHub’s answer could not be understood'
NOT_GITHUB = 'The download address is not on the app\'s GitHub page ({url}), so nothing was downloaded.'
NO_ROOM = 'The update needs {needed} of free space on the drive of the app, and {free} is free.'
DRIVE_FULL = 'The drive of the app is full. Make some room on it, then try again.'
NO_CHECKSUM = 'The app cannot make sure that {file} is the real download, so it was not downloaded. Try again later.'
BAD_CHECKSUM = '{file} arrived damaged or changed, so it was not used. Try again.'
BAD_ARCHIVE = 'The download is not what the app expected ({problem}). Try again later.'
ARCHIVE_DAMAGED = 'it is damaged'
ARCHIVE_UNSAFE = 'it holds a file outside its folder: {name}'
ARCHIVE_TOO_BIG = 'it is much bigger than expected'
ARCHIVE_NO_APP = '{name} is not in it'
UNPACK_FAILED = 'The download could not be unpacked: {reason}'
NOT_SIGNED = 'The app could not make sure who made the new version, so it was not used. Try again later.'
CHECK_FAILED = 'The new version did not start when it was tried out: {problem}'
CHECK_NO_REPORT = 'it closed too early (error {code}). {output}'
CHECK_TOO_SLOW = 'it did not open within {seconds} seconds'
CHECK_WRONG_VERSION = 'it says it is version {found}, not {expected}'
CHECK_PARTS_MISSING = 'parts of it could not be loaded ({names})'
HELPER_FAILED = 'The last step of the update could not be started ({reason}). Nothing was changed.'
HELPER_ENDED = 'it ended at once, error {code}'

# ----- what the finishing step reports (it runs after Video Multitool closes; read at the next start) -----
RESULTS = {
    'ok': 'Finished.',
    'unconfirmed': ('The new version is in place but did not confirm that it started. The old version was kept in '
                    '{kept}; it is deleted at a later start.'),
    'not-closed': 'Video Multitool did not close within a minute, so nothing was changed.',
    'in-use': ('Another program was still using the app\'s folder (a virus scanner or an open window), so nothing '
               'was changed. Close it and try again.'),
    'not-alone': ('There are other files in the app\'s folder {folder}, and an update replaces that whole folder. Nothing was changed. Move them '
                  'somewhere else, then restart to update.'),
    'move-new': 'The new version could not be moved into place, so version {old} was put back.',
    'did-not-start': 'The new version did not start, so version {old} was put back.',
    'rollback-failed': ('The new version did not start and the old one could not be put back automatically. Version '
                        '{old} is in {kept}: move it back to {folder} by hand.'),
    'error': ('The last step of the update ran into an unexpected problem, so version {old} was kept. Details are in '
              'Activity › Log.'),
}
RESULT_UNKNOWN = 'The last step of the update ended in an unexpected way ({code}).'

# ----- Activity → Log -----
LOG_CHECKED = 'Updates: newest published version {newest}; this is {current}.'
LOG_NOTHING_NEWER = 'Updates: no newer version for this computer (this is {current}).'
LOG_CHECK_FAILED = 'Updates: could not check ({reason}).'
LOG_SOURCE = 'Downloading {file} from {url}'
LOG_GOES_ON = 'Updates: going on with the download of {file} from the last start.'
LOG_FROM_THE_START = '{file}: the part from before did not fit; downloading it from the start.'
LOG_LATER = 'Updates: version {version} could not be made ready in the background. The next look tries again.'
LOG_NO_MORE = ('Updates: version {version} could not be made ready several times, so the app does not try it by itself again. Update in Settings '
               'still does.')
LOG_ONLY_TOLD = 'Updates: version {version} is available but cannot be installed from here: {reason}'
LOG_RETRY = 'Updates: could not reach GitHub ({reason}); trying again in {seconds} s.'
LOG_GAVE_UP = 'Updates: could not reach GitHub ({reason}); gave up after {tries} tries.'
LOG_TEST_SOURCE = 'Updates: using the test releases in {folder}, not GitHub.'
LOG_CHECKSUM_OK = '{file}: checksum matches ({sha256})'
LOG_SIGNATURE_OK = 'The new version\'s signature is valid.'
LOG_TEST_OK = 'Version {version} started and loaded {modules} parts in a test start ({seconds:.1f} s).'
LOG_READY = 'Version {version} is ready in {folder}.'
LOG_READY_EARLIER = 'Updates: version {version} was already downloaded and tested earlier; it is ready in {folder}.'
LOG_READY_CHANGED = ('Updates: version {version} was made ready earlier in {folder}, but its files are no longer the '
                     'tested ones, so it is not used.')
LOG_NOT_REMEMBERED = 'Updates: could not note that this version is ready ({reason}); a later start downloads it again.'
LOG_HELPER = 'Started the finishing step ({script}); it replaces {folder} once Video Multitool has closed.'
LOG_RESULT = 'Update from {old} to {new}: {message}'
LOG_HELPER_LINE = '  {line}'
LOG_SWEPT = 'Updates: deleted {folder}, left behind by an earlier update.'

language.register(__name__)
