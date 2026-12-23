"""What goes into a code: the exact text of each kind, and what the form says while something is missing. All names,
passwords and contacts are invented."""
import pytest

from tools.qr import content, texts
from tools.qr.content import Contact, Wifi, build


def payload(kind, data) -> str:
    made = build(kind, data)
    assert made.ready and not made.problem and not made.empty, made.problem
    return made.payload


@pytest.mark.parametrize('kind, data', [('link', ''), ('link', '   '), ('text', ''), ('text', ' \n '), ('wifi', Wifi()),
                                        ('wifi', Wifi(password='left-behind', security='nopass')), ('contact', Contact()),
                                        ('contact', Contact(first=' ', note='\n'))])
def test_an_untouched_form_is_empty_not_wrong(kind, data):
    made = build(kind, data)
    assert made.empty and not made.ready and not made.problem


@pytest.mark.parametrize('typed, meant', [
    ('https://example.com/a?b=1&c=ñ', 'https://example.com/a?b=1&c=ñ'), ('  http://example.com  ', 'http://example.com'),
    ('HTTPS://example.com', 'HTTPS://example.com'), ('example.com', 'https://example.com'),
    ('example.com/menu#top', 'https://example.com/menu#top'), ('example.com:8080/x', 'https://example.com:8080/x'),
    ('192.168.0.1/index', 'https://192.168.0.1/index'), ('mailto:ana@example.com', 'mailto:ana@example.com'),
    ('ana@example.com', 'mailto:ana@example.com'), ('tel:+525500000000', 'tel:+525500000000'),
    ('ftp://example.com/f', 'ftp://example.com/f')])
def test_a_link_is_kept_or_completed(typed, meant):
    assert payload('link', typed) == meant


def test_a_completed_link_says_what_it_will_open():
    made = build('link', 'example.com/menu')
    assert made.note == texts.LINK_OPENS.format(url='https://example.com/menu') and made.host == 'example.com'
    assert build('link', 'https://example.com').note == ''


@pytest.mark.parametrize('typed, problem', [
    ('my page', 'LINK_SPACES'), ('example', 'LINK_UNFINISHED'), ('example.', 'LINK_UNFINISHED'), ('http://', 'LINK_UNFINISHED'),
    ('https:///x', 'LINK_UNFINISHED'), ('mailto:', 'LINK_UNFINISHED'), ('http://[oops', 'LINK_UNFINISHED')])
def test_an_unfinished_link_says_why(typed, problem):
    made = build('link', typed)
    assert made.problem == getattr(texts, problem) and not made.ready


def test_a_text_is_kept_exactly():
    words = '  Línea 1\nline 2\twith "quotes", a \\ and ; 😀 日本語  '
    assert payload('text', words) == words


def test_a_wifi_login_is_escaped():
    made = payload('wifi', Wifi(name='Red;de,la:"casa"\\', password='p;a,s:s"w\\ord', security='WPA'))
    assert made == 'WIFI:T:WPA;S:Red\\;de\\,la\\:\\"casa\\"\\\\;P:p\\;a\\,s\\:s\\"w\\\\ord;;'


def test_wifi_without_a_password_and_hidden():
    assert payload('wifi', Wifi(name='Café abierto', security='nopass', password='ignored')) == \
        'WIFI:T:nopass;S:Café abierto;;'
    assert payload('wifi', Wifi(name='Oculta', password='abcde', security='WEP', hidden=True)) == \
        'WIFI:T:WEP;S:Oculta;P:abcde;H:true;;'


@pytest.mark.parametrize('wifi, problem', [
    (Wifi(password='abcdefgh'), 'WIFI_NEEDS_NAME'), (Wifi(name='x' * 33, password='abcdefgh'), 'WIFI_NAME_LONG'),
    (Wifi(name='ñ' * 17, password='abcdefgh'), 'WIFI_NAME_LONG'), (Wifi(name='Casa'), 'WIFI_NEEDS_PASSWORD'),
    (Wifi(name='Casa', security='WEP'), 'WIFI_NEEDS_PASSWORD'), (Wifi(name='Casa', password='short'), 'WIFI_WPA_SHORT'),
    (Wifi(name='Casa', password='x' * 64), 'WIFI_WPA_LONG')])
def test_wifi_problems(wifi, problem):
    assert build('wifi', wifi).problem == getattr(texts, problem)


def test_the_longest_wpa_passwords_are_taken():
    assert payload('wifi', Wifi(name='Casa', password='x' * 63))
    assert payload('wifi', Wifi(name='Casa', password='0123456789abcdef' * 4))


def test_a_contact_is_a_vcard_with_everything_escaped():
    made = payload('contact', Contact(
        first='Ana María', last='Núñez, hija', phone='+52 55 0000 0000', email='ana@example.com',
        company='Acme; "Sons" \\ Co', website='https://example.com/a?b=1,2;c', address='Calle 1, int. 2',
        note='line one\nline two ; , \\ 😀'))
    assert made.split('\r\n') == [
        'BEGIN:VCARD', 'VERSION:3.0', 'N:Núñez\\, hija;Ana María;;;', 'FN:Ana María Núñez\\, hija',
        'ORG:Acme\\; "Sons" \\\\ Co', 'TEL;TYPE=CELL:+52 55 0000 0000', 'EMAIL;TYPE=INTERNET:ana@example.com',
        'URL:https://example.com/a?b=1,2;c', 'ADR;TYPE=HOME:;;Calle 1\\, int. 2;;;;',
        'NOTE:line one\\nline two \\; \\, \\\\ 😀', 'END:VCARD']


def test_a_company_alone_is_a_contact():
    assert payload('contact', Contact(company='Panadería')).split('\r\n')[2:5] == ['N:;;;;', 'FN:Panadería', 'ORG:Panadería']


def test_a_line_break_cannot_add_lines_to_a_contact():
    made = payload('contact', Contact(first='Ana\r\nNOTE:sneaky', phone='1\n2'))
    assert made.split('\r\n') == ['BEGIN:VCARD', 'VERSION:3.0', 'N:;Ana NOTE:sneaky;;;', 'FN:Ana NOTE:sneaky',
                                  'TEL;TYPE=CELL:1 2', 'END:VCARD']


@pytest.mark.parametrize('contact, problem', [
    (Contact(phone='1'), 'CONTACT_NEEDS_NAME'), (Contact(first='Ana', email='ana@'), 'CONTACT_EMAIL'),
    (Contact(first='Ana', email='ana example.com'), 'CONTACT_EMAIL'),
    (Contact(first='Ana', website='my site.com'), 'WEBSITE_SPACES')])
def test_contact_problems(contact, problem):
    assert build('contact', contact).problem == getattr(texts, problem)


def test_passwords_and_contacts_never_show_in_a_repr():
    """An error or a log could carry a repr."""
    wifi = Wifi(name='Casa', password='muy-secreta-123')
    contact = Contact(first='Ana', phone='5550000', email='ana@example.com', note='privado')
    seen = repr(wifi) + repr(contact) + repr(build('wifi', wifi)) + repr(build('contact', contact))
    for secret in ('muy-secreta', '5550000', 'ana@', 'privado', 'Ana'):
        assert secret not in seen
    assert content.KINDS == ('link', 'text', 'wifi', 'contact')
