"""Small parts the page, the full screen and the small window are built from."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QAction, QColor, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QSlider, QToolTip, QVBoxLayout, QWidget

from core import strip, theme, words
from core.playback import Picture
from core.widgets import MenuButton, button, label, set_icon

from . import logic, texts
from .session import Session, track_names

FAST_PICTURE = False        # large videos drawn by the graphics card (core.playback): off until it was seen on a real screen
LINE = 22                   # px: the height of the plain seek line


def key_button(icon: str, name: str, slot, *, role: str = 'icon', width: int = 34):
    """A button with an icon alone."""
    made = button('', slot, role, name)
    made.setAccessibleName(name)
    set_icon(made, icon, theme.ICON)
    made.setIconSize(QSize(theme.ICON, theme.ICON))
    made.setFixedWidth(width)
    return made


class ShortLabel(QLabel):
    """A name that gives way when the room ends: shortened in the middle, whole in the tooltip. Only what is painted is
    shortened."""

    def __init__(self, role: str | None = None):
        super().__init__()
        if role:
            self.setProperty('role', role)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.setTextFormat(Qt.TextFormat.PlainText)

    def shown_text(self) -> str:
        return self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideMiddle, self.contentsRect().width())

    def is_cut(self) -> bool:
        return self.shown_text() != self.text()

    def sizeHint(self):         # noqa: N802 (Qt's name)
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 4, super().sizeHint().height())

    def minimumSizeHint(self):  # noqa: N802
        return QSize(40, super().minimumSizeHint().height())

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            if self.is_cut():
                QToolTip.showText(event.globalPos(), self.text(), self)
            return True
        return super().event(event)

    def paintEvent(self, _event):       # noqa: N802
        painter = QPainter(self)
        self.style().drawItemText(painter, self.contentsRect(), int(self.alignment()), self.palette(), self.isEnabled(),
                                  self.shown_text(), self.foregroundRole())
        painter.end()


class Screen(Picture):
    """The picture: a click plays or pauses, a double click does ``double_clicked``, the wheel changes the volume. In place of
    a picture it says why there is none."""
    double_clicked = Signal()

    def __init__(self, session: Session, parent=None, *, backdrop: str = 'ground'):
        super().__init__(session.player, parent, backdrop=backdrop, pauses=False, fast=FAST_PICTURE)
        self.session = session
        self.hint = label('', 'dim', wrap=True)
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout = QVBoxLayout(self)
        layout.addWidget(self.hint)
        self._pressed = False
        session.changed.connect(self._say)
        self._say()

    def _say(self):
        clip = self.session.clip
        self.hint.setText(texts.OPENING if self.session.opening else
                          texts.ONLY_SOUND if clip is not None and clip.video is None else
                          texts.CHOOSE_ONE if clip is None and not self.session.notice else '')

    def mousePressEvent(self, event):           # noqa: N802
        self._pressed = event.button() == Qt.MouseButton.LeftButton

    def mouseReleaseEvent(self, event):         # noqa: N802
        if self._pressed and event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.session.toggle()
        self._pressed = False

    def mouseDoubleClickEvent(self, event):     # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.session.toggle()               # takes back what the first of the two clicks did
            self.double_clicked.emit()

    def wheelEvent(self, event):                # noqa: N802
        if event.angleDelta().y():
            self.session.set_volume(self.session.volume + logic.LOUDER * (1 if event.angleDelta().y() > 0 else -1))


class SeekStrip(QWidget):
    """The whole file from left to right. ``frames``: as the video's own frames, what was played in colour; without it, or for
    sound alone, as a line. Clicking and dragging go to a moment."""

    def __init__(self, session: Session, *, frames: bool, margin: int = theme.SIDE):
        super().__init__()
        self.session, self.with_frames, self.margin = session, frames, margin
        self.frames = None
        self._held = False
        self._shown = None                      # what was painted last: position in pixels, playing
        self.setAccessibleName(texts.STRIP)
        self.setAccessibleDescription(texts.STRIP_HELP)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        session.changed.connect(self._changed)
        session.moved.connect(self._moved)
        self._size()

    def _changed(self):
        clip = self.session.clip
        if self.with_frames and (self.frames.clip if self.frames else None) is not clip:
            self.release()
            if clip is not None and clip.video is not None and clip.seconds:
                self.frames = strip.Frames.of(clip)
                self.frames.ready.connect(self.update)
        self.update()

    def release(self):
        if self.frames is not None:
            self.frames.ready.disconnect(self.update)
            self.frames.drop()
            self.frames = None

    def _moved(self, _seconds):
        if self._now() != self._shown:
            self.update()

    def _now(self):
        return round(self.x_of(self.session.position)), self.session.playing

    def _size(self):
        high = strip.layout(max(300, self.width()) - 2 * self.margin, False)[2] if self.with_frames else LINE
        self.setFixedHeight(round(high) + (2 * theme.FRAME if self.with_frames else 0))

    def resizeEvent(self, event):       # noqa: N802
        super().resizeEvent(event)
        self._size()

    # ----- places -----
    def _place(self) -> QRectF:
        edge = theme.FRAME if self.with_frames else 0
        return QRectF(self.rect()).adjusted(self.margin, edge, -self.margin, -edge)

    def x_of(self, seconds: float) -> float:
        place = self._place()
        return place.x() + place.width() * min(1.0, seconds / self.session.seconds if self.session.seconds else 0.0)

    def seconds_at(self, x: float) -> float:
        place = self._place()
        return min(1.0, max(0.0, (x - place.x()) / max(1.0, place.width()))) * self.session.seconds

    # ----- mouse -----
    def mousePressEvent(self, event):           # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.session.clip is not None:
            self._held = True
            self.session.seek(self.seconds_at(event.position().x()))

    def mouseMoveEvent(self, event):            # noqa: N802
        if not self.session.seconds:
            return
        seconds = self.seconds_at(event.position().x())
        QToolTip.showText(event.globalPosition().toPoint(), words.clock(seconds), self)
        if self._held:
            self.session.seek(seconds)

    def mouseReleaseEvent(self, event):         # noqa: N802
        if self._held:
            self._held = False
            self.session.seek(self.seconds_at(event.position().x()), exact=not self.session.playing)

    # ----- painting -----
    def paintEvent(self, _event):       # noqa: N802
        painter = QPainter(self)
        place, playing = self._place(), self.session.playing
        self._shown = self._now()
        x = self.x_of(self.session.position)
        if self.frames is not None:
            strip.paint(painter, place, self.frames, done=(x - place.x()) / max(1.0, place.width()),
                        state='working' if playing else 'paused')
            painter.fillRect(QRectF(x - 1, place.y() - theme.FRAME, 2, place.height() + 2 * theme.FRAME),
                             QColor(theme.PALETTE['live' if playing else 'text']))
            return
        middle = place.center().y()
        painter.fillRect(QRectF(place.x(), middle - 1, place.width(), 2), QColor(theme.PALETTE['edge']))
        if self.session.clip is not None:
            painter.fillRect(QRectF(place.x(), middle - 1, x - place.x(), 2), QColor(theme.PALETTE['text']))
            painter.fillRect(QRectF(x - 2, middle - 8, 4, 16), QColor(theme.PALETTE['live' if playing else 'text']))


class Keys(QWidget):
    """Previous, play, next."""

    def __init__(self, session: Session, *, main: bool = False):
        super().__init__()
        self.session = session
        self.before = key_button('skip-back', texts.PREVIOUS, lambda: session.go(-1))
        self.play = key_button('play', texts.PLAY, session.toggle, role='main' if main else 'icon', width=66 if main else 34)
        self.next = key_button('skip-forward', texts.NEXT, lambda: session.go(1))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        for key in (self.before, self.play, self.next):
            layout.addWidget(key)
        self._icon = 'play'

        session.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        icon = 'pause' if self.session.playing else 'play'
        if icon != self._icon:
            self._icon = icon
            set_icon(self.play, icon, theme.ICON)
            self.play.setIconSize(QSize(theme.ICON, theme.ICON))
            name = texts.PAUSE if icon == 'pause' else texts.PLAY
            self.play.setToolTip(self.play.toolTip().replace(self.play.accessibleName(), name, 1))
            self.play.setAccessibleName(name)
        self.play.setEnabled(len(self.session.queue) > 0)
        self.before.setEnabled(self.session.current is not None)
        self.next.setEnabled(self.session.can_go(1))


class Volume(QWidget):
    def __init__(self, session: Session):
        super().__init__()
        self.session = session
        self.speaker = key_button('speaker-high', texts.MUTE, lambda: session.set_muted(not session.muted))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setPageStep(logic.LOUDER)
        self.slider.setFixedWidth(80)
        self.slider.setAccessibleName(texts.VOLUME)
        self.slider.setToolTip(texts.VOLUME)
        self.slider.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.value = label('', 'data')
        self.value.setFixedWidth(42)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        for part in (self.speaker, self.slider, self.value):
            layout.addWidget(part)
        self.slider.valueChanged.connect(session.set_volume)
        session.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        self.slider.blockSignals(True)
        self.slider.setValue(0 if self.session.muted else self.session.volume)
        self.slider.blockSignals(False)
        muted = self.session.muted
        self.value.setText(texts.MUTED if muted else f'{self.session.volume}%')
        name = texts.UNMUTE if muted else texts.MUTE
        if name != self.speaker.accessibleName():
            self.speaker.setToolTip(self.speaker.toolTip().replace(self.speaker.accessibleName(), name, 1))
            self.speaker.setAccessibleName(name)


class Choice(MenuButton):
    """A menu in the line of controls where one thing is chosen."""

    def __init__(self, text: str, tip: str):
        super().__init__(text, 'menu', tip, up=True)
        self.setProperty('words', True)

    def fill(self, choices, chosen, choose):
        """``choices``: (value, words, why it cannot be chosen)."""
        self.menu.clear()
        for value, name, why_not in choices:
            action: QAction = self.add_action(name, lambda _checked=False, value=value: choose(value), why_not)
            action.setCheckable(True)
            action.setChecked(value == chosen)
            action.setEnabled(not why_not)


class Speed(Choice):
    def __init__(self, session: Session):
        super().__init__(logic.speed_text(1), texts.SPEED)
        self.setAccessibleName(texts.SPEED)
        self.session, self._made = session, None
        self.setFixedWidth(76)
        session.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        if self._made != self.session.speed:
            self._made = self.session.speed
            self.setText(logic.speed_text(self._made))
            self.fill([(speed, logic.speed_text(speed), '') for speed in logic.SPEEDS], self._made, self.session.set_speed)


class Tracks(Choice):
    """Which sound track is heard (``kind`` 'audio') or which subtitles are shown ('subtitles')."""

    def __init__(self, session: Session, kind: str):
        self.kind = kind
        self.tip, self.none = {'audio': (texts.SOUND_TIP, texts.NO_SOUND),
                               'subtitles': (texts.SUBTITLES_TIP, texts.NO_SUBTITLES)}[kind]
        super().__init__(texts.SOUND if kind == 'audio' else texts.SUBTITLES, self.tip)
        self.session, self._made = session, ()
        session.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        clip = self.session.clip
        made = clip, self.session.track(self.kind)
        if made == self._made:
            return
        self._made = made
        tracks = getattr(clip, self.kind) if clip is not None else ()
        choices = [(number, name, '' if getattr(track, 'text', True) else texts.PICTURE_SUBTITLES)
                   for number, (name, track) in enumerate(zip(track_names(tracks), tracks))]
        if self.kind == 'subtitles':
            choices.insert(0, (None, texts.SUBTITLES_OFF, ''))
        self.fill(choices, made[1], lambda number: self.session.set_track(self.kind, number))
        self.setEnabled(len(choices) > 1)
        self.setToolTip(texts.NOTHING_OPEN if clip is None else self.none if not tracks else
                        texts.ONE_SOUND if len(choices) < 2 else self.tip)


class Clock(QWidget):
    """The time now, large on the page, and the whole length."""

    def __init__(self, session: Session, *, large: bool = False):
        super().__init__()
        self.session = session
        self.now, self.length = label('', 'clock' if large else 'figures'), label('', 'data')
        self.now.setAccessibleName(texts.NOW)
        self.length.setAccessibleName(texts.LENGTH)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8 if large else 6)
        layout.addWidget(self.now)
        layout.addWidget(self.length, 0, Qt.AlignmentFlag.AlignBottom if large else Qt.AlignmentFlag.AlignVCenter)
        if large:
            self.length.setContentsMargins(0, 0, 0, 7)      # its figures stand on the large ones' line
        session.moved.connect(self.refresh)
        session.changed.connect(self.refresh)
        self.refresh()

    def refresh(self, *_):
        length = words.clock(self.session.seconds)
        now = words.clock(self.session.position)
        if now != self.now.text():
            self.now.setText(now)
        if length != self.length.text():
            self.length.setText(length)
            self.now.setMinimumWidth(0)
            self.now.ensurePolished()
            self.now.setMinimumWidth(self.now.fontMetrics().horizontalAdvance('0' * len(length)))    # nothing beside it moves


