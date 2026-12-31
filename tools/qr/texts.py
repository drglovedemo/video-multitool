"""Texts of QR codes. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'QR codes'
DESCRIPTION = 'QR codes for links, text, Wi-Fi and contacts'

# ----- the command line -----
KINDS = {'link': 'Link', 'text': 'Text', 'wifi': 'Wi-Fi', 'contact': 'Contact'}
KIND_TIPS = {'link': 'Opens a web page', 'text': 'Shows your words', 'wifi': 'Joins your Wi-Fi',
             'contact': 'Saves a contact'}
FORMATS = {'png': 'PNG', 'svg': 'SVG'}
FORMAT_TIPS = {'png': 'Picture in the size you choose', 'svg': 'Sharp at any size, for printing'}
SIZE_NAME = 'Picture size'
SIZE_CHOICE = '{size} px'
ANY_SIZE = 'any size'
SAVE = 'Save code'
SAVING = 'Saving…'
NOTHING_YET = 'Fill in the form'

# ----- the form -----
LINK = 'Link'
LINK_HINT = 'example.com/page'
LINK_OPENS = 'Opens {url}'
LINK_MAILS = 'New e-mail to {address}'
TEXT = 'Text'
TEXT_HINT = 'Type or paste your text'
CHARACTERS = Plural('{count} character', '{count} characters')
NETWORK = 'Network name'
PASSWORD = 'Password'
SHOW_PASSWORD = 'Show'
HIDE_PASSWORD = 'Hide'
SECURITY = 'Security'
SECURITIES = {'WPA': 'Usual (WPA)', 'WEP': 'Old (WEP)', 'nopass': 'No password'}
HIDDEN_NETWORK = 'Hidden network'
KEPT_PRIVATE = 'What you type is not remembered or logged.'
FIRST_NAME = 'First name'
LAST_NAME = 'Last name'
PHONE = 'Phone'
EMAIL = 'E-mail'
COMPANY = 'Company'
WEBSITE = 'Website'
ADDRESS = 'Address'
NOTE = 'Note'

# ----- the look -----
CODE_COLOUR = 'Code'
BACKGROUND = 'Background'
CHOOSE_CODE_COLOUR = 'Colour of the code'
CHOOSE_BACKGROUND = 'Background colour'
COLOUR_NAME = '{what}: {colour}'
BLACK_WHITE = 'Black and white'
ADD_LOGO = 'Add logo…'
REMOVE_LOGO = 'Remove logo'
LOGO_TITLE = 'Choose a logo'
PICTURES = 'Pictures'
ALL_FILES = 'All files'
LOGO_IS = 'Logo: {name}'
LOGO_READING = 'Reading the logo…'

# ----- the preview and what is said under it -----
PREVIEW_NAME = 'QR code preview'
EMPTY = 'Your code appears here'
MAKING = 'Making the code…'
READS_BACK = 'Checked: the code reads correctly.'
SAVED = 'Saved as {name}.'
LIGHT_ON_DARK = 'Many phones cannot read light on dark. Swap the colours.'
WEAK_CONTRAST = 'Close colours: some phones may not read it.'
DENSE = 'Very dense: print it large or shorten it.'
QUIET_ADVICE = 'Try it on your phone before printing.'

# ----- problems: the form is not finished -----
LINK_SPACES = 'No spaces in links. For words, choose Text.'
LINK_UNFINISHED = 'Finish the link, like example.com.'
WIFI_NEEDS_NAME = 'Type the network name.'
WIFI_NAME_LONG = 'Network name: 32 characters at most.'
WIFI_WPA_SHORT = 'WPA password: at least 8 characters.'
WIFI_WPA_LONG = 'WPA password: at most 63 characters.'
WIFI_NEEDS_PASSWORD = 'Type the password, or choose No password.'
CONTACT_NEEDS_NAME = 'Type a name or a company.'
CONTACT_EMAIL = 'Finish the e-mail address.'
WEBSITE_SPACES = 'A website address has no spaces.'

# ----- problems: the code cannot be made or saved -----
SAME_COLOURS = 'Colours too alike. Darken the code or lighten the background.'
TOO_MUCH = 'Too long: about {count} plain characters fit.'
TOO_MUCH_LOGO = 'Too long with a logo: about {count} fit. Shorten it or remove the logo.'
UNREADABLE = 'Not saved: the code could not be read. Darken it or lighten the background.'
UNREADABLE_LOGO = 'Not saved: unreadable with this logo. Remove it, change colours or shorten the content.'
BAD_LOGO = 'Not usable as a logo. Choose a PNG or JPG.'
UNEXPECTED = 'Could not make the code. Nothing was saved.'

# ----- jobs, the bottom bar and file names -----
JOB_SAVE = 'Save QR code'
STATUS_SAVING = 'Saving QR code.'
FILE_NAMES = {'link': 'QR code, link', 'text': 'QR code, text', 'wifi': 'QR code, Wi-Fi', 'contact': 'QR code, contact'}
FILE_NAME_LINK = 'QR code, {host}'

language.register(__name__)
