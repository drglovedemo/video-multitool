"""Texts of Settings, Advanced, with those of its tests (``app/selftest.py``) and of the check of a downloaded copy (``app/checkup.py``).
The WORDS are what else people may type to find a row; they are never shown."""
from core import language
from core.language import Plural

# ----- the programs -----
PROGRAMS = 'Video engine (ffmpeg)'
PROGRAMS_WORDS = 'ffmpeg ffprobe programs install update download path missing'
BUTTON_CHECK_AGAIN = 'Check again'
CHECK_AGAIN_NAME = 'Check the programs again'
PATH_NAME = 'Where {name} is'
PATH_PLACEHOLDER = 'Found automatically'
# A program that is not found, in its own row (where the row's buttons are right there)
NOT_FOUND_INSTALL = 'Not found. Click {install}, or choose its file with {browse}'
NOT_FOUND_BROWSE = 'Not found. Install it, then choose its file with {browse}'
PATH_TIP = 'Leave empty to use the installed copy.'
BUTTON_BROWSE = 'Browse…'
BROWSE_NAME = 'Choose the file of {name}'
LOCATE = 'Choose the file of {name}'                             # the file window's title
FILTER_PROGRAMS = 'Programs (*.exe)'
FILTER_ALL = 'All files (*)'
CHECKING = 'Checking…'
CHECKING_NAME = '{name}: checking'
FOUND_NAME = '{name}: found, {text}'
PROBLEM_NAME = '{name}: problem: {text}'
PROGRAMS_MISSING = 'Missing, or it does not start'
PROGRAMS_ALL_FOUND = 'Installed'

# ----- how many at once -----
VIDEOS_AT_ONCE = 'Videos at once'
VIDEOS_AT_ONCE_NOTE = 'Two are rarely faster than one, and the computer gets slower to use.'
VIDEOS_AT_ONCE_WORDS = 'parallel simultaneous same time speed threads processor'
AUTOMATIC = 'Automatic ({count})'

# ----- the line in the overview -----
NOW_FOUND = 'Video engine installed'
NOW_MISSING = Plural('{names} missing, or it does not start', '{names} missing, or they do not start')
NOW_AT_ONCE = Plural('{count} video at once', '{count} videos at once')

# ----- Run tests (and app/selftest.py) -----
RUN_TESTS = 'Run tests'
RUN_TESTS_NOTE = 'Your settings and files are never touched.'
TESTS_WORDS = 'check self-test diagnose problem works broken'
TEST = 'Test'
TEST_NAME = 'Which tests to run'
SUITE_ALL = 'Everything'
SUITE_SHARED = 'App and shared parts'
BUTTON_DETAILS = 'Details…'
DETAILS_TIP = 'Which tests failed and why.'
DETAILS_NAME = 'Details of the test results'
TESTING = 'Testing {suite}… Activity shows how far it is.'
TEST_JOB = 'Test: {suite}'
TESTS_PASSED = 'All tests passed: {summary}'
TESTS_CANCELLED = 'Tests cancelled.'
TEST_RESULTS = 'Test results'
CHECK_APP = 'Check the app'            # in the downloaded app, in the place of the tests (app/checkup.py)
CHECK_APP_NOTE = 'It takes a few seconds. Your files are never touched.'
CHECK_RESULTS = 'Check of the app'
CHECKING_APP = 'Checking the app…'
CHECK_CANCELLED = 'The check was cancelled.'
CHECK_ALL_GOOD = 'Everything works.'
CHECK_PROBLEMS = Plural('{count} problem:', '{count} problems:')
CHECK_DETAILS_TIP = 'What was checked, to copy and send. No names of your files or folders are in it.'
CHECK_TITLES = {'pages': 'All pages load', 'playing': 'Videos can be played', 'making': 'Videos can be made',
                'room': 'There is room for new files', 'saving': 'Settings can be saved'}
CHECK_PAGES_BROKEN = 'A part of the app is damaged. Download the app again and replace this copy.'
CHECK_PLAYING_BROKEN = 'The part that plays videos is damaged. Download the app again and replace this copy.'
CHECK_MAKING_BROKEN = 'The video engine could not make a small video. Install it again in Settings › Advanced.'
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

language.register(__name__)
