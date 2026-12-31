"""Texts for restarting in a new language, a start that failed, the tray menu and originals that are not in their place. English; the
Spanish (Mexico) texts are in ``texts_es_mx.py`` (``core.language``). Words in braces are filled in by the code. The window has its own
texts in ``window_texts.py``, Settings in ``app/settings/``, the setup window and the updates in ``app/setup/texts.py`` and
``app/update/texts.py``; a page's name is the ``title`` of its ``ToolSpec``.
"""
from core import language
from core.language import Plural

# ----- restarting for a new language (Settings → General → Language, the setup window's language step) -----
LANGUAGE_RESTART = 'Restart Video Multitool to use {language}.'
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

# ----- the tray menu -----
TRAY_SHOW = 'Show Video Multitool'
TRAY_QUIT = 'Quit'
TRAY_SMALL = 'Small window'               # the Player's, while something is in its queue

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
