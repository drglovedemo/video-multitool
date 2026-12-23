"""Texts of Library. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'Library'
DESCRIPTION = 'Your folders of videos: what is in each file, and its details'

# ----- the line at the top -----
SEARCH = 'Search'
SEARCH_NAME = 'Search in titles, shows, file names and folders'
CLEAR_SEARCH = 'Clear the search'
COUNT = Plural('{count} video, {size}', '{count} videos, {size}')
COUNT_OF = Plural('{found} of {count} video', '{found} of {count} videos')
ADD_FOLDER = 'Add folder…'
FOLDERS = 'Folders'
FOLDERS_TIP = 'The folders in this list'
SHOW_FOLDER = 'Show folder'
FORGET_FOLDER = 'Take off the list'
FORGET_TIP = 'The folder and its videos stay as they are'
LOOK_AGAIN = 'Look again'
LOOK_AGAIN_TIP = 'Look for new, changed and removed videos'
CHOOSE_FOLDER_TITLE = 'Choose a folder of videos'

# ----- nothing to show -----
DROP_HERE = 'Drop a folder of videos here'
CHOOSE_FOLDER = 'Choose folder…'
LOOKING = 'Looking for videos…'
NOTHING_FOUND = 'No video matches “{words}”.'
NO_VIDEOS = 'There are no videos in these folders.'
MISSING_ONE = '“{name}” was not found. Connect its drive and look again.'
MISSING_MORE = '{count} folders were not found: {names}. Connect their drives and look again.'
MISSING_TIP = 'Their videos stay in the list as they were last seen.'

# ----- the list -----
COLUMNS = {'cover': 'Cover', 'title': 'Title', 'year': 'Year', 'show': 'Show', 'season': 'Season', 'episode': 'Episode',
           'length': 'Length', 'codec': 'Codec', 'size': 'Size', 'file': 'File name', 'folder': 'Folder'}
LIST_NAME = 'Videos'
NOT_READ = 'Unreadable'
AWAY = 'Missing'
AWAY_TIP = 'This folder or drive is not there now.'
FROM_NAME = 'The file has no title; this is its file name.'
HAS_COVER = 'The cover in the file'
NO_COVER = 'The file has no cover; this is a picture from the video.'
NO_PICTURE = 'This file has sound but no picture.'

# ----- the right-click menu -----
EDIT_MENU = 'Edit details…'
SHOW_FILE = 'Show file'
PUT_BACK_MENU = 'Put the old version back…'

# ----- one video -----
CHOOSE_ONE = 'Choose a video to see what is in it.'
SEVERAL = Plural('{count} video chosen, {size}', '{count} videos chosen, {size}')
READING = 'Reading the file…'
NO_DETAILS = 'No title, year or show in this file yet.'
SHOW_SEASON_EPISODE = '{show}, season {season}, episode {episode}'
SHOW_SEASON = '{show}, season {season}'
SHOW_EPISODE = '{show}, episode {episode}'
SEASON_EPISODE = 'Season {season}, episode {episode}'
ONLY_SEASON = 'Season {season}'
ONLY_EPISODE = 'Episode {episode}'
EDIT = 'Edit details…'
CONVERT = 'Convert…'
CONVERT_TIP = 'Opens Convert with this video in its list'
PLAYS = {'phone': 'Plays on practically any phone', 'tv': 'Plays from a USB stick on most TVs'}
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
WHY_HDR = 'It is HDR: on a screen without HDR the colours look pale.'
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
PICTURES = 'Pictures'
TAKE_OUT = 'Take out'
NO_COVER_YET = 'No cover'
COVERS_REPLACED = 'The file has {count} cover pictures. The new one replaces all of them.'
COVERS_OUT = 'The file has {count} cover pictures. All of them are taken out.'
CANCEL = 'Cancel'
SAVE_COPY = 'Save a copy'
SAVE_COPY_TIP = 'A new file in the folder Library of your output folder. The original stays as it is.'
SAVE_ORIGINAL = 'Save to original…'
SAVE_ORIGINAL_TIP = 'Changes the file itself, after proving that picture and sound stay the same. The old version is kept.'
CHANGE_FIRST = 'Change something first'
BUSY = 'Another video is being saved. Wait until it is done.'

# ----- saving -----
CONFIRM_TITLE = 'Save to original'
CONFIRM = ('Change “{name}” itself?\n\nFirst the new version is compared with the original. Only when picture and sound are exactly the '
           'same does it take its place. The old version goes to the {bin}, and you can put it back here.\n\n'
           'A large file is read several times, so it can take some minutes.')
BINS = {'windows': 'Recycle Bin', 'mac': 'Trash'}
CONFIRM_YES = 'Change the file'
OTHER_NAME = 'This file also has another name on the drive (a hard link). Under that name the old version stays.'
STOP = 'Stop'
STOPPING = 'Stopping…'
JOB_COPY = 'Save a copy with details'
JOB_ORIGINAL = 'Save details to the original'
JOB_BACK = 'Put the old version back'
JOB_LOOK = 'Look through the library'
WORKING = {'copy': 'Saving a copy', 'original': 'Saving to the original', 'back': 'Putting the old version back'}
WORKING_NOTE = {'copy': 'The copy is compared with the original before it is kept.',
                'original': 'The file stays as it is until the new version is proven to have the same picture and sound.',
                'back': 'The file stays as it is until the old version is ready.'}
LINE = {'copy': 'Saving a copy of {name}: {percent}%', 'original': 'Saving to {name}: {percent}%',
        'back': 'Putting back {name}: {percent}%'}
LINE_READING = 'Reading {done} of {count} videos'
DONE = {'copy': 'Copy saved in the folder Library', 'original': 'Saved to the original', 'back': 'The old version is back'}
DONE_NOTE = {'copy': '{name}', 'rebuilt': '{name}. The file was put together anew; picture and sound are the same.',
             'bin': 'The old version is in the {bin}.', 'kept': 'The old version is in “{folder}” in your output folder.',
             'back': 'The version with your changes is in the {bin}.'}
FAILED = {'copy': 'No copy was saved', 'original': 'The original was not changed', 'back': 'The old version was not put back'}
STOPPED = {'copy': 'Stopped. No copy was saved.', 'original': 'Stopped. The original was not changed.',
           'back': 'Stopped. Nothing was changed.'}
CHANGED_HERE = 'You changed this file here on {date}.'
PUT_BACK = 'Put the old version back…'
PUT_BACK_TITLE = 'Put the old version back'
PUT_BACK_CONFIRM = 'Put the old version of “{name}” back?\n\nThe version that is there now goes to the {bin}.'
PUT_BACK_YES = 'Put it back'
CLOSE_TITLE = 'Details not saved'
CLOSE_QUESTION = Plural('You changed the details of {count} video and did not save them. Close anyway?',
                        'You changed the details of {count} videos and did not save them. Close anyway?')
CLOSE_YES = 'Close without saving'
CLOSE_NO = 'Keep working'

language.register(__name__)
