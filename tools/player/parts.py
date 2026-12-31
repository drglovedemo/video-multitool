"""Small parts the page, the full screen and the small window are built from."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLineEdit, QMenu, QSizePolicy, QSlider, QStyle, QStyleOptionSlider, QToolTip,
                               QVBoxLayout, QWidget)

from core import motion, moves, strip, theme, words
from core.playback import Picture
from core.subtitles.cues import KINDS as SUBTITLES
from core.widgets import MenuButton, button, label, set_icon

from . import logic, texts
from .session import Session

FAST_PICTURE = False        # large videos drawn by the graphics card (core.playback): off until it was seen on a real screen
WAITS = 220                 # ms after a click on the picture: the second one of a double click may come
SLOW = 300                  # ms a file may take to open before the page says that it does
NOTCH = 120                 # what one step of a mouse wheel turns; a touchpad sends many small parts of it
LINE = 22                   # px: the height of the plain seek line
COVER_STAYS = 800           # ms the cover of the song before waits for the next one


def choose_words(session: Session, parent):
    """A subtitle file for the video that is open."""
    if session.current is None:
        return
    kinds = ' '.join(f'*{suffix}' for suffix in SUBTITLES)
    chosen, _ = QFileDialog.getOpenFileName(parent, texts.CHOOSE_WORDS_TITLE, str(session.current.path.parent), f'{texts.WORDS_FILES} ({kinds})')
    if chosen:
        session.add([chosen])


def key_button(icon: str, name: str, slot, *, role: str = 'icon', width: int = 34):
    """A button with an icon alone."""
    made = button('', slot, role, name)
    made.setAccessibleName(name)
    set_icon(made, icon, theme.ICON)
    made.setIconSize(QSize(theme.ICON, theme.ICON))
    made.setFixedWidth(width)
    return made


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
        self._turned = 0                        # of the wheel, since the last step
        self._clicked = False                   # the click before did something that a double click takes back
        self._click = QTimer(self, singleShot=True, interval=min(WAITS, QApplication.doubleClickInterval()), timeout=self._was_click)
        self._cover = self._cover_before = None, None, None     # the song's cover, the room it has, how it looks there; that of the song before
        self._cover_part = 1.0                  # how far the one has gone over into the other
        self._cover_waits = QTimer(self, singleShot=True, interval=COVER_STAYS, timeout=self._cover_leaves)
        self._slow = QTimer(self, singleShot=True, interval=SLOW, timeout=self._say_opening)
        session.changed.connect(self._say)
        self._say()

    def _say(self):
        clip = self.session.clip
        cover = self.session.cover
        waits = cover is None and self._cover[0] is not None and (self.session.opening or self.session.cover_coming)
        if waits and not self._cover_waits.isActive():
            self._cover_waits.start()
        elif not waits:
            self._cover_waits.stop()
            self._next_cover(cover)
        if self.session.opening:                # over the picture of the video before it would only flash up
            if not self._slow.isActive() and self.hint.text() != texts.OPENING:
                self.hint.setText('')
                self._slow.start()
            return
        self._slow.stop()
        self.hint.setText('' if self.session.cover is not None or self.session.cover_coming else
                          texts.ONLY_SOUND if clip is not None and clip.video is None else
                          texts.CHOOSE_ONE if clip is None and not self.session.notice else '')

    def _say_opening(self):
        if self._cover[0] is None:              # never across a cover that is still seen
            self.hint.setText(texts.OPENING)

    def _cover_leaves(self):
        """The next one has not come: it goes alone."""
        self._next_cover(None)
        if self.session.opening:
            self._say_opening()

    def _next_cover(self, cover):
        """The cover that is seen goes softly over into this one (None: there is none)."""
        if cover is self._cover[0]:
            return
        self._cover_before, self._cover = self._cover, (cover, None, None)
        if self.isVisible() and motion.enabled():
            motion.tween(self, 'cover', 0.0, 1.0, self._cover_goes, duration=motion.NORMAL, done=lambda: self._cover_goes(1.0))
        else:
            motion.stop(self, 'cover')
            self._cover_goes(1.0)

    def _cover_goes(self, part: float):
        self._cover_part = part
        if part >= 1.0:
            self._cover_before = None, None, None
        self.update()

    def mousePressEvent(self, event):           # noqa: N802
        self._pressed = event.button() == Qt.MouseButton.LeftButton

    def mouseReleaseEvent(self, event):         # noqa: N802
        if self._pressed and event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self._clicked = False
            self._click.start()                 # not yet: before the full screen it would be heard stopping and going on
        self._pressed = False

    def _was_click(self):
        self._clicked = True
        self.session.toggle()

    def mouseDoubleClickEvent(self, event):     # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            if self._clicked:                   # the second click came late: take back what the first one did
                self.session.toggle()
            self._click.stop()
            self._clicked = False
            self.double_clicked.emit()

    def wheelEvent(self, event):                # noqa: N802
        turned = event.angleDelta().y()
        self._turned = turned + (self._turned if turned * self._turned > 0 else 0)
        steps = int(self._turned / NOTCH)
        if steps:
            self._turned -= steps * NOTCH
            self.session.louder(steps)

    def _paint(self, painter):
        super()._paint(painter)
        self._cover_before = self._draw_cover(painter, self._cover_before, 1 - self._cover_part)
        self._cover = self._draw_cover(painter, self._cover, self._cover_part)

    def _draw_cover(self, painter, cover: tuple, opacity: float) -> tuple:
        """Fitted, never larger than it is. Gives back what it looks like in this room, for the next time."""
        whole, room, picture = cover
        if whole is None:
            return cover
        ratio = self.devicePixelRatioF()
        there = (self.size() * ratio).boundedTo(whole.size())
        if room != there:
            picture = whole.scaled(there, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        wide, high = picture.width() / ratio, picture.height() / ratio
        painter.setOpacity(opacity)
        painter.drawImage(QRectF((self.width() - wide) / 2, (self.height() - high) / 2, wide, high), picture)
        painter.setOpacity(1.0)
        return whole, there, picture

    def contextMenuEvent(self, event):          # noqa: N802
        self.open_menu(event.globalPos())

    def open_menu(self, spot) -> QMenu | None:
        session, clip = self.session, self.session.clip
        if clip is None:
            return None
        menu = QMenu(self)
        menu.aboutToHide.connect(menu.deleteLater)
        menu.addAction(texts.PAUSE if session.playing else texts.PLAY, session.toggle)
        if clip.video is not None:
            menu.addAction(texts.COPY_PICTURE, session.copy_picture)
            menu.addAction(texts.CHOOSE_WORDS, lambda: choose_words(session, self.window()))
        menu.addAction(texts.FILE_INFO, lambda: session.inform(session.current))
        if session.chapters:
            chapters, now = menu.addMenu(texts.CHAPTERS), session.chapter_name(session.position)
            for start, _name in session.chapters:
                name = session.chapter_name(start)
                line = texts.CHAPTER_LINE.format(time=words.clock(start), name=name).replace('&', '&&')
                action = chapters.addAction(line, lambda start=start: session.seek(start))
                action.setCheckable(True)
                action.setChecked(name == now)
        menu.popup(spot)
        return menu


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
            with moves.change(self, pressed=True):      # from one video to the next it does not fall to a line in between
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
        high = strip.layout(max(300, self.width()) - 2 * self.margin, False, strip.bar_room(self))[2] if self.with_frames else LINE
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
        name = self.session.chapter_name(seconds)
        QToolTip.showText(event.globalPosition().toPoint(), texts.CHAPTER_LINE.format(time=words.clock(seconds), name=name).rstrip(), self)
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
                        state='working' if playing else 'paused', gives=strip.bar_room(self))
            self._marks(painter, place.y(), place.height())
            if theme.look().playhead:
                strip.playhead(painter, x, 1, self.height() - 1)
            else:
                painter.fillRect(QRectF(x - 1, place.y() - theme.FRAME, 2, place.height() + 2 * theme.FRAME),
                                 QColor(theme.PALETTE['live' if playing else 'text']))
            return
        middle = place.center().y()
        painter.fillRect(QRectF(place.x(), middle - 1, place.width(), 2), QColor(theme.PALETTE['edge']))
        self._marks(painter, middle - 4, 8)
        if self.session.clip is not None:
            painter.fillRect(QRectF(place.x(), middle - 1, x - place.x(), 2), QColor(theme.PALETTE['text']))
            knob = QRectF(x - 7, middle - 7, 14, 14) if theme.look().corner else QRectF(x - 2, middle - 8, 4, 16)
            theme.fill(painter, knob, theme.PALETTE['live' if playing else 'text'], min(7, theme.look().corner))


    def _marks(self, painter: QPainter, y: float, high: float):
        """Where a chapter begins: a light line between two dark ones, to be seen on any picture."""
        for start, _name in self.session.chapters:
            if start > 0:
                x = round(self.x_of(start))
                painter.fillRect(QRectF(x - 1, y, 3, high), QColor(theme.PALETTE['ground']))
                painter.fillRect(QRectF(x, y, 1, high), QColor(theme.PALETTE['text']))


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


class VolumeLine(QSlider):
    """A click anywhere on it goes straight there, dragging follows the mouse, and the whole height takes clicks, not only the line."""

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setFixedHeight(theme.KEY)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def value_at(self, x: float) -> int:
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        knob = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle, self).width()
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), round(x - knob / 2), max(1, self.width() - knob))

    def mousePressEvent(self, event):           # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self.setValue(self.value_at(event.position().x()))

    def mouseMoveEvent(self, event):            # noqa: N802
        if self.isSliderDown():
            self.setValue(self.value_at(event.position().x()))

    def mouseReleaseEvent(self, event):         # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(False)


class Volume(QWidget):
    def __init__(self, session: Session):
        super().__init__()
        self.session = session
        self.speaker = key_button('speaker-high', texts.MUTE, lambda: session.set_muted(not session.muted))
        self.slider = VolumeLine()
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
            set_icon(self.speaker, 'speaker-x' if muted else 'speaker-high', theme.ICON)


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
    """Which sound track is heard (``kind`` 'audio'), and where, or which subtitles are shown ('subtitles')."""

    def __init__(self, session: Session, kind: str):
        self.kind = kind
        self.tip, self.none = {'audio': (texts.SOUND_TIP, texts.NO_SOUND),
                               'subtitles': (texts.SUBTITLES_TIP, texts.NO_SUBTITLES)}[kind]
        super().__init__(texts.SOUND if kind == 'audio' else texts.SUBTITLES, self.tip)
        self.session, self._made = session, ()
        if kind == 'audio':                                     # the button's own direction would put the submenu's arrow on its words
            self.menu.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.places = QMenu(texts.OUTPUT, self.menu)            # where the sound goes
        self.places.setToolTipsVisible(True)
        session.changed.connect(self.refresh)
        session.outputs_changed.connect(self.refresh)
        self.refresh()

    def _outputs(self) -> tuple:
        """The outputs to choose from, when there is a choice: (key, name) of each, and the chosen one."""
        outputs, clip = self.session.outputs, self.session.clip
        if self.kind != 'audio' or clip is None or not clip.audio or not outputs.key and len(outputs.there) < 2:
            return ()
        return tuple((output.key, output.name) for output in outputs.there), outputs.key, outputs.name, outputs.missing

    def _fill_places(self, outputs: tuple):
        there, key, name, missing = outputs
        used = self.session.outputs.used
        self.places.clear()
        rows = [('', texts.OUTPUT_OWN, not key), *((other, called, used is not None and other == used.key) for other, called in there)]
        if key and used is None:
            rows.append((key, texts.OUTPUT_MISSING.format(name=name) if missing else name, True))
        for choice, called, chosen in rows:
            action = self.places.addAction(called.replace('&', '&&'))
            action.setCheckable(True)
            action.setChecked(chosen)
            action.triggered.connect(lambda _on, choice=choice, called=dict(there).get(choice, name): self.session.choose_output(choice, called))

    def refresh(self):
        clip, outputs = self.session.clip, self._outputs()
        made = clip, self.session.track(self.kind), tuple(self.session.current.words) if clip is not None else (), outputs
        if made == self._made:
            return
        self._made = made
        there = self.session.choices(self.kind)
        choices = [(choice, name, '' if can else texts.PICTURE_SUBTITLES) for choice, name, can in there]
        words_too = self.kind == 'subtitles' and clip is not None and clip.video is not None
        if self.kind == 'subtitles':
            choices.insert(0, (None, texts.SUBTITLES_OFF, ''))
        self.fill(choices, made[1], lambda choice: self.session.set_track(self.kind, choice))
        if words_too:
            self.menu.addSeparator()
            self.add_action(texts.CHOOSE_WORDS, lambda: choose_words(self.session, self.window()))
        if outputs:
            self._fill_places(outputs)
            self.menu.addSeparator()
            self.menu.addMenu(self.places)
        self.setEnabled(words_too or len(choices) > 1 or bool(outputs))
        self.setToolTip(texts.NOTHING_OPEN if clip is None else texts.SOUND_HAS_NONE if self.kind == 'subtitles' and clip.video is None
                        else self.none if not there else texts.ONE_SOUND if len(choices) < 2 and not outputs else self.tip)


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


class Line(QLineEdit):
    """A line to write in that is there only while it is needed: Esc or ``left`` empty is through with it."""
    over = Signal()
    left = Signal()
    down = Signal()

    def __init__(self, name: str):
        super().__init__()
        self.setPlaceholderText(name)
        self.setAccessibleName(name)

    def keyPressEvent(self, event):         # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.over.emit()
        elif event.key() == Qt.Key.Key_Down:
            self.down.emit()
        else:
            super().keyPressEvent(event)

    def focusOutEvent(self, event):         # noqa: N802
        super().focusOutEvent(event)
        if event.reason() not in (Qt.FocusReason.PopupFocusReason, Qt.FocusReason.ActiveWindowFocusReason):
            self.left.emit()


class Sign(QWidget):
    """A few words over the picture for a moment: what a key did while the controls are hidden."""
    STAYS = 1200                # ms

    def __init__(self, session: Session, parent):
        super().__init__(parent)
        self.text = ''
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._goes = QTimer(self, singleShot=True, interval=self.STAYS, timeout=lambda: moves.show(self, False))
        self.hide()
        session.said.connect(self.say)

    def say(self, text: str):
        if not text or not self.window().isVisible():
            return
        font = theme.font(theme.BODY, 500)
        metrics = QFontMetrics(font)
        room = self.parentWidget().width() - 2 * theme.SIDE
        self.text = metrics.elidedText(text, Qt.TextElideMode.ElideMiddle, room - 24)
        self.setFont(font)
        self.setAccessibleName(text)
        self.resize(min(room, metrics.horizontalAdvance(self.text) + 24), metrics.height() + 14)
        self.move((self.parentWidget().width() - self.width()) // 2, theme.SIDE)
        self._goes.start(max(self.STAYS, 45 * len(text)))
        moves.show(self, True, duration=motion.MENU)
        self.raise_()
        self.update()

    def paintEvent(self, _event):       # noqa: N802
        painter = QPainter(self)
        theme.fill(painter, self.rect(), theme.PALETTE['raised'], theme.look().corner)
        painter.setPen(QColor(theme.PALETTE['text']))
        painter.setFont(self.font())
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text)
