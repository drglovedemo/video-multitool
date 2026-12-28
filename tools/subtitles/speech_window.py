"""The small window "Write from speech": how exact, which language, and the person's yes to fetching Whisper."""
from __future__ import annotations

from urllib.parse import urlparse

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QVBoxLayout

from core import words
from core.errors import MultitoolError
from core.widgets import MenuButton, Pick, Segmented, Switch, button, label, set_role

from . import engine, languages, texts

DEFAULTS = {'speech_model': 'small', 'speech_language': '', 'only_speech': True}


def track_names(clip) -> list[str]:
    """What the sound tracks of a video are called in a menu."""
    names = []
    for number, track in enumerate(clip.audio, 1):
        spoken = texts.LANGUAGES.get(languages.short(track.language), '')
        names.append(f'{number}. {", ".join(filter(None, (spoken, track.title.strip()))) or texts.TRACK.format(number=number)}')
    return names


class SpeechWindow(QDialog):
    """``go``: (model, language or '', listen only where somebody speaks, which sound track). ``tracks``: their names. Nothing is fetched before that."""
    go = Signal(str, str, bool, int)

    def __init__(self, ctx, parent=None, *, tracks=(), track: int = 0):
        super().__init__(parent)
        self.ctx = ctx
        saved = ctx.settings.section('subtitles', DEFAULTS)
        self.setWindowTitle(texts.SPEECH_TITLE)
        self.setFixedWidth(560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(0)
        layout.addWidget(label(texts.SPEECH_ABOUT, wrap=True))
        layout.addSpacing(16)
        model = saved['speech_model'] if saved['speech_model'] in engine.MODELS else 'small'
        self.model = Segmented(list(texts.EXACTS.items()), model)
        self.model.on_change(lambda _key: self._refresh())
        self.language = Pick({'': texts.FIND_OUT, **texts.LANGUAGES}, texts.SPOKEN,
                             saved['speech_language'] if saved['speech_language'] in texts.LANGUAGES else '')
        self.language.setProperty('low', True)
        self.track = Pick({str(number): name for number, name in enumerate(tracks)} or {'0': ''}, texts.SOUND_TRACK, str(track))
        self.track.setProperty('low', True)
        self.only = Switch('', bool(saved['only_speech']))
        self.only.setAccessibleName(texts.ONLY_SPEECH)
        several = ((texts.SOUND_TRACK, self.track),) if len(tracks) > 1 else ()
        for name, item in ((texts.EXACT, self.model), *several, (texts.SPOKEN, self.language), (texts.ONLY_SPEECH, self.only)):
            line = QHBoxLayout()
            line.addWidget(label(name), 1)
            line.addWidget(item)
            layout.addLayout(line)
            layout.addSpacing(10)
        layout.addWidget(label(texts.ONLY_SPEECH_NOTE, 'dim', wrap=True))
        layout.addSpacing(16)
        self.note = label('', 'dim', wrap=True)
        layout.addWidget(self.note)
        layout.addStretch(1)
        layout.addSpacing(18)
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.remove = MenuButton(texts.REMOVE, 'outlined', up=True)
        foot.addWidget(self.remove)
        foot.addStretch(1)
        foot.addWidget(button(texts.CANCEL, self.reject, 'outlined'))
        self.main = button('', self._go, 'primary')
        self.main.setDefault(True)
        foot.addWidget(self.main)
        layout.addLayout(foot)
        self._refresh()

    def _refresh(self):
        needed = engine.missing(self.model.value())
        size = words.size(sum(file.size for file in needed))
        set_role(self.note, 'dim')
        if not engine.can_run():
            self.note.setText(texts.NO_WHISPER)
            set_role(self.note, 'warning')
        elif needed:
            hosts = list(dict.fromkeys(urlparse(file.url).hostname for file in needed))
            said = hosts[0] if len(hosts) == 1 else texts.AND.format(first=hosts[0], second=hosts[1])
            self.note.setText(texts.FETCH_NOTE.format(size=size, hosts=said))
        else:
            self.note.setText(texts.HERE_NOTE)
        self.main.setText(texts.FETCH_AND_WRITE.format(size=size) if needed and engine.can_run() else texts.WRITE_NOW)
        self.main.setEnabled(engine.can_run())
        self.remove.menu.clear()
        here = engine.models()
        if len(here) > 1:
            for name in here:
                self.remove.add_action(texts.REMOVE_ONE.format(name=texts.EXACTS[name], size=words.size(engine.MODELS[name].size)),
                                       lambda _checked=False, name=name: self._remove(name))
        whole = engine.size()
        self.remove.add_action(texts.REMOVE_ALL.format(size=words.size(whole)), lambda _checked=False: self._remove(None))
        self.remove.setVisible(whole > 0)
        self._fit()

    def _fit(self):
        """As high as its words need: they change with what is chosen."""
        self.layout().activate()
        self.setFixedHeight(self.layout().totalHeightForWidth(self.width()))

    def _remove(self, name):
        try:
            engine.remove(name)
        except MultitoolError as error:
            self._refresh()
            self.note.setText(str(error))
            set_role(self.note, 'warning')
            self._fit()
            return
        self._refresh()
        self.note.setText(f'{texts.REMOVED} {self.note.text()}')
        self._fit()

    def _go(self):
        model, language, only = self.model.value(), self.language.value, self.only.isChecked()
        self.ctx.settings.update_section('subtitles', speech_model=model, speech_language=language, only_speech=only)
        self.accept()
        self.go.emit(model, language, only, int(self.track.value))
