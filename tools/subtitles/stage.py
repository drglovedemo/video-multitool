"""The place of the picture: the still at the chosen line, exactly as it will be burned in, and over it the video while it plays with its
words. The video is opened when it is first played or gone through: correcting alone needs no player."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from core.playback import Picture, Player

from .lines import Still

_THERE = 0.02           # s: near enough to go on from here


class Stage(QWidget):
    """``moved``: where it is, about 30 times a second while it plays. ``playing_changed``. ``failed``: a sentence for the user."""
    moved = Signal(float)
    playing_changed = Signal(bool)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.still = Still()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.still)
        self.player = Player(self)
        self.film = Picture(self.player, self)          # over the still, as large as its picture
        self.film.hide()
        self.player.moved.connect(self._moved)
        self.player.picture_changed.connect(self._uncover)
        self.player.state_changed.connect(self.playing_changed)
        self.player.failed.connect(self.failed)
        self.clip = None
        self.sound = 0                  # which sound track is heard
        self._most = 0.0                # px, see ``fit``
        self.until: float | None = None         # it plays to here
        self.reached = False                    # and has come there
        self._wanted = False                    # the moving picture is to be seen, as soon as there is one

    def set_clip(self, clip):
        """None: nothing is open, and the file is let go."""
        self.player.close()
        self.film.hide()
        self._wanted, self.until, self.reached, self.clip = False, None, False, clip
        self.sound = next((number for number, track in enumerate(clip.audio) if track.default), 0) if clip else 0

    @property
    def playing(self) -> bool:
        return self.player.playing

    @property
    def image(self):
        return self.still.image

    # ----- moving -----
    def _open(self, cues):
        if self.player.clip is not self.clip:
            self.player.open(self.clip)
        if self.clip.audio and self.player.sound_track != self.sound:
            self.player.set_sound_track(self.sound)
        self.show_words(cues)

    def show_words(self, cues):
        if self.player.clip is not None:
            # (what comes after the one line that is played would flash up at its end)
            self.player.show_words([cue for cue in cues if cue.text and (self.until is None or cue.start < self.until)])

    def play(self, at: float, cues, until: float | None = None):
        if self.clip is None:
            return
        self.until, self.reached, self._wanted = until, False, True
        self._open(cues)
        if abs(self.player.position - at) > _THERE:
            self.player.seek(at)
        self.player.play()

    def pause(self):
        self.player.pause()

    def go(self, at: float, cues):
        """While the bar is dragged, or while it plays: there."""
        if self.clip is None:
            return
        self.until, self.reached, self._wanted = None, False, True
        self._open(cues)
        self.player.seek(at)

    def _moved(self, seconds: float):
        if self.until is not None and self.playing and seconds >= self.until:
            self.reached = True
            self.player.pause()
            return
        if not self.reached:            # (the picture it stopped at may be the one after the line)
            self.moved.emit(seconds)

    def _uncover(self):
        """The first picture of the place it was sent to has come."""
        ready = self.player.frame is not None or self.player.still is not None
        if self._wanted and ready and not (self.playing and self.player.busy) and self.film.isHidden():
            self.film.show()
            self.film.raise_()

    # ----- the still -----
    def show_picture(self, picture):
        """A ``frames.Picture``, or None. It takes the place of the moving one, unless that plays."""
        self.still.show_picture(picture)
        if not self.playing:
            self._wanted = False
            self.film.hide()

    def fit(self, shape: tuple[int, int], most: float):
        """As wide as the picture gets at the height there is, up to ``most``."""
        self.still.shape, self._most = shape, most
        self.setFixedWidth(round(max(100, min(most, self.height() * shape[0] / shape[1]))))
        self._place()

    def _place(self):
        self.film.setGeometry(self.still.place().toAlignedRect())
        self.still.update()

    def resizeEvent(self, event):       # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        if self._most and event.size().height() != event.oldSize().height():
            self.fit(self.still.shape, self._most)
        self.layout().activate()
        self._place()
