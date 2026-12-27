"""The colour palette page: a command line, the picture large, its colours as swatches underneath.

Reading a file, a video frame and the colours happens on a thread; saving is a job. Nothing is saved until asked.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QSlider, QVBoxLayout, QWidget

from core import media, moves, safety, theme, words
from core.bus import busy_note
from core.errors import MultitoolError
from core.jobs import FAILED
from core.stepper import Stepper
from core.widgets import Segmented, add_shortcut, button, label, page, show_file

from . import save, texts
from .background import Latest
from .colours import main_colours, percentages
from .look import MOST, Stage, StateLine, Swatches
from .source import SourceError, frame, open_source

DEFAULTS = {'count': 6, 'format': 'png'}
FEWEST = 2
STEPS = 1000                # of the moment slider
DRAGGING_PAUSE = 120        # ms without a move before the frame is fetched


def usable(saved: dict) -> dict:
    values = dict(DEFAULTS, **saved)
    if type(values['count']) is not int or not FEWEST <= values['count'] <= MOST:
        values['count'] = DEFAULTS['count']
    if values['format'] not in save.FORMATS:
        values['format'] = DEFAULTS['format']
    return values


def _read(what, cancel):
    """On a thread: ``what`` is (paths to open or None, the source on the page, the moment, how many colours)."""
    paths, source, seconds, count = what
    if paths is not None:
        source = open_source(paths, cancel=cancel)
    elif source.clip is not None and seconds != source.seconds:
        source = replace(source, picture=frame(source.clip, seconds, cancel=cancel), seconds=seconds)
    return source, main_colours(source.picture, count)


class PalettePage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        values = usable(ctx.settings.section('palette', DEFAULTS))
        self.source = None
        self.colours = []
        self.opening: list | None = None        # paths being opened
        self.problem = ''
        self.copied = ''
        self.saved: Path | None = None
        self.job = None
        self.unanswered = False
        self.reader = Latest(_read, self._read_done, self)
        self.pause = QTimer(self)
        self.pause.setSingleShot(True)
        self.pause.setInterval(DRAGGING_PAUSE)
        self.pause.timeout.connect(self._ask)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._command(values))
        layout.addLayout(self._body(), 1)
        self._refresh()

    # ----- the parts -----
    def _command(self, values: dict) -> QWidget:
        line_widget = QWidget()
        line = QHBoxLayout(line_widget)
        line.setContentsMargins(theme.SIDE, 16, theme.SIDE, 8)
        line.setSpacing(0)
        self.choose = button(texts.CHOOSE, self.choose_file, 'line')
        self.count = Stepper()
        self.count.setRange(FEWEST, MOST)
        self.count.setValue(values['count'])
        self.count.setAccessibleName(texts.COUNT_NAME)
        self.formats = Segmented(list(texts.FORMATS.items()), values['format'], big=True)
        for key, item in self.formats.buttons.items():
            item.setToolTip(texts.FORMAT_TIPS[key])
        self.main = button(texts.SAVE, self.save, 'main')
        line.addWidget(self.choose)
        line.addSpacing(24)
        line.addWidget(label(texts.COUNT_NAME, 'dim'))
        line.addSpacing(10)
        line.addWidget(self.count)
        line.addStretch(1)
        line.addSpacing(12)
        line.addWidget(self.formats)
        line.addSpacing(12)
        line.addWidget(self.main)
        add_shortcut(self, 'Ctrl+O', self.choose_file, shown_on=self.choose)
        add_shortcut(self, 'Ctrl+S', self.save, shown_on=self.main)
        self.save_tip = self.main.toolTip()
        self.count.valueChanged.connect(self._count_chosen)
        self.formats.on_change(self._format_chosen)
        return line_widget

    def _body(self) -> QVBoxLayout:
        body = QVBoxLayout()
        body.setContentsMargins(theme.SIDE, 8, theme.SIDE, 14)
        body.setSpacing(12)
        self.stage = Stage()
        self.stage.clicked.connect(self.choose_file)
        body.addWidget(self.stage, 1)
        self.moment_row = QWidget()
        moment = QHBoxLayout(self.moment_row)
        moment.setContentsMargins(0, 0, 0, 0)
        moment.setSpacing(12)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, STEPS)
        self.slider.setPageStep(STEPS // 20)
        self.slider.setAccessibleName(texts.MOMENT)
        self.slider.setToolTip(texts.MOMENT)
        self.clock = label('', 'figures')
        moment.addWidget(label(texts.MOMENT, 'dim'))
        moment.addWidget(self.slider, 1)
        moment.addWidget(self.clock)
        self.slider.valueChanged.connect(self._moved)
        body.addWidget(self.moment_row)
        self.swatches = Swatches()
        self.swatches.picked.connect(self.copy)
        body.addWidget(self.swatches)
        under = QHBoxLayout()
        under.setSpacing(12)
        self.state = StateLine()
        self.state.show_file.clicked.connect(self._show_saved)
        self.copy_all_button = button(texts.COPY_ALL, self.copy_all, 'outlined')
        under.addWidget(self.state, 1)
        under.addWidget(self.copy_all_button)
        body.addLayout(under)
        return body

    # ----- opening -----
    def choose_file(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('image', 'video'))))
        where = str(self.source.path.parent) if self.source else ''
        chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_TITLE, where,
                                                f'{texts.PICTURES_AND_VIDEOS} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files([chosen])

    def accept_files(self, paths) -> str | None:
        """Open the first picture or video of these files and folders."""
        if self.saving():
            return busy_note(texts.TITLE)
        self.pause.stop()
        self.opening = list(paths)
        self.problem, self.copied, self.saved = '', '', None
        self.ctx.bus.status.emit('palette', texts.STATUS_READING)
        self._ask()
        self._refresh()
        return None

    def _ask(self):
        if self.opening is None and self.source is None:
            return
        seconds = self.seconds() if self.source is not None else 0.0
        self.reader.ask((self.opening, self.source, seconds, self.count.value()))

    @moves.gliding(lambda self: [self])
    def _read_done(self, asked, answer):
        opened = asked[0] is not None
        self.opening = None
        self.ctx.bus.status.emit('palette', '')
        if isinstance(answer, Exception):
            if isinstance(answer, MultitoolError):
                self.problem = str(answer)
            else:
                self.ctx.log(f'Reading colours failed: {type(answer).__name__}')
                self.problem = texts.NOT_READABLE.format(name=self._asked_name(asked))
        else:
            self.source, self.colours = answer
            self.problem = '' if self.colours else texts.NOTHING_SEEN.format(name=self.source.path.name)
            if opened:
                self._show_moment()
            self.stage.show_picture(self.source.picture, self.source.path.name)
            self.swatches.show_colours(self.colours, percentages(self.colours))
        self._refresh()

    def _asked_name(self, asked) -> str:
        paths, source = asked[0], asked[1]
        return Path(paths[0]).name if paths else source.path.name

    def reading(self) -> bool:
        return self.reader.busy or self.pause.isActive()

    # ----- the moment of a video -----
    def seconds(self) -> float:
        """Where the slider stands; the moment already shown while it stands where it was put."""
        clip = self.source.clip
        if clip is None:
            return 0.0
        if self.slider.value() == round(self.source.seconds / clip.seconds * STEPS):
            return self.source.seconds
        return self.slider.value() / STEPS * clip.seconds

    def _show_moment(self):
        if self.source.clip is None:
            return
        self.slider.blockSignals(True)
        self.slider.setValue(round(self.source.seconds / self.source.clip.seconds * STEPS) if self.source.clip.seconds else 0)
        self.slider.blockSignals(False)

    def _moved(self, value: int):
        if self.source is None or self.source.clip is None:
            return
        self.copied, self.saved = '', None
        self.pause.start()
        self._refresh()

    # ----- choices -----
    def _count_chosen(self, count: int):
        self.ctx.settings.update_section('palette', count=count)
        self.copied, self.saved = '', None
        self._ask()
        self._refresh()

    def _format_chosen(self, format_: str):
        self.ctx.settings.update_section('palette', format=format_)
        self.copied, self.saved = '', None
        self._refresh()

    # ----- copying -----
    def copy(self, code: str):
        QGuiApplication.clipboard().setText(code)
        self.copied, self.saved, self.problem = texts.COPIED.format(code=code), None, ''
        self._refresh()

    def copy_all(self):
        if not self.colours:
            return
        QGuiApplication.clipboard().setText('\n'.join(colour.code for colour in self.colours))
        self.copied, self.saved, self.problem = texts.COPIED_ALL, None, ''
        self._refresh()

    # ----- saving -----
    def saving(self) -> bool:
        return self.unanswered

    def can_save(self) -> bool:
        return bool(self.colours) and self.opening is None and not self.reading() and not self.saving()

    def save(self):
        if not self.can_save():
            return
        source, colours, format_, root = self.source, self.colours, self.formats.value(), safety.output_folder()
        self.problem, self.copied, self.saved = '', '', None

        def work(job):
            return save.save(self.ctx.guard(root), source.path, source.picture, colours, format_, job.token.check)
        self.unanswered = True
        self.job = self.ctx.jobs.submit(texts.JOB_SAVE, texts.TITLE, work, on_done=self._save_over)
        self.ctx.bus.status.emit('palette', texts.STATUS_SAVING)
        self._refresh()

    def _save_over(self, path):
        self.unanswered = False
        self.ctx.bus.status.emit('palette', '')
        if path is not None:
            self.saved = path
        elif self.job.state == FAILED:
            self.problem = self.job.error
        self._refresh()

    def _show_saved(self):
        if self.saved is not None:
            show_file(self.saved, self)

    # ----- what is shown -----
    @moves.gliding(lambda self: [self])
    def _refresh(self):
        if self.source is None:
            self.stage.say(texts.READING if self.opening is not None else texts.DROP)
            self.swatches.setVisible(False)
        video = self.source is not None and self.source.clip is not None
        self.moment_row.setVisible(video)
        if video:
            self.clock.setText(f'{words.clock(self.seconds())} / {words.clock(self.source.clip.seconds)}')
        saving = self.saving()
        self.main.setText(texts.SAVING if saving else texts.SAVE)
        self.main.setAccessibleName(self.main.text())
        self.main.setEnabled(self.can_save())
        self.main.setToolTip(self.save_tip if self.colours else texts.NOTHING_YET)
        self.copy_all_button.setVisible(bool(self.colours))
        if self.opening is not None:
            self.state.say(texts.READING, role='dim')
        elif self.problem:
            self.state.say(self.problem, 'warning', 'warning')
        elif self.saved is not None:
            self.state.say(texts.SAVED.format(name=self.saved.name), 'check', show_file=True)
        elif self.copied:
            self.state.say(self.copied, 'check')
        else:
            self.state.say(self.source.path.name if self.source else '', role='dim')

    # ----- the page as a whole -----
    def shutdown(self):
        self.pause.stop()
        self.reader.stop()
