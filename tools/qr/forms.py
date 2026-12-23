"""The four forms: a link, a text, a Wi-Fi login, a contact. Each says when something in it changed and gives its data."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLineEdit, QPlainTextEdit, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.widgets import Segmented, Switch, button, label

from . import content, texts

NOTE_HEIGHT = 66        # px: a contact's note shows three lines
ROW_GAP = 12


def _named(widget: QWidget, name: str, beside: QWidget | None = None) -> QVBoxLayout:
    """The field's name over it. ``beside``: a button at the field's right."""
    column = QVBoxLayout()
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(4)
    words = label(name, 'dim')
    words.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
    words.setBuddy(widget)
    widget.setAccessibleName(name)
    column.addWidget(words)
    if beside is None:
        column.addWidget(widget)
    else:
        row = QHBoxLayout()
        row.setSpacing(theme.GAP)
        row.addWidget(widget, 1)
        row.addWidget(beside)
        column.addLayout(row)
    return column


class Form(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(ROW_GAP)
        self.first: QWidget | None = None

    def line(self, hint: str = '') -> QLineEdit:
        box = QLineEdit()
        box.setPlaceholderText(hint)
        box.textChanged.connect(lambda _text: self.changed.emit())
        self.first = self.first or box
        return box

    def text_box(self, hint: str = '') -> QPlainTextEdit:
        box = QPlainTextEdit()
        box.setPlaceholderText(hint)
        box.setTabChangesFocus(True)
        box.textChanged.connect(self.changed.emit)
        self.first = self.first or box
        return box

    def data(self):
        raise NotImplementedError

    def show_content(self, made: content.Content):
        """What the form says about its own content."""


class LinkForm(Form):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.link = self.line(texts.LINK_HINT)
        self.column.addLayout(_named(self.link, texts.LINK))
        self.note = label('', 'dim', wrap=True)
        self.note.setTextFormat(Qt.TextFormat.PlainText)
        self.note.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)     # a long link never widens
        self.column.addWidget(self.note)
        self.column.addStretch(1)

    def data(self) -> str:
        return self.link.text()

    def show_content(self, made):
        self.note.setText(made.note)
        self.note.setVisible(bool(made.note))


class TextForm(Form):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.text = self.text_box(texts.TEXT_HINT)
        self.column.addLayout(_named(self.text, texts.TEXT), 1)
        self.count = label('', 'data')
        self.column.addWidget(self.count)

    def data(self) -> str:
        return self.text.toPlainText()

    def show_content(self, made):
        self.count.setText(texts.CHARACTERS.format(count=len(self.data())))


class WifiForm(Form):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.name = self.line()
        self.column.addLayout(_named(self.name, texts.NETWORK))
        self.password = self.line()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        # Qt's own dot (U+25CF) is not in the app's font and can show as an empty box
        self.password.setStyleSheet('QLineEdit { lineedit-password-character: 8226; }')
        self.password.setInputMethodHints(Qt.InputMethodHint.ImhSensitiveData | Qt.InputMethodHint.ImhNoPredictiveText)
        self.reveal = button(texts.SHOW_PASSWORD, self.toggle_password, 'outlined')
        self.column.addLayout(_named(self.password, texts.PASSWORD, beside=self.reveal))
        self.security = Segmented([(key, texts.SECURITIES[key]) for key in content.SECURITIES])
        self.security.on_change(self._secured)
        kind = QVBoxLayout()
        kind.setSpacing(4)
        kind.addWidget(label(texts.SECURITY, 'dim'))
        kind.addWidget(self.security)
        self.security.setAccessibleName(texts.SECURITY)
        self.column.addLayout(kind)
        self.hidden_network = Switch(texts.HIDDEN_NETWORK)
        self.hidden_network.toggled.connect(lambda _on: self.changed.emit())
        self.column.addWidget(self.hidden_network)
        private = label(texts.KEPT_PRIVATE, 'dim', wrap=True)
        self.column.addWidget(private)
        self.column.addStretch(1)

    def toggle_password(self):
        hidden = self.password.echoMode() == QLineEdit.EchoMode.Password
        self.password.setEchoMode(QLineEdit.EchoMode.Normal if hidden else QLineEdit.EchoMode.Password)
        self.reveal.setText(texts.HIDE_PASSWORD if hidden else texts.SHOW_PASSWORD)

    def _secured(self, security: str):
        secured = security != 'nopass'
        self.password.setEnabled(secured)
        self.reveal.setEnabled(secured)
        self.password.setToolTip('' if secured else texts.SECURITIES['nopass'])
        self.changed.emit()

    def data(self) -> content.Wifi:
        return content.Wifi(name=self.name.text(), password=self.password.text(), security=self.security.value(),
                            hidden=self.hidden_network.isChecked())


class ContactForm(Form):
    def __init__(self, parent=None):
        super().__init__(parent)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(ROW_GAP)
        self.fields = {}
        places = (('first', texts.FIRST_NAME, 0, 0, 1), ('last', texts.LAST_NAME, 0, 1, 1),
                  ('phone', texts.PHONE, 1, 0, 1), ('email', texts.EMAIL, 1, 1, 1),
                  ('company', texts.COMPANY, 2, 0, 1), ('website', texts.WEBSITE, 2, 1, 1),
                  ('address', texts.ADDRESS, 3, 0, 2))
        for key, name, row, column, span in places:
            self.fields[key] = self.line()
            grid.addLayout(_named(self.fields[key], name), row, column, 1, span)
        self.note = self.text_box()
        self.note.setFixedHeight(NOTE_HEIGHT)
        grid.addLayout(_named(self.note, texts.NOTE), 4, 0, 1, 2)
        self.column.addLayout(grid)
        self.column.addWidget(label(texts.KEPT_PRIVATE, 'dim', wrap=True))
        self.column.addStretch(1)

    def data(self) -> content.Contact:
        return content.Contact(note=self.note.toPlainText(), **{key: box.text() for key, box in self.fields.items()})


def make_forms() -> dict[str, Form]:
    return {content.LINK: LinkForm(), content.TEXT: TextForm(), content.WIFI: WifiForm(), content.CONTACT: ContactForm()}
