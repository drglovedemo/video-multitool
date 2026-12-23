"""Texts of QR codes. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``. Words in braces are filled in by the code."""
from core import language
from core.language import Plural

TITLE = 'QR codes'
DESCRIPTION = 'Make a QR code for a link, a text, a Wi-Fi login or a contact'

# ----- the command line -----
KINDS = {'link': 'Link', 'text': 'Text', 'wifi': 'Wi-Fi', 'contact': 'Contact'}
KIND_TIPS = {'link': 'A web page or an address', 'text': 'Words a phone shows when it reads the code',
             'wifi': 'A phone joins your network by looking at the code', 'contact': 'A phone offers to save a contact'}
FORMATS = {'png': 'PNG', 'svg': 'SVG'}
FORMAT_TIPS = {'png': 'A picture, in the size you choose', 'svg': 'A drawing that stays sharp at any size, for printing'}
SIZE_NAME = 'Picture size'
SIZE_CHOICE = '{size} px'
ANY_SIZE = 'any size'
SAVE = 'Save code'
SAVING = 'Saving…'
NOTHING_YET = 'Fill in the form first'

# ----- the form -----
LINK = 'Link'
LINK_HINT = 'example.com/page'
LINK_OPENS = 'The code opens {url}'
LINK_MAILS = 'The code starts an e-mail to {address}'
TEXT = 'Text'
TEXT_HINT = 'Anything you want the code to hold'
CHARACTERS = Plural('{count} character', '{count} characters')
NETWORK = 'Network name'
PASSWORD = 'Password'
SHOW_PASSWORD = 'Show'
HIDE_PASSWORD = 'Hide'
SECURITY = 'Security'
SECURITIES = {'WPA': 'Usual (WPA)', 'WEP': 'Old (WEP)', 'nopass': 'No password'}
HIDDEN_NETWORK = 'Hidden network'
KEPT_PRIVATE = 'What you type here is not remembered and not written to any log.'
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
REMOVE_LOGO = 'Remove the logo'
LOGO_TITLE = 'Choose a picture for the middle'
PICTURES = 'Pictures'
ALL_FILES = 'All files'
LOGO_IS = 'Logo: {name}'
LOGO_READING = 'Reading the logo…'

# ----- the preview and what is said under it -----
PREVIEW_NAME = 'QR code preview'
EMPTY = 'Your code appears here'
MAKING = 'Making the code…'
READS_BACK = 'Read back: it holds exactly what you typed.'
SAVED = 'Saved as {name}.'
SHOW_FILE = 'Show file'
LIGHT_ON_DARK = 'A light code on a dark background: many phone cameras cannot read it. Swap the two colours.'
WEAK_CONTRAST = 'These two colours are close: some phone cameras will not read the code. Use a darker code or a lighter background.'
DENSE = 'A very dense code: print it large, or shorten what it holds.'
QUIET_ADVICE = 'Try it with your phone before you print many.'

# ----- problems: the form is not finished -----
LINK_SPACES = 'A link has no spaces. For words, choose Text.'
LINK_UNFINISHED = 'Finish the link, such as example.com/page.'
WIFI_NEEDS_NAME = 'Type the network name.'
WIFI_NAME_LONG = 'The network name is too long: 32 characters at most.'
WIFI_WPA_SHORT = 'A WPA password has at least 8 characters.'
WIFI_WPA_LONG = 'A WPA password has at most 63 characters.'
WIFI_NEEDS_PASSWORD = 'Type the password, or choose No password.'
CONTACT_NEEDS_NAME = 'Type a name or a company.'
CONTACT_EMAIL = 'The e-mail address is not finished.'
WEBSITE_SPACES = 'A website address has no spaces.'

# ----- problems: the code cannot be made or saved -----
SAME_COLOURS = 'The two colours are too alike to be read. Use a darker code or a lighter background.'
TOO_MUCH = 'That is too much for one QR code. Shorten it: about {count} plain characters fit.'
TOO_MUCH_LOGO = ('That is too much for a code with a logo. About {count} plain characters fit: shorten it or remove '
                 'the logo.')
UNREADABLE = 'The code could not be read back, so it was not saved. Use a darker code and a lighter background.'
UNREADABLE_LOGO = ('With this logo the code could not be read back, so it was not saved. Remove the logo, change the '
                   'colours or shorten what it holds.')
BAD_LOGO = 'That picture could not be used as a logo. Choose a PNG or JPEG picture.'
UNEXPECTED = 'The code could not be made, and nothing was saved. Try again.'

# ----- jobs, the bottom bar and file names -----
JOB_SAVE = 'Save a QR code'
STATUS_SAVING = 'Saving the QR code.'
FILE_NAMES = {'link': 'QR code, link', 'text': 'QR code, text', 'wifi': 'QR code, Wi-Fi', 'contact': 'QR code, contact'}
FILE_NAME_LINK = 'QR code, {host}'

language.register(__name__)
