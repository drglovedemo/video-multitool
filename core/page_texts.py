"""Texts of the parts that every page shares: what was handed to it (core/intake.py), the line after saving (core/result.py), files
copied and pasted (core/clipboard.py), an empty page (core/emptypage.py) and Undo (core/history.py). English; Spanish in
``page_texts_es_mx.py``."""
from . import language
from .language import Plural

# ----- core.intake: {wanted} is one of WANTED, or several of them joined by AND or NOR -----
WANTED = {'image': 'pictures', 'video': 'videos', 'audio': 'music', 'subtitles': 'subtitle files', 'playlist': 'playlists'}
AND = '{first} and {last}'
NOR = '{first} or {last}'
LEFT_OUT_ONE = {'image': '“{name}” is a picture, so it was left out: this page takes {wanted}.',
                'video': '“{name}” is a video, so it was left out: this page takes {wanted}.',
                'audio': '“{name}” is a sound file, so it was left out: this page takes {wanted}.',
                'subtitles': '“{name}” is a subtitle file, so it was left out: this page takes {wanted}.',
                'playlist': '“{name}” is only a list of files, so it was left out: this page takes {wanted}.',
                'other': '“{name}” was left out: this page takes {wanted}.'}
LEFT_OUT = Plural('{count} file was left out: this page takes {wanted}.', '{count} files were left out: this page takes {wanted}.')
NONE_THERE = 'Nothing was added: there are no {wanted} there.'

# ----- core.result: after saving -----
SHOW_FILE = 'Show file'
OPEN_FOLDER = 'Open folder'                         # several files were made
SHOW_SHORT = 'Show'                                 # in a narrow column
FOLDER_SHORT = 'Folder'
PLAY = 'Play'
PLAY_TIP = 'Watch it in the Player.'
COPY = 'Copy'
COPY_TIP = 'Copy the file. Then paste it into a chat, an e-mail or a folder with {keys}.'
COPIED = 'Copied'
COPIED_SAID = Plural('The file is copied. Paste it into a chat, an e-mail or a folder with {keys}.',
                     '{count} files are copied. Paste them into a chat, an e-mail or a folder with {keys}.')
SEND_TO = 'Send to'
SEND_ALL = 'Send all to… ({count})'                  # the results of a whole list
SEND_CHOSEN = 'Send selected to… ({count})'

# ----- core.clipboard -----
PASTE = 'Paste files copied in another window'      # in the list of shortcuts (F1)
NOTHING_TO_PASTE = 'There is no file to paste. Copy one first, for example in {manager}.'

# ----- core.volume: how loud the app is heard -----
VOLUME = 'Volume'
MUTE = 'Sound off'
UNMUTE = 'Sound on'
MUTED = 'Muted'
LISTENING_VOLUME = 'Listening volume'               # on a page that makes files
ONLY_HEARD = 'Only for listening: the file does not change.'
NOTHING_TO_HEAR = 'There is no sound to hear.'
LISTEN_MUTE = 'Sound off, only for listening'       # in the list of shortcuts (F1)
LISTEN_LOUDER = 'Louder, only for listening'
LISTEN_QUIETER = 'Quieter, only for listening'

# ----- undo and redo -----
UNDO = 'Undo'
REDO = 'Redo'
SELECT_ALL = 'Select all in the list'

language.register(__name__)
