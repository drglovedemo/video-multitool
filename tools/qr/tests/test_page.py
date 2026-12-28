"""The page: from typing to the saved file, what it says in every state, and what it never remembers. Everything typed
is invented."""
import threading

import pytest
import zxingcpp
from PIL import Image

from core import applog, settings
from tools.qr import draw, logic, readback, texts
from tools.qr.ui import DEFAULTS, QrPage, usable

SECRETS = ('Red-Inventada', 'clave-muy-secreta-99', 'Nombreinventado', '+52 55 1234 0000', 'privado@example.com',
           'Calle Secreta 7', 'nota reservada')


@pytest.fixture
def page(qtbot, ctx):
    made = QrPage(ctx)
    qtbot.addWidget(made)
    made.resize(1000, 700)
    made.show()
    yield made
    made.shutdown()


@pytest.fixture
def written(monkeypatch):
    """Every line that would go into the app's log file."""
    lines = []
    monkeypatch.setattr(applog, 'write', lines.append)
    return lines


def settle(page, qtbot):
    qtbot.waitUntil(lambda: not page.pause.isActive() and not page.previews.busy and not page.logos.busy, timeout=20000)


def over(page, qtbot):
    qtbot.waitUntil(lambda: page.job is not None and not page.saving(), timeout=20000)


def type_link(page, qtbot, words='example.com/menu'):
    page.forms['link'].link.setText(words)
    settle(page, qtbot)


def fill_wifi(page):
    page.kinds.set_value('wifi')
    page._kind_chosen('wifi')
    page.forms['wifi'].name.setText(SECRETS[0])
    page.forms['wifi'].password.setText(SECRETS[1])


def fill_contact(page):
    page.kinds.set_value('contact')
    page._kind_chosen('contact')
    fields = page.forms['contact'].fields
    for key, words in (('first', SECRETS[2]), ('phone', SECRETS[3]), ('email', SECRETS[4]), ('address', SECRETS[5])):
        fields[key].setText(words)
    page.forms['contact'].note.setPlainText(SECRETS[6])


def saved_files(ctx):
    folder = ctx.guard().root / logic.FOLDER
    return sorted(folder.iterdir()) if folder.is_dir() else []


def test_empty_the_page_says_what_to_do_and_saves_nothing(page, ctx):
    assert page.preview.currentIndex() == 0 and not page.main.isEnabled()
    assert page.main.toolTip() == texts.NOTHING_YET and not page.state.isVisibleTo(page)
    page.save()
    assert page.job is None and saved_files(ctx) == []


def test_type_see_save(page, qtbot, ctx):
    type_link(page, qtbot)
    assert page.current().picture is not None and page.preview.currentIndex() == 1
    assert page.state.words.text() == texts.READS_BACK and page.main.isEnabled()
    page.main.click()
    over(page, qtbot)
    path, = saved_files(ctx)
    assert page.saved == path and path.name == 'QR code, example.com.png'
    assert page.state.words.text() == texts.SAVED.format(name=path.name) and page.state.show_button.isVisibleTo(page)
    assert page.advice.words.text() == texts.QUIET_ADVICE
    found, = zxingcpp.read_barcodes(Image.open(path))
    assert found.text == 'https://example.com/menu' and Image.open(path).size == (1024, 1024)


def test_saving_again_makes_a_second_file(page, qtbot, ctx):
    type_link(page, qtbot)
    for _ in range(2):
        page.job = None
        page.save()
        over(page, qtbot)
    assert [path.name for path in saved_files(ctx)] == ['QR code, example.com (1).png', 'QR code, example.com.png']


def test_svg_and_the_size_are_followed(page, qtbot, ctx):
    type_link(page, qtbot)
    page._size_chosen(2048)
    page.save()
    over(page, qtbot)
    page.formats.set_value('svg')
    page._format_chosen('svg')
    assert page.saved is None and page.any_size.isVisibleTo(page) and not page.size_button.isVisibleTo(page)
    page.job = None
    page.save()
    over(page, qtbot)
    png, svg = saved_files(ctx)
    assert Image.open(png).size == (2048, 2048) and svg.suffix == '.svg'
    assert zxingcpp.read_barcodes(readback.render_svg(svg, 600))[0].text == 'https://example.com/menu'


def test_changing_what_is_typed_takes_the_saved_words_away(page, qtbot):
    type_link(page, qtbot)
    page.save()
    over(page, qtbot)
    type_link(page, qtbot, 'example.com/other')
    assert page.saved is None and page.state.words.text() == texts.READS_BACK


def test_not_valid_yet(page, qtbot, ctx):
    page.kinds.set_value('wifi')
    page._kind_chosen('wifi')
    page.forms['wifi'].name.setText('Casa Ejemplo')
    page.forms['wifi'].password.setText('1234')
    assert page.preview.currentIndex() == 0 and not page.main.isEnabled()
    assert page.main.toolTip() == texts.WIFI_WPA_SHORT and not page.previews.busy and not page.pause.isActive()
    page.save()
    assert page.job is None and saved_files(ctx) == []


def test_each_kind_keeps_what_was_typed(page, qtbot):
    type_link(page, qtbot)
    fill_wifi(page)
    settle(page, qtbot)
    assert page.request().payload.startswith('WIFI:')
    page.kinds.set_value('link')
    page._kind_chosen('link')
    assert page.request().payload == 'https://example.com/menu' and page.forms['wifi'].password.text() == SECRETS[1]


def test_the_password_is_hidden_until_asked_for(page):
    from PySide6.QtWidgets import QLineEdit
    wifi = page.forms['wifi']
    assert wifi.password.echoMode() == QLineEdit.EchoMode.Password
    wifi.reveal.click()
    assert wifi.password.echoMode() == QLineEdit.EchoMode.Normal


def test_too_much_text_says_so_in_words(page, qtbot, ctx):
    page.kinds.set_value('text')
    page._kind_chosen('text')
    page.forms['text'].text.setPlainText('z' * 4000)
    settle(page, qtbot)
    assert page.current().picture is None and str(draw.BYTES_M) in page.current().problem
    assert page.preview.currentIndex() == 0 and not page.main.isEnabled() and page.main.toolTip() == page.current().problem
    page.save()
    assert page.job is None and saved_files(ctx) == []


def test_colours_too_alike_stop_the_save(page, qtbot, ctx):
    type_link(page, qtbot)
    page.colours.set_colours('#777777', '#808080')
    page._colours_chosen()
    settle(page, qtbot)
    assert not page.main.isEnabled() and page.main.toolTip() == texts.SAME_COLOURS
    page.save()
    assert page.job is None and saved_files(ctx) == []


def test_weak_colours_are_warned_about(page, qtbot):
    type_link(page, qtbot)
    page.colours.set_colours('#ffffff', '#000000')
    page._colours_chosen()
    settle(page, qtbot)
    assert page.warnings.words.text() == texts.LIGHT_ON_DARK and page.main.isEnabled()


def test_a_code_that_cannot_be_read_is_reported_and_not_saved(page, qtbot, ctx, monkeypatch, written):
    type_link(page, qtbot)
    monkeypatch.setattr(readback, 'saved_file_holds', lambda *_args, **_kwargs: False)
    page.save()
    over(page, qtbot)
    assert page.saved is None and page.state.words.text() == texts.UNREADABLE and saved_files(ctx) == []
    assert page.main.isEnabled()                                                       # it can be tried again


def test_an_unexpected_error_never_quotes_what_was_typed(page, qtbot, ctx, monkeypatch, written):
    fill_wifi(page)
    settle(page, qtbot)

    def fails(_guard, request, _check):
        raise ValueError(f'cannot use {request.payload}')
    monkeypatch.setattr(logic, 'save', fails)
    page.save()
    over(page, qtbot)
    assert page.state.words.text() == texts.UNEXPECTED
    assert any('ValueError' in line for line in written)
    assert not any(secret in line for secret in SECRETS for line in written + page.job.lines())
    assert not any(secret in page.job.error + page.job.message for secret in SECRETS)


def test_a_failed_preview_never_quotes_what_was_typed(qtbot, ctx, monkeypatch):
    said = []
    ctx.log = said.append

    def fails(request):
        raise ValueError(f'cannot use {request.payload}')
    monkeypatch.setattr(logic, 'preview', fails)
    page = QrPage(ctx)
    qtbot.addWidget(page)
    fill_wifi(page)
    settle(page, qtbot)
    assert said == ['QR preview failed: ValueError'] and page.current().problem == texts.UNEXPECTED
    page.shutdown()


def test_passwords_and_contacts_reach_neither_settings_nor_log_nor_file_names(page, qtbot, ctx, written, capfd):
    for fill in (fill_wifi, fill_contact):
        fill(page)
        settle(page, qtbot)
        page.job = None
        page.save()
        over(page, qtbot)
        assert page.saved is not None
    assert ctx.settings.flush(5)
    kept = settings.config_path().read_text(encoding='utf-8')
    names = ' '.join(sorted(path.name for path in saved_files(ctx)))
    output = capfd.readouterr()
    seen = '\n'.join([kept, names, output.out, output.err, *written, *page.job.lines()])
    for secret in SECRETS:
        assert secret not in seen
    assert '"kind": "contact"' in kept and 'WIFI:' not in seen and 'VCARD' not in seen
    assert {path.name for path in saved_files(ctx)} == {'QR code, Wi-Fi.png', 'QR code, contact.png'}


def test_only_the_choices_are_remembered(qtbot, ctx, page):
    page._size_chosen(512)
    page.formats.set_value('svg')
    page._format_chosen('svg')
    page.colours.set_colours('#102030', '#fefefe')
    page._colours_chosen()
    fill_wifi(page)
    assert set(ctx.settings.section('qr')) <= set(DEFAULTS)
    again = QrPage(ctx)
    qtbot.addWidget(again)
    assert (again.kind(), again.formats.value(), again.size_button.value) == ('wifi', 'svg', 512)
    assert (again.colours.dark, again.colours.light) == ('#102030', '#fefefe')
    assert again.forms['wifi'].password.text() == again.forms['wifi'].name.text() == ''
    again.shutdown()


@pytest.mark.parametrize('saved', [{'kind': 'other'}, {'format': 'bmp'}, {'size': 5}, {'dark': 'red'},
                                   {'light': None}, {'size': '1024'}])
def test_odd_settings_fall_back_to_the_standard(saved):
    assert usable(saved) == DEFAULTS


def test_a_logo_is_added_shown_and_removed(page, qtbot, ctx, tmp_path):
    Image.new('RGB', (200, 100), (200, 20, 20)).save(tmp_path / 'our mark.png')
    type_link(page, qtbot)
    page.set_logo(tmp_path / 'our mark.png')
    settle(page, qtbot)
    assert 'our mark.png' in page.logo_row.name.text() and page.logo_row.remove.isVisibleTo(page)
    assert page.request().logo is not None
    page.save()
    over(page, qtbot)
    found, = zxingcpp.read_barcodes(Image.open(page.saved))
    assert found.ec_level == 'H' and found.text == 'https://example.com/menu'
    page.logo_row.remove.click()
    assert page.request().logo is None and not page.logo_row.remove.isVisibleTo(page)


def test_a_broken_logo_says_so_and_the_code_stays(page, qtbot, tmp_path):
    (tmp_path / 'broken.png').write_bytes(b'no picture')
    type_link(page, qtbot)
    page.set_logo(tmp_path / 'broken.png')
    settle(page, qtbot)
    assert page.state.words.text() == texts.BAD_LOGO and page.logo is None and page.main.isEnabled()


def test_while_saving_the_button_waits(page, qtbot, monkeypatch):
    type_link(page, qtbot)
    going = threading.Event()
    real = logic.save

    def slow(*args):
        going.wait(20)
        return real(*args)
    monkeypatch.setattr(logic, 'save', slow)
    page.save()
    job = page.job
    assert page.main.text() == texts.SAVING and not page.main.isEnabled()
    page.save()
    assert page.job is job
    going.set()
    over(page, qtbot)
    assert page.main.text() == texts.SAVE and page.main.isEnabled()


def test_the_save_key_works_on_this_page_only(qtbot, ctx):
    """The shared keyboard test opens a page with its button in the bar, which a page in Extras does not have."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from app.window import MainWindow
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.activateWindow()
    qtbot.waitExposed(window)
    qtbot.waitUntil(window.isActiveWindow)              # a window's keys work only then

    def press_save():
        qtbot.keyClick(QApplication.focusWidget() or window, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
        qtbot.keyRelease(window, Qt.Key.Key_Control)

    window.show_tool('qr')
    page = window.tool_widgets['qr']
    page.forms['link'].link.setText('example.com/menu')
    window.show_tool('settings')
    press_save()
    assert page.job is None
    window.show_tool('qr')
    press_save()
    assert page.job is not None
    qtbot.waitUntil(lambda: not page.saving(), timeout=20000)
    assert page.saved is not None and page.saved.is_file()
    page.shutdown()


def test_typing_starts_at_once_when_the_page_is_shown(page, qtbot):
    page.shown()
    assert page.focusWidget() is page.forms['link'].link
