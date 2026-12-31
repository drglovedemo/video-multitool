"""Texts of Settings, Files. The WORDS are what else people may type to find a row; they are never shown."""
from core import language
from core.language import Plural

OUTPUT_FOLDER = 'Output folder'
OUTPUT_FOLDER_NOTE = 'New files go here. Your originals stay as they are, unless you choose otherwise on a page.'
OUTPUT_FOLDER_WORDS = 'save location directory path destination where results'
BUTTON_OPEN = 'Open'
OPEN_NAME = 'Open the output folder'
BUTTON_CHOOSE = 'Choose…'
CHOOSE_NAME = 'Choose the output folder'             # also the folder window's title
CHECKING = 'Checking…'
OUTPUT_PROBLEM = '{problem} The output folder is still {folder}.'
OUTPUT_CHANGED = 'New files go here now. Files already made stay where they are, and running jobs finish in the old folder.'
LOG_OUTPUT_SET = 'Output folder changed.'
KEEP_DATE = "Give new files the original's date"
KEEP_DATE_NOTE = 'Off: they get today’s date, as they always do from “Remove private info”.'
KEEP_DATE_WORDS = 'day time modified created sort keep'
CREATED = 'Files created in this output folder'
CREATED_WORDS = 'history list made results'
CREATED_COLUMNS = ('Time', 'Kind', 'File (inside the output folder)', 'From')
CREATED_TIP = 'Double-click a file to show it in {manager}.'
CREATED_EMPTY = 'Nothing yet.'
CREATED_NONE = 'None yet'
CREATED_COUNT = Plural('{count} file', '{count} files, newest first')
BUTTON_REFRESH = 'Refresh'
REFRESH_NAME = 'Refresh the list of created files'
NOW_KEEP_DATE = 'original dates'

language.register(__name__)
