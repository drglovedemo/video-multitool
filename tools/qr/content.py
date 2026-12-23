"""What goes into a code, for each kind, and what is still missing in the form. No Qt.

The text for Wi-Fi logins and contacts is built here, not by the drawing library: it has to be escaped exactly. Passwords and
contact details are kept out of every ``repr``, so they cannot turn up in an error or a log.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from . import texts

LINK, TEXT, WIFI, CONTACT = 'link', 'text', 'wifi', 'contact'
KINDS = (LINK, TEXT, WIFI, CONTACT)
SECURITIES = ('WPA', 'WEP', 'nopass')
SSID_BYTES = 32                     # the most a network name can hold (Wi-Fi's own limit)
WPA_SHORTEST, WPA_LONGEST = 8, 63   # or exactly 64 hex digits (a key given as it is)
# Schemes written without "//" that phones know.
_BARE_SCHEMES = ('mailto', 'tel', 'sms', 'smsto', 'geo', 'facetime', 'bitcoin', 'magnet', 'skype')


def _secret():
    return field(default='', repr=False)


@dataclass(frozen=True)
class Wifi:
    name: str = ''
    password: str = _secret()
    security: str = 'WPA'
    hidden: bool = False


@dataclass(frozen=True)
class Contact:
    first: str = _secret()
    last: str = _secret()
    phone: str = _secret()
    email: str = _secret()
    company: str = _secret()
    website: str = _secret()
    address: str = _secret()
    note: str = _secret()


@dataclass(frozen=True)
class Content:
    """``payload``: what the code holds ('' while there is none). ``problem``: what is missing, in the person's words.
    ``empty``: nothing was typed yet. ``note``: what the code will do, where that is not exactly what was typed.
    ``host``: the site of a link, for the file's name."""
    payload: str = field(default='', repr=False)
    problem: str = ''
    empty: bool = False
    note: str = field(default='', repr=False)
    host: str = field(default='', repr=False)

    @property
    def ready(self) -> bool:
        return bool(self.payload)


EMPTY = Content(empty=True)


def build(kind: str, data) -> Content:
    """``data``: a str for a link or a text, a ``Wifi``, a ``Contact``."""
    return {LINK: _link, TEXT: _text, WIFI: _wifi, CONTACT: _contact}[kind](data)


def _text(text: str) -> Content:
    return Content(payload=text) if text.strip() else EMPTY


def _link(typed: str) -> Content:
    link = typed.strip()
    if not link:
        return EMPTY
    if any(part.isspace() for part in link):
        return Content(problem=texts.LINK_SPACES)
    scheme = re.match(r'([A-Za-z][A-Za-z0-9+.\-]*):', link)
    if scheme and (link[scheme.end():].startswith('//') or scheme[1].lower() in _BARE_SCHEMES):
        if not link[scheme.end():].strip('/'):
            return Content(problem=texts.LINK_UNFINISHED)
        if scheme[1].lower() in ('http', 'https'):
            host = _host(link)
            return Content(payload=link, host=host) if host else Content(problem=texts.LINK_UNFINISHED)
        return Content(payload=link)
    if re.fullmatch(r'[^@/?#]+@[^@/?#]+\.[^@/?#.]+', link):           # an e-mail address on its own
        return Content(payload=f'mailto:{link}', note=texts.LINK_MAILS.format(address=link))
    first = re.split(r'[/?#]', link, maxsplit=1)[0]
    name = first.rsplit(':', 1)[0] if re.search(r':\d+$', first) else first       # a port
    if not re.fullmatch(r'[^\s.@:]+(\.[^\s.@:]+)+', name):
        return Content(problem=texts.LINK_UNFINISHED)
    full = f'https://{link}'
    return Content(payload=full, note=texts.LINK_OPENS.format(url=full), host=_host(full))


def _host(link: str) -> str:
    try:
        return urlsplit(link).hostname or ''
    except ValueError:                  # a broken address in brackets
        return ''


def _wifi_escape(text: str) -> str:
    return re.sub(r'([\\;,:"])', r'\\\1', text)


def _wifi(wifi: Wifi) -> Content:
    if not wifi.name and not (wifi.password and wifi.security != 'nopass'):
        return EMPTY
    if not wifi.name:
        return Content(problem=texts.WIFI_NEEDS_NAME)
    if len(wifi.name.encode('utf-8')) > SSID_BYTES:
        return Content(problem=texts.WIFI_NAME_LONG)
    secured = wifi.security != 'nopass'
    if wifi.security == 'WPA':
        if len(wifi.password) < WPA_SHORTEST:
            return Content(problem=texts.WIFI_WPA_SHORT if wifi.password else texts.WIFI_NEEDS_PASSWORD)
        if len(wifi.password) > WPA_LONGEST and not re.fullmatch(r'[0-9A-Fa-f]{64}', wifi.password):
            return Content(problem=texts.WIFI_WPA_LONG)
    elif secured and not wifi.password:
        return Content(problem=texts.WIFI_NEEDS_PASSWORD)
    parts = [f'T:{wifi.security}', f'S:{_wifi_escape(wifi.name)}']
    if secured:
        parts.append(f'P:{_wifi_escape(wifi.password)}')
    if wifi.hidden:
        parts.append('H:true')
    return Content(payload='WIFI:' + ''.join(f'{part};' for part in parts) + ';')


def _card_escape(text: str) -> str:
    """vCard 3.0 (RFC 2426): backslash, comma, semicolon and line breaks."""
    text = text.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,')
    return re.sub(r'\r\n|\r|\n', r'\\n', text)


def _one_line(text: str) -> str:
    return re.sub(r'\s*[\r\n]+\s*', ' ', text).strip()


def _contact(contact: Contact) -> Content:
    first, last, phone, email, company, website, address = (
        _one_line(value) for value in (contact.first, contact.last, contact.phone, contact.email, contact.company,
                                       contact.website, contact.address))
    note = contact.note.strip()
    if not any((first, last, phone, email, company, website, address, note)):
        return EMPTY
    if not (first or last or company):
        return Content(problem=texts.CONTACT_NEEDS_NAME)
    if email and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        return Content(problem=texts.CONTACT_EMAIL)
    if website and ' ' in website:
        return Content(problem=texts.WEBSITE_SPACES)
    e = _card_escape
    shown = ' '.join(part for part in (first, last) if part) or company
    lines = ['BEGIN:VCARD', 'VERSION:3.0', f'N:{e(last)};{e(first)};;;', f'FN:{e(shown)}']
    lines += [f'ORG:{e(company)}'] if company else []
    lines += [f'TEL;TYPE=CELL:{e(phone)}'] if phone else []
    lines += [f'EMAIL;TYPE=INTERNET:{e(email)}'] if email else []
    lines += [f'URL:{website}'] if website else []                     # an address is not escaped
    lines += [f'ADR;TYPE=HOME:;;{e(address)};;;;'] if address else []
    lines += [f'NOTE:{e(note)}'] if note else []
    return Content(payload='\r\n'.join(lines + ['END:VCARD']))
