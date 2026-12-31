"""The row under the picture: play, play the chosen line, where it is, and the bar with all lines. It also keeps the picture and the list
together: a line that is chosen is shown, and the list follows what is played."""
from __future__ import annotations

from bisect import bisect_right

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QHBoxLayout, QWidget

from core import theme, words
from core.volume import PageVolume
from core.widgets import add_shortcut, button, label, set_icon

from . import texts
from .linebar import LineBar
from .lines import WORDS

BEFORE_END = 0.05       # s


class Transport(QWidget):
    """``at``: the moment that is shown. ``still_wanted``: its still has to be drawn."""
    still_wanted = Signal()

    def __init__(self, ctx, stage, table, parent=None):
        super().__init__(parent)
        self.stage, self.table = stage, table
        self.at = self.seconds = 0.0
        self.touched = False                    # somebody went to a moment of their own
        self._following = False
        self._starts: list[float] = []
        self.key = button('', self.toggle, 'icon', texts.PLAY)
        self.key.setAccessibleName(texts.PLAY)
        self.key.setIconSize(QSize(theme.ICON, theme.ICON))
        self.key.setFixedWidth(30)
        self.line = button(texts.PLAY_LINE, self.play_line, tip=texts.PLAY_LINE_TIP)
        self.clock, self.length = label('', 'data'), label('', 'data')
        self.clock.setAccessibleName(texts.NOW)
        self.bar = LineBar()
        self.bar.went.connect(self.go)
        self.bar.settled.connect(self._settled)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(self.key)
        row.addWidget(self.line)
        row.addWidget(self.clock)
        row.addWidget(self.bar, 1)
        row.addWidget(self.length)
        self.volume = PageVolume(ctx, stage.player)
        row.addWidget(self.volume)
        stage.moved.connect(self._moved)
        stage.playing_changed.connect(self._changed)
        table.selectionModel().currentRowChanged.connect(lambda *_: self.line_chosen())
        self._show_key(False)

    def add_keys(self, page):
        add_shortcut(page, 'Space', self.toggle, self.key, texts.PLAY)
        add_shortcut(page, 'P', self.play_line, self.line)
        self.volume.add_keys(page, up_down=True)

    @property
    def cues(self):
        return self.table.lines.cues

    def show_clip(self, clip):
        self.seconds, self.touched = clip.seconds or 0.0, False
        self.bar.show_video(self.seconds)
        self.volume.set_possible(bool(clip.audio))
        self.length.setText(words.clock(self.seconds))
        self.clock.setFixedWidth(self.clock.fontMetrics().horizontalAdvance('0' * len(words.clock(self.seconds, 1))) + 2)
        self._place(self.seconds / 3)           # the first picture is often black

    def show_cues(self):
        """The list has other lines."""
        self._starts = [cue.start for cue in self.cues]
        self.bar.show_cues(self.cues)
        self.stage.show_words(self.cues)

    def show_state(self, can_play: bool, has_line: bool):
        self.key.setEnabled(can_play)
        self.line.setEnabled(can_play and has_line)

    # ----- going somewhere -----
    def _place(self, seconds: float):
        self.at = seconds
        self.bar.set_now(seconds)
        self.clock.setText(words.clock(seconds, 1))

    def row(self) -> int | None:
        row = self.table.currentIndex().row()
        return row if 0 <= row < len(self.cues) else None

    def line_chosen(self):
        """A little after the line begins, so that it is up."""
        row = self.row()
        if self._following or row is None:
            return
        cue = self.cues[row]
        self._place(cue.start + min(0.2, (cue.end - cue.start) / 2))
        if self.stage.playing:
            self.stage.go(cue.start, self.cues)
        else:
            self.still_wanted.emit()

    def go(self, seconds: float):
        self.touched = True
        self.stage.go(seconds, self.cues)
        self._place(seconds)
        self._follow(seconds)

    def _settled(self):
        if not self.stage.playing:
            self.still_wanted.emit()

    def _follow(self, seconds: float):
        """Choose the line that is up, unless the person is busy with the list."""
        row = bisect_right(self._starts, seconds) - 1
        if (row < 0 or seconds >= self.cues[row].end or row == self.row() or self.table.editing() or self.table.fresh is not None
                or len(self.table.chosen()) > 1):
            return
        self._following = True
        self.table.choose([row])
        self.table.scrollTo(self.table.lines.index(row, WORDS))
        self._following = False

    # ----- playing -----
    def toggle(self):
        if self.stage.playing:
            self.stage.pause()
        elif self.key.isEnabled():
            self.stage.play(self.at if self.at < self.seconds - BEFORE_END else 0.0, self.cues)

    def play_line(self):
        row = self.row()
        if row is not None and self.line.isEnabled():
            cue = self.cues[row]
            self.stage.play(cue.start, self.cues, until=min(cue.end, self.seconds - BEFORE_END))

    def _moved(self, seconds: float):
        self._place(seconds)
        if self.stage.playing and self.stage.until is None:
            self._follow(seconds)

    def _changed(self, playing: bool):
        self._show_key(playing)
        if playing:
            return
        if self.stage.reached:                  # the line was played to its end: back to it
            self.line_chosen()
        else:
            self._place(self.stage.player.position)
            self.still_wanted.emit()

    def _show_key(self, playing: bool):
        set_icon(self.key, 'pause' if playing else 'play', theme.ICON)
        self.key.setAccessibleName(texts.PAUSE if playing else texts.PLAY)
