"""Pictures of QR codes for ``design/shots_qt.py`` (and the shared layout tests). Everything in them is invented."""
from __future__ import annotations

from PySide6.QtWidgets import QApplication


def _page(window, kind: str = 'link'):
    window.show_tool('qr')
    page = window.tool_widgets['qr']
    page.remove_logo()
    page.colours.set_colours('#000000', '#ffffff')
    page.formats.set_value('png')
    page.kinds.set_value(kind)
    for name in ('link', 'name', 'password', 'note', 'text'):
        for form in page.forms.values():
            if hasattr(form, name):
                getattr(form, name).clear()
    for box in page.forms['contact'].fields.values():
        box.clear()
    page.forms['wifi'].security.set_value('WPA')
    page.form().first.clearFocus()
    return page


def _settle(page):
    """Wait for the preview (and a logo) to be made."""
    from design import clips
    clips.wait_for(lambda: not page.pause.isActive() and not page.previews.busy and not page.logos.busy)
    QApplication.processEvents()


def empty(window, _temp):
    _settle(_page(window))


def link(window, _temp):
    page = _page(window)
    page.forms['link'].link.setText('example.com/menu')
    _settle(page)


def not_yet(window, _temp):
    page = _page(window, 'wifi')
    page.forms['wifi'].name.setText('Casa Ejemplo')
    page.forms['wifi'].password.setText('1234')
    _settle(page)


def wifi(window, _temp):
    page = _page(window, 'wifi')
    page.forms['wifi'].name.setText('Casa Ejemplo')
    page.forms['wifi'].password.setText('una-clave-inventada')
    _settle(page)


def contact_logo(window, temp):
    from PIL import Image, ImageDraw
    page = _page(window, 'contact')
    fields = page.forms['contact'].fields
    for key, value in (('first', 'Alejandra'), ('last', 'Ejemplo Ramírez'), ('phone', '+52 55 0000 0000'),
                       ('email', 'alejandra@example.com'), ('company', 'Panadería de Ejemplo'),
                       ('website', 'https://example.com'), ('address', 'Calle Inventada 12, Colonia Centro')):
        fields[key].setText(value)
    page.forms['contact'].note.setPlainText('Lunes a viernes.\nSábados por la mañana.')
    logo = Image.new('RGBA', (240, 240), (0, 0, 0, 0))
    ImageDraw.Draw(logo).ellipse((8, 8, 232, 232), fill=(196, 72, 40, 255))
    logo.save(temp / 'logo.png')
    page.set_logo(temp / 'logo.png')
    _settle(page)


def warnings(window, _temp):
    page = _page(window)
    page.forms['link'].link.setText('https://example.com/a-long-address/with/many/parts?and=a&question=mark')
    page.colours.set_colours('#ffe680', '#203040')
    page.formats.set_value('svg')
    _settle(page)


def very_long(window, _temp):
    page = _page(window, 'text')
    page.forms['text'].text.setPlainText('Una línea muy larga de texto inventado para ver cómo se comporta. ' * 26)
    _settle(page)


def too_much(window, _temp):
    page = _page(window, 'text')
    page.forms['text'].text.setPlainText('Demasiado texto para un solo código. ' * 90)
    _settle(page)


def working(window, _temp):
    page = _page(window)
    page.forms['link'].link.setText('example.com/menu')
    _settle(page)
    page.saving = lambda: True          # nothing is really saved
    page._refresh()
    del page.saving
    from tools.qr import texts
    window.bus.status.emit('qr', texts.STATUS_SAVING)


def saved(window, temp):
    from tools.qr import texts
    page = _page(window)
    page.forms['link'].link.setText('example.com/menu')
    _settle(page)
    page.saved = temp / f'{texts.FILE_NAME_LINK.format(host="example.com")}.png'
    page._refresh()


def failed(window, _temp):
    from tools.qr import texts
    page = _page(window)
    page.forms['link'].link.setText('example.com/menu')
    _settle(page)
    page.failure = texts.UNREADABLE
    page._refresh()


SCENES = {'qr-empty': empty, 'qr-link': link, 'qr-not-yet': not_yet, 'qr-wifi': wifi, 'qr-contact-logo': contact_logo,
          'qr-warnings': warnings, 'qr-very-long': very_long, 'qr-too-much': too_much, 'qr-working': working,
          'qr-saved': saved, 'qr-failed': failed}
