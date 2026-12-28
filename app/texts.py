"""Texts of the Settings page (with Run tests, ``app/selftest.py``), restarting for a new language, a start that failed,
the tray menu and originals that are not in their place. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``
(``core.language``). Words in braces are filled in by the code. The window has its own texts in ``window_texts.py``, the
setup window and the updates in ``app/setup/texts.py`` and ``app/update/texts.py``; a page's name is the ``title`` of
its ``ToolSpec``.
"""
from core import language
from core.language import Plural

# ----- restarting for a new language (Settings → App → Language, the setup window's language step) -----
BUTTON_RESTART = 'Restart now'
RESTART_TIP = 'Close Video Multitool and open it again.'
RESTART_FAILED = 'Video Multitool could not open again by itself ({reason}). Open it again yourself.'

# ----- the app could not start (app/startfail.py): a system message box, before any window -----
START_FAILED_TITLE = 'Video Multitool could not start'
START_FAILED = 'Video Multitool could not start.\n\nReason: {reason}'
START_FIX_SOURCE = ('Something it needs is not installed. Open a terminal in the app’s folder ({folder}), run this '
                    'line and start the app again:\n\n{command}')
START_FIX_PACKAGED = ('A part of the app is missing or damaged (a virus scanner may have removed it). Download the app '
                      'again and replace its folder:\n\n{page}')
START_FIX_OTHER = ('Start it once more. If it fails again, one of your settings may be the cause: rename this file '
                   'and the app starts with the standard settings:\n\n{settings}')
START_LOG = 'The details, to show to whoever helps you with the app, are in:\n\n{log}'

# ===== the Settings page =====
GROUP_FILES = 'Files'
GROUP_PROGRAMS = 'Programs'
GROUP_APP = 'App'
GROUP_ADVANCED = 'Advanced'
GROUP_UPDATES = 'Version and updates'

# ----- Files -----
OUTPUT_FOLDER = 'Output folder'
OUTPUT_FOLDER_NOTE = ('Everything the app makes goes into this folder, and your originals stay as they are, unless you '
                      'choose otherwise on a page.')
BUTTON_OPEN = 'Open'
OPEN_NAME = 'Open the output folder'
BUTTON_CHOOSE = 'Choose…'
CHOOSE_NAME = 'Choose the output folder'             # also the folder window's title
OUTPUT_PROBLEM = '{problem} The output folder is still {folder}.'
OUTPUT_CHANGED = ('New jobs will use this folder. Files already made stay where they are (nothing is moved), and jobs '
                  'already running finish in the old folder.')
LOG_OUTPUT_SET = 'Output folder changed.'
CREATED = 'Files created in this output folder'
CREATED_COLUMNS = ('Time', 'Kind', 'File (inside the output folder)', 'From')
CREATED_TIP = 'Double-click a file to show it in {manager}.'
CREATED_EMPTY = 'Nothing yet. Files the app makes will be listed here.'
CREATED_NONE = 'None yet'
CREATED_COUNT = Plural('{count} file made by the app, newest first', '{count} files made by the app, newest first')
BUTTON_REFRESH = 'Refresh'
REFRESH_NAME = 'Refresh the list of created files'

# ----- Programs -----
PROGRAMS = 'Video engine (ffmpeg)'
BUTTON_CHECK_AGAIN = 'Check again'
CHECK_AGAIN_NAME = 'Check the programs again'
PATH_NAME = 'Where {name} is'
PATH_PLACEHOLDER = 'Found automatically'
# A program that is not found, in its own row (where the row's buttons are right there)
NOT_FOUND_INSTALL = 'Not found. Click {install}, or choose its file with {browse}'
NOT_FOUND_BROWSE = 'Not found. Install it, then choose its file with {browse}'
PATH_TIP = 'Leave empty to use the installed copy. Only choose a file here to use a different one.'
BUTTON_BROWSE = 'Browse…'
BROWSE_NAME = 'Choose the file of {name}'
LOCATE = 'Choose the file of {name}'                             # the file window's title
FILTER_PROGRAMS = 'Programs (*.exe)'
FILTER_ALL = 'All files (*)'
SETUP = 'Setup'
CHECKING = 'Checking…'
CHECKING_NAME = '{name}: checking'
FOUND_NAME = '{name}: found, {text}'
PROBLEM_NAME = '{name}: problem: {text}'
PROGRAMS_MISSING = 'Missing, or it does not start'
PROGRAMS_ALL_FOUND = 'Installed'

# ----- App -----
LANGUAGE = 'Language'
LANGUAGE_NOTE = 'A new language shows after Video Multitool restarts.'
LANGUAGE_RESTART = 'Restart Video Multitool to use {language}.'
VIDEOS_AT_ONCE = 'Videos at once'
VIDEOS_AT_ONCE_NOTE = 'How many videos are worked on at the same time. Two are rarely faster than one.'
VIDEOS_AT_ONCE_TIP = 'One video already uses the whole processor. With two, the computer gets slower to use.'
AUTOMATIC = 'Automatic ({count})'
APPEARANCE = 'Light or dark'
APPEARANCE_NOTE = 'The first choice changes along with your computer.'
APPEARANCE_CHOICES = {'system': 'Same as this computer', 'light': 'Light', 'dark': 'Dark'}
LOOK = 'Look'
LOOK_NOTE = 'How the app looks. Both have a light and a dark version. Applies at once.'
LOOK_CHOICES = {'monitors': 'Monitors', 'monochrome': 'Monochrome'}
LOOK_NOTES = {'monitors': 'Square corners. Whatever is running is marked in red.',
              'monochrome': 'Rounded buttons and icons on the tabs. Black, white and grey.'}
ANIMATIONS = 'Animations'
ANIMATIONS_NAME = 'Use animations'
ANIMATIONS_NOTE = 'Short, quiet movements when something appears or moves. Off: everything changes at once.'
REDUCED_MOTION = 'Your computer is set to show fewer movements, so nothing moves.'
BRING_FORWARD = 'Bring the window forward when I open files'
BRING_FORWARD_NOTE = ('Double-click a video in Explorer or Finder and the app comes to the front, even when it is '
                      'minimized or in the tray. Off: the file opens, but the window stays where it is.')
KEEP_DATE = "Give new files the original's date"
KEEP_DATE_NOTE = ('A video from last June that you convert today stays in June when you sort by date. Off: new files get today’s date. '
                  '“Remove private info” always uses today’s date.')
TELL_WHEN_DONE = 'Show a sign when long work is done'
TELL_WHEN_DONE_NOTE = ('When work of more than 30 seconds ends and you are in another app, the button in the taskbar or the Dock '
                       'asks for your attention. It makes no sound.')
PLAY_OPENED = 'Play at once when I double-click a video'
PLAY_OPENED_NOTE = 'Double-click a video in Explorer or Finder and it starts playing. Off: it opens paused.'
TRAY = 'Close button keeps the app running in the tray'
TRAY_NOTE = ('The window hides instead of closing. Click the tray icon to show it; choose Quit in its menu to close '
             'the app.')
NO_TRAY = 'This computer shows no tray area, so the app cannot hide there.'
START_WITH_WINDOWS = 'Start with Windows'
START_WITH_WINDOWS_NOTE = 'Starts hidden in the tray when you sign in, so the first video you open shows at once.'
START_READ_FAILED = 'The app could not see whether it starts with Windows: {error}'
START_MOVED = 'This was switched on when the app was in another folder. Switch it off and on again.'
START_SWITCHED_OFF = ('Switched off in Task Manager › Startup apps, so Windows does not start it. Switch it on there '
                      'to use this.')
START_CHANGE_FAILED = 'This could not be changed: {error}'
OPEN_WITH = 'Open video files with Video Multitool'
BUTTON_REMOVE = 'Remove'
REMOVE_TIP = 'Take Video Multitool off “Open with” again. Other apps are not changed.'
REMOVE_NAME = 'Remove Video Multitool from Open with'
BUTTON_SET_UP = 'Set up'
SET_UP_TIP = 'Add Video Multitool to “Open with” for video files.'
SET_UP_NAME = 'Set up opening video files with Video Multitool'
OPEN_WITH_WINDOWS_ABOUT = ('Adds Video Multitool to “Open with” for video files. Windows then lets you choose it; '
                           'nothing changes until you do.')
OPEN_WITH_WINDOWS_DONE = ('Set up. To use it: right-click a video › Open with › Choose another app › Video Multitool › '
                          'Always. Set up again if you move this folder.')
OPEN_WITH_MOVED = 'This was set up when the app was in another folder. Press Set up again.'
OPEN_WITH_MAC_ABOUT = 'Adds Video Multitool to “Open with” for video files. Nothing changes until you choose it.'
OPEN_WITH_MAC_DONE = ('Set up. To use it: select a video in Finder, press ⌘I, choose Video Multitool under “Open '
                      'with”, then Change All…. Set up again if you move this folder.')
OPEN_WITH_MAC_REFUSED = 'macOS did not accept the app as a choice for video files ({reason}).'
OPEN_WITH_SETTING_UP = 'Setting up…'
OPEN_WITH_JOB = 'Set up opening video files'
OPEN_WITH_FAILED = 'That did not work: {error}'
OPEN_WITH_REMOVED = 'Removed. Video Multitool is no longer offered in “Open with”. Other apps were not changed.'

# ----- Advanced → Run tests (and app/selftest.py) -----
RUN_TESTS = 'Run tests'
RUN_TESTS_NOTE = ('Check that the app works on this computer. The tests use small videos of their own in a temporary '
                  'folder; your settings and files are never touched.')
TEST = 'Test'
TEST_NOTE = '“App and shared parts” covers the window, file safety and everything the pages have in common.'
TEST_NAME = 'Which tests to run'
SUITE_ALL = 'Everything'
SUITE_SHARED = 'App and shared parts'
BUTTON_DETAILS = 'Details…'
DETAILS_TIP = 'Which tests failed and why, as text you can copy.'
DETAILS_NAME = 'Details of the test results'
TESTING = 'Testing {suite}… Progress is shown in the bottom bar and under Activity.'
TEST_JOB = 'Test: {suite}'
TESTS_PASSED = 'All tests passed: {summary}'
TESTS_CANCELLED = 'Tests cancelled.'
TEST_RESULTS = 'Test results'
CHECK_APP = 'Check the app'            # in the downloaded app, in the place of the tests (app/checkup.py)
CHECK_APP_NOTE = ('Check that everything the app needs works on this computer. It takes a few seconds and uses a small video of '
                  'its own; your files are never touched.')
CHECK_RESULTS = 'Check of the app'
CHECKING = 'Checking the app…'
CHECK_CANCELLED = 'The check was cancelled.'
CHECK_ALL_GOOD = 'Everything works.'
CHECK_PROBLEMS = Plural('{count} problem:', '{count} problems:')
CHECK_DETAILS_TIP = 'What was checked, as text you can copy and send. There are no names of your files or folders in it.'
CHECK_TITLES = {'pages': 'All pages load', 'playing': 'Videos can be played', 'making': 'Videos can be made',
                'room': 'There is room for new files', 'saving': 'Settings can be saved'}
CHECK_PAGES_BROKEN = 'A part of the app is damaged. Download the app again and replace this copy.'
CHECK_PLAYING_BROKEN = 'The part that plays videos is damaged. Download the app again and replace this copy.'
CHECK_MAKING_BROKEN = 'The video engine could not make a small video. Install it again in Settings › Programs.'
CHECK_SAVING_BROKEN = 'The settings cannot be saved right now. Close other programs that may use them, then check again.'
CHECK_FAILED = 'This could not be checked. Open Details, copy everything and send it to whoever helps you with the app.'
TESTS_NOT_INSTALLED = 'The test tools are not installed. Install them with:\npython -m pip install pytest pytest-qt'
UNKNOWN_SUITE = 'Unknown test set: {suite}'
TESTS_STARTING = 'Starting…'
TESTS_PASSED_COUNT = Plural('{count} passed', '{count} passed')
TESTS_FAILED_COUNT = Plural('{count} failed', '{count} failed')
TESTS_FINISHED_IN = 'finished in {seconds}s'
TESTS_NONE = 'No tests were found.'
TESTS_COULD_NOT_RUN = 'The tests could not run (error {code}). Details are under Activity › Log.'
LOG_TESTS_RUNNING = 'Running tests: {suite}'
LOG_TESTS_FINISHED = 'Tests finished: {summary}'

# ----- Advanced → Keyboard shortcuts (the list itself: window_texts.py) -----
SHORTCUTS_SETTING_NOTE = 'Every key you can use, page by page. {key} opens the list from anywhere.'
SHORTCUTS_SHOW = 'Show shortcuts'

# ----- the tray menu -----
TRAY_SHOW = 'Show Video Multitool'
TRAY_QUIT = 'Quit'

# ----- a file the app was replacing when it was stopped (app/lostfiles.py) -----
LOST_TITLE = 'A file is not in its folder'
LOST_SUMMARY = Plural('“{name}” is missing from its folder.', '{count} files are missing from their folders.')
LOST_WHY = ('Video Multitool was stopped (a crash, a power cut…) while it was putting a changed version in place of '
            'the original. The app has moved nothing since; here is where each version is.')
LOST_FILE = ('{name}\n{folder}\n\nOld version, as it was before:\n{old}\n\n'
             'New version, with the changes, under a temporary name:\n{new}')
LOST_OLD_IN_BIN = 'Look in the Recycle Bin (Trash on a Mac)'
LOST_WHAT_NOW = ('To get a file back, rename its new version to the file’s own name, or copy the old version into its '
                 'folder. This message comes back at every start until the file is in its folder again. If you have '
                 'already sorted it out another way, delete the file with the temporary name.')

language.register(__name__)
