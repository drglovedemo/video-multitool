"""Texts of Library. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Library'
DESCRIPTION = 'Your videos and their details'
EXPLORER = 'Open in Video Multitool’s Library'

# ----- the line at the top -----
SEARCH = 'Search'
SEARCH_NAME = 'Search in titles, shows, file names and folders'
CLEAR_SEARCH = 'Clear the search'
COUNT = Plural('{count} video, {size}', '{count} videos, {size}')
COUNT_OF = Plural('{found} of {count} video', '{found} of {count} videos')
ONLY = {'': 'All videos', 'unsaved': 'Not saved', 'failed': 'Failed', 'no_cover': 'No cover', 'same_title': 'Same title', 'unreadable': 'Unreadable',
        'missing': 'Missing'}
ONLY_NAME = 'Which videos are listed'
ADD_FOLDER = 'Add folder…'
FOLDERS = 'Folders'
FOLDERS_TIP = 'The folders in this list'
SHOW_FOLDER = 'Show folder'
FORGET_FOLDER = 'Remove from the list'
FORGET_TIP = 'The folder and its videos stay as they are'
LOOK_AGAIN = 'Look again'
LOOK_AGAIN_TIP = 'Find new and changed videos'
CHOOSE_FOLDER_TITLE = 'Choose a folder of videos'
MORE = 'More'
MORE_TIP = 'Names, numbers and the list as a file'
TIDY = 'Tidy names…'
NUMBER = 'Number episodes…'
RENAME = 'Rename files…'
SAVE_ALL = Plural('Save {count} edited video', 'Save all {count} edited videos')
SAVE_ALL_NONE = 'Save all edited videos'
SAVE_LIST = 'Save list as CSV'

# ----- nothing to show -----
DROP_HERE = 'Drop a folder of videos here'
CHOOSE_FOLDER = 'Choose folder…'
LOOKING = 'Looking for videos…'
NOTHING_FOUND = 'No video matches “{words}”.'
NONE_OF_THESE = {'unreadable': 'Every video could be read.', 'no_cover': 'Every video has a cover.', 'missing': 'No video is missing.',
                 'unsaved': 'All edits are saved.', 'failed': 'Nothing failed.', 'same_title': 'No two videos have the same title.'}
NO_VIDEOS = 'There are no videos in these folders.'
MISSING_ONE = '“{name}” was not found. Connect its drive and look again.'
MISSING_MORE = '{count} folders were not found: {names}. Connect their drives and look again.'
MISSING_TIP = 'Their videos stay in the list as they were last seen.'
GONE_ONE = '“{name}” is no longer there.'
GONE_MORE = '{count} videos are no longer there: {names}.'
GONE_TIP = 'Deleted, moved or renamed. Under Folders you can remove it from the list.'

# ----- edits a crash cut off -----
LEFT = Plural('The edits of {count} video were not saved last time.', 'The edits of {count} videos were not saved last time.')
BRING_BACK = 'Bring back'
BRING_BACK_TIP = 'Puts them back as unsaved edits'
DISCARD = 'Discard'
LEFT_BEHIND = Plural('{count} video is no longer in the list, so its edits were left out.',
                     '{count} videos are no longer in the list, so their edits were left out.')

# ----- the list -----
COLUMNS = {'cover': 'Cover', 'title': 'Title', 'year': 'Year', 'show': 'Show', 'season': 'Season', 'episode': 'Episode',
           'length': 'Length', 'picture': 'Picture size', 'codec': 'Video type', 'size': 'File size', 'added': 'Added',
           'file': 'File name', 'folder': 'Folder'}
LIST_NAME = 'Videos'
NOT_READ = 'Unreadable'
STATE = {'unsaved': 'Edits not saved', 'failed': 'Could not be saved', 'saved': 'Edited copy'}
WENT_WRONG = 'Something went wrong inside the app. Try Look again. The reason is in Activity, under Log.'
AWAY = 'Missing'
AWAY_TIP = 'Its folder or drive is not there now.'
GONE = '“{name}” is no longer there: it was deleted, moved or renamed.'
GONE_CHOSEN = Plural('{count} of the chosen videos is no longer there.', '{count} of the chosen videos are no longer there.')
AWAY_CHOSEN = Plural('The folder or drive of {count} chosen video is not there now.', 'The folders or drives of {count} chosen videos are not there now.')
FROM_NAME = 'No title: this is the file name'
HAS_COVER = 'Cover'
NO_COVER = 'No cover: this is from the video'
NO_PICTURE = 'This file has sound but no picture.'

# ----- the right-click menu -----
PLAY = 'Play'
EDIT_MENU = 'Edit details…'
SHOW_FILE = 'Show file'
DROP_EDITS = 'Drop edits'
PUT_BACK_MENU = 'Put the old version back…'

# ----- one video -----
CHOOSE_ONE = 'Choose a video.'
SEVERAL = Plural('{count} video chosen, {size}', '{count} videos chosen, {size}')
READING = 'Reading the file…'
NO_DETAILS = 'No details yet'
SHOW_SEASON_EPISODE = '{show}, season {season}, episode {episode}'
SHOW_SEASON = '{show}, season {season}'
SHOW_EPISODE = '{show}, episode {episode}'
SEASON_EPISODE = 'Season {season}, episode {episode}'
ONLY_SEASON = 'Season {season}'
ONLY_EPISODE = 'Episode {episode}'
EDIT = 'Edit details…'
CONVERT = 'Convert…'
CONVERT_TIP = 'Opens Convert with this video'
IS_COPY = 'Edited copy, in “{folder}”'
IS_ORIGINAL = 'The original, without your edits'
USE_ORIGINAL = 'Use original'
USE_ORIGINAL_TIP = 'Play, send and edit the original'
USE_COPY = 'Use edited copy'
PLAYS = {'phone': 'Plays on almost any phone', 'tv': 'Plays on most TVs'}
MAY_NOT_PLAY = {'phone': 'May not play well on a phone', 'tv': 'May not play well on a TV'}
WHY_FILE_PHONE = '{kind} files do not open on every phone.'
WHY_FILE_TV = '{kind} files do not open on every TV.'
WHY_NEW_PHONE = '{codec} plays on newer phones only.'
WHY_NEW_TV = '{codec} plays on newer TVs only.'
WHY_NEWEST_TV = '{codec} plays on the newest TVs only.'
WHY_CODEC_PHONE = 'Phones rarely play {codec}.'
WHY_CODEC_TV = 'TVs of today rarely play {codec}.'
WHY_COLOURS = 'Its colours are stored more finely than most devices can read.'
WHY_4K = 'Its picture is larger than Full HD, which needs a 4K TV.'
WHY_HUGE = 'Its picture is larger than 4K.'
WHY_FAST = 'It has more than 60 frames per second.'
WHY_HDR = 'It has HDR colours: on a screen without HDR they look pale.'
WHY_SOUND_PHONE = 'There may be no sound: phones rarely play {codec}.'
WHY_SOUND_TV = 'There may be no sound: many TVs do not play {codec}.'
VIDEO = 'Video'
SOUND = 'Sound'
SUBTITLES = 'Subtitles'
CHAPTERS = 'Chapters'
NO_SOUND = 'None'
FOLDER = 'Folder'
RATE = '{rate} frames per second'
ABOUT_RATE = 'about {rate} frames per second'
BITS = '{bits}-bit colour'
INTERLACED = 'interlaced'
TURNED = 'turned {degrees}°'
CHANNELS = '{count} channels'
AS_PICTURES = 'as pictures'
MORE_TRACKS = Plural('and {count} more', 'and {count} more')
LANGUAGES = {'en': 'English', 'es': 'Spanish', 'fr': 'French', 'de': 'German', 'it': 'Italian', 'pt': 'Portuguese', 'nl': 'Dutch',
             'ja': 'Japanese', 'ko': 'Korean', 'zh': 'Chinese', 'ru': 'Russian', 'uk': 'Ukrainian', 'pl': 'Polish', 'sv': 'Swedish',
             'nb': 'Norwegian', 'no': 'Norwegian', 'da': 'Danish', 'fi': 'Finnish', 'tr': 'Turkish', 'ar': 'Arabic', 'he': 'Hebrew',
             'hi': 'Hindi', 'cs': 'Czech', 'hu': 'Hungarian', 'ro': 'Romanian', 'el': 'Greek', 'ca': 'Catalan', 'th': 'Thai',
             'vi': 'Vietnamese', 'id': 'Indonesian', 'la': 'Latin'}

# ----- editing -----
FIELDS = {'title': 'Title', 'show': 'Show', 'season': 'Season', 'episode': 'Episode', 'year': 'Year', 'cover': 'Cover'}
ONLY_SOME = '{kind} files can only hold: {fields}.'
CANNOT_HOLD = '{kind} files have no place for this'
CHOOSE_PICTURE = 'Choose picture…'
CHOOSE_PICTURE_TITLE = 'Choose a cover'
CHOOSE_PICTURE_TIP = 'You can also drop a picture on the cover'
PASTE = 'Paste'
PASTE_TIP = 'The picture you copied'
NOTHING_COPIED = 'No picture was copied.'
READING_PICTURE = 'Reading the picture…'
PICTURES = 'Pictures'
TAKE_OUT = 'Remove'
NO_COVER_YET = 'No cover'
COVERS_REPLACED = 'The file has {count} cover pictures. The new one replaces all of them.'
COVERS_OUT = 'The file has {count} cover pictures. All of them are removed.'
CANCEL = 'Cancel'
CANCEL_TIP = 'Drops these edits. Undo brings them back.'
SAVE_COPY = 'Save a copy'
SAVE_COPY_TIP = 'The original stays as it is.'
UPDATE_COPY = 'Update copy'
UPDATE_COPY_TIP = 'Changes only your edited copy. The original stays as it is.'
KEEP_FOLDERS = 'Keep folders'
KEEP_FOLDERS_TIP = 'New copies go into folders named like those of the videos.'
SAVE_ORIGINAL = 'Save to original…'
SAVE_ORIGINAL_TIP = 'Changes the file itself. The old version is kept.'
ORIGINAL_FIRST = 'This is the edited copy. Choose “Use original” first.'
CHANGE_FIRST = 'Change something first'
BUSY = 'Another video is being saved.'
DIFFERENT = 'Varies'
SEVERAL_NOTE = Plural('Goes into {count} video.', 'Goes into all {count} videos.')
LEFT_OUT = Plural('{count} more is missing or unreadable.', '{count} more are missing or unreadable.')
ONE_AT_A_TIME = 'One video at a time'
SAVE_COPIES = Plural('Save {count} copy', 'Save {count} copies')
SAVE_COPIES_TIP = 'The originals stay as they are.'
SAVE_ORIGINALS = 'Save to originals…'
SAVE_ORIGINALS_TIP = 'Changes the files themselves. The old versions are kept.'
BEFORE_FIELD = 'Same box, video before'
NEXT_FIELD = 'Same box, next video'

# ----- saving -----
CONFIRM_TITLE = 'Save to original'
CONFIRM = ('Change “{name}” itself?\n\nIt is changed only if picture and sound stay exactly the same. The old version goes to the {bin}, and you '
           'can put it back here.')
CONFIRM_SEVERAL_TITLE = 'Save to originals'
CONFIRM_SEVERAL = Plural(
    'Change {count} file itself?\n\nIt is changed only if picture and sound stay exactly the same. The old version goes to the {bin}, and you can '
    'put it back here.',
    'Change {count} files themselves?\n\nEach is changed only if picture and sound stay exactly the same. The old versions go to the {bin}, and '
    'you can put each one back here.')
CONFIRM_SEVERAL_YES = 'Change the files'
BINS = {'windows': 'Recycle Bin', 'mac': 'Trash'}
CONFIRM_YES = 'Change the file'
OTHER_NAME = 'This file has a second name on its drive. Under that name the old version stays.'
STOP = 'Stop'
STOPPING = 'Stopping…'
JOB_COPY = 'Save a copy with details'
JOB_ORIGINAL = 'Save details to the original'
JOB_COPIES = 'Save copies with details'
JOB_ORIGINALS = 'Save details to the originals'
JOB_BACK = 'Put the old version back'
JOB_RENAME = 'Rename files'
JOB_LIST = 'Save the list'
JOB_LOOK = 'Look through the library'
WORKING = {'copy': 'Saving a copy', 'original': 'Saving to the original', 'back': 'Putting the old version back'}
WORKING_NOTE = {'copy': 'It is checked before it is kept.', 'original': 'The file changes only once the new version is checked.',
                'back': 'The file changes only once the old version is ready.'}
LINE = {'copy': 'Saving a copy of {name}: {percent}%', 'original': 'Saving to {name}: {percent}%',
        'back': 'Putting back {name}: {percent}%'}
SEVERAL_WORKING = {'copy': 'Saving copies', 'original': 'Saving to the originals', 'rename': 'Renaming files'}
SEVERAL_WORKING_NOTE = {'copy': 'Each is checked before it is kept.', 'original': 'Each file changes only once its new version is checked.',
                        'rename': 'Only files this app made.'}
SEVERAL_AT = '{number} of {count}: {name}'
SEVERAL_LINE = {'copy': 'Saving copies, {number} of {count}: {percent}%', 'original': 'Saving to the originals, {number} of {count}: {percent}%',
                'rename': 'Renaming files, {number} of {count}: {percent}%'}
LINE_READING = 'Reading {done} of {count} videos'
DONE = {'copy': 'Copy saved', 'updated': 'Copy updated', 'original': 'Saved to the original', 'back': 'The old version is back'}
DONE_NOTE = {'copy': '{name}', 'rebuilt': '{name}. Put together again; picture and sound are the same.',
             'bin': 'The old version is in the {bin}.', 'kept': 'The old version is in “{folder}” in your output folder.',
             'back': 'The version with your changes is in the {bin}.'}
FAILED = {'copy': 'No copy was saved', 'original': 'The original was not changed', 'back': 'The old version was not put back',
          'rename': 'No file was renamed'}
SEVERAL_DONE = {'copy': Plural('{count} copy saved', '{count} copies saved'),
                'original': Plural('{count} original changed', '{count} originals changed'),
                'rename': Plural('{count} file renamed', '{count} files renamed')}
SEVERAL_SOME = {'copy': '{done} of {count} copies saved', 'original': '{done} of {count} originals changed', 'rename': '{done} of {count} files renamed'}
SEVERAL_STOPPED = {'copy': 'Stopped. {done} of {count} copies saved.', 'original': 'Stopped. {done} of {count} originals changed.',
                   'rename': 'Stopped. {done} of {count} files renamed.'}
SEVERAL_SAME = Plural('{count} had these details already.', '{count} had these details already.')
SEVERAL_NOT = {'copy': 'Not saved:', 'original': 'Not saved:', 'rename': 'To look at:'}
SEVERAL_FAILED = '{name}: {reason}'
SEVERAL_BIN = 'The old versions are in the {bin}.'
SEVERAL_KEPT = 'Old versions are in “{folder}” in your output folder.'
SEVERAL_OTHER_NAMES = Plural('{count} file also has a second name on its drive. Under that name the old version stays.',
                             '{count} files also have a second name on their drive. Under that name the old version stays.')
STOPPED = {'copy': 'Stopped. No copy was saved.', 'original': 'Stopped. The original was not changed.',
           'back': 'Stopped. Nothing was changed.', 'rename': 'Stopped. No file was renamed.'}
OTHER_FILE = '“{name}” is not the same as when you typed this. Look at it, then save again.'
HAS_COPY = '“{name}” has an edited copy already. Look at it, then save again.'
COPY_AWAY = 'The edited copy of “{name}” is on a drive that is not there. Save again to start from the original.'
TWO_LINES = 'Two lines of the list mean this file, with different edits. Save again to use these.'
CHANGED_HERE = 'You changed this file here on {date}.'
PUT_BACK = 'Put the old version back…'
PUT_BACK_TITLE = 'Put the old version back'
PUT_BACK_CONFIRM = 'Put the old version of “{name}” back?\n\nThe version that is there now goes to the {bin}.'
PUT_BACK_YES = 'Put it back'
CLOSE_TITLE = 'Details not saved'
CLOSE_QUESTION = Plural('The edits of {count} video are not saved. Close anyway?', 'The edits of {count} videos are not saved. Close anyway?')
CLOSE_YES = 'Close without saving'
CLOSE_NO = 'Keep working'

# ----- sending and removing with edits that are not saved -----
UNSAVED_TITLE = 'Edits not saved'
SEND_QUESTION = Plural('The edits of {count} video are not saved.', 'The edits of {count} videos are not saved.')
SEND_SAVE = 'Save edits and send'
SEND_AS_IS = 'Send the saved files'
SEND_WRONG = 'Not sent: “{name}” has an edit that cannot be saved. {reason}'
SEND_NOT = 'Not sent: not all edits could be saved.'
REMOVE_QUESTION = Plural('The edits of {count} video in “{name}” are not saved. Remove it from the list and drop them?',
                         'The edits of {count} videos in “{name}” are not saved. Remove it from the list and drop them?')
REMOVE_YES = 'Remove and drop edits'

# ----- the windows for names -----
BEFORE = 'Now'
AFTER = 'New'
FILE = 'File'
CHANGES_LIST = 'What changes'
LOOKING_AT = 'Reading…'
NOTHING_TO_CHANGE = 'Nothing to change'
TICK_ALL = 'All'
TICK_NONE = 'None'
APPLY = Plural('Change {count} video', 'Change {count} videos')
APPLY_NONE = 'Change'
NOT_SAVED_NOTE = 'These become edits. No file changes until you save.'
FIELD_IS = '{field}: {value}'
SEASON_AND_EPISODE = 'S{season:0>2}E{episode:0>2}'
EMPTY = 'empty'
TIDY_TITLE = 'Tidy names'
TIDY_CLEAN = 'Clean titles'
TIDY_CLEAN_TIP = 'Takes out “1080p”, “WEB-DL”, “(Official Video)” and the like'
TIDY_FILL = 'Fill in from file names'
TIDY_FILL_TIP = 'Only where a detail is empty'
FIND = 'Find'
REPLACE = 'Replace with'
WHERE = 'Where'
WHERE_NAMES = {'both': 'Title and show', 'title': 'Title', 'show': 'Show'}
GUESS = 'A guess: look at it first'
NUMBER_TITLE = 'Number episodes'
NUMBER_FROM = 'First number'
NUMBER_NOTE = 'In the order of the list.'
NUMBER_LEFT_OUT = Plural('{count} file has no place for an episode.', '{count} files have no place for an episode.')
RENAME_TITLE = 'Rename files'
RENAME_HOW = 'Name'
RENAME_PATTERNS = {'episode': 'Show - S01E02 - Title', 'film': 'Title (Year)', 'title': 'Title'}
RENAME_NOTE = 'Only files this app made. Your own files keep their names.'
RENAME_APPLY = Plural('Rename {count} file', 'Rename {count} files')
RENAME_NONE = 'Rename'
STAYS_ORIGINAL = 'Your own file: it keeps its name'
STAYS_BACKUP = 'A safety copy: it keeps its name'
STAYS_CHANGED = 'Changed by another program: it keeps its name'
STAYS_GONE = 'No longer there'
STAYS_UNSAVED = 'Save its edits first'
STAYS_MISSING = 'Missing: {fields}'
STAYS_NAMED = 'Has this name already'
STAYS_TWICE = 'Is in the list above'
STAYS_IN_USE = 'Open in another program: close it there and try again'
STAYS_BOTH = 'Open in another program, so the old name is still there too'

# ----- the list as a file -----
CSV_NAME = 'Library list.csv'
CSV_SAVED = 'Saved “{name}” in the folder Library.'
CSV_COLUMNS = {'title': 'Title', 'show': 'Show', 'season': 'Season', 'episode': 'Episode', 'year': 'Year', 'length': 'Length',
               'picture': 'Picture size', 'codec': 'Video type', 'size': 'Size in bytes', 'added': 'Added', 'state': 'State', 'file': 'File name',
               'folder': 'Folder'}

language.register(__name__)
