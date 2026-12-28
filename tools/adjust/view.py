"""The picture of the result, live: the player's picture turned, mirrored and cropped at once, and as soon as it stands still the
exact picture ffmpeg makes with the filters of the saved file. While the crop is on and nothing plays, the whole picture is
shown with the frame to drag on it."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QTransform

from core import strip, theme
from core.playback import Picture, Player
from core.playback.errands import Errands

from . import logic, preview, texts

_WAIT = 160                     # ms without a change before the exact picture is made
_CORNER = 8                     # px: the squares to drag
_GRAB = 14                      # px around a corner that take hold of it
_STEP, _BIG_STEP = 2, 16        # px of the video one arrow key moves the frame


class View(Picture):
    cropped = Signal(object)        # a logic.Crop the user made by dragging or with the keys
    let_go = Signal()               # the end of that: the mouse or the key is let go

    def __init__(self, player: Player, parent=None):
        super().__init__(player, parent)
        self.clip = None
        self.choices = logic.Choices()
        self.cropping = False
        self.shape: tuple[int, int] | None = None
        self._exact: tuple[tuple, QImage] | None = None
        self._asked: tuple | None = None
        self._held = None                   # ('move', start point, crop) or ('corner', anchor)
        self._errands = Errands()
        self._settle = QTimer(self, interval=_WAIT, singleShot=True, timeout=self._ask)
        self.setAccessibleName(texts.PICTURE)
        self.setMouseTracking(True)
        player.moved.connect(self._later)
        player.state_changed.connect(self._later)

    # ----- what to show -----
    def show_clip(self, clip):
        self.clip, self._exact, self._asked, self._held = clip, None, None, None
        self._errands.forget_all()
        self.update()

    def show_choices(self, choices: logic.Choices, cropping: bool, shape):
        self.choices, self.cropping, self.shape = choices, cropping, shape
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus if cropping else Qt.FocusPolicy.NoFocus)
        self.setAccessibleName(texts.CROP_FRAME if cropping else texts.PICTURE)
        self.setAccessibleDescription(texts.CROP_HELP if cropping else '')
        self._later()

    def close_view(self):
        self._settle.stop()
        self._errands.forget_all()
        self.clip = self._exact = None

    def editing(self) -> bool:
        return self.cropping and not self.player.playing and self.clip is not None

    def busy(self) -> bool:
        """The exact picture of what is chosen is not there yet."""
        return self.clip is not None and not self.player.playing and (
            self._exact is None or self._exact[0] != self._key())

    def _turned(self) -> tuple[int, int]:
        return logic.turned_size(self.clip, self.choices.turn)

    def _shown_size(self) -> tuple[int, int]:
        """The picture as it is on the screen now: all of the turned one, or only the result."""
        return self._turned() if self.editing() else logic.result_size(self.clip, self.choices)

    def place(self) -> QRectF:
        if self.clip is None:
            return QRectF()
        width, height = self._shown_size()
        inside = QRectF(self.rect()).adjusted(_CORNER, _CORNER, -_CORNER, -_CORNER)     # room for the corners
        scale = min(inside.width() / width, inside.height() / height)
        wide, high = width * scale, height * scale
        return QRectF(inside.x() + (inside.width() - wide) / 2, inside.y() + (inside.height() - high) / 2, wide, high)

    # ----- the exact picture -----
    def _key(self) -> tuple:
        ratio = self.devicePixelRatioF()
        choices = self.choices
        crop = None if self.editing() else logic.real_crop(self.clip, choices)
        return (str(self.clip.path), round(self.player.position, 3), choices.turn, choices.mirror, crop,
                logic.result_size(self.clip, choices) if not self.editing() else None,
                round(self.width() * ratio), round(self.height() * ratio))

    def _later(self, *_):
        self.update()
        if self.clip is not None:
            self._settle.start()

    def _ask(self):
        if self.clip is None or self.player.playing or not self.isVisible():
            return
        if self.player.busy:
            self._settle.start()
            return
        key = self._key()
        if key == self._asked:
            return
        self._asked = key
        clip, choices, at, editing = self.clip, self.choices, self.player.position, self.editing()
        width, height = key[-2], key[-1]
        self._errands.send('exact', lambda cancel: (key, strip.image(preview.frame(
            clip, choices, at, max_width=width, max_height=height, crop=not editing, cancel=cancel))), self._arrived_exact)

    def _arrived_exact(self, found):
        if found is None:
            self._asked = None              # it could not be made: the player's picture stays
            return
        self._exact = found
        self.update()

    # ----- painting -----
    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme.PALETTE[self.backdrop]))
        if self.clip is None:
            return
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(self._in)
        target = self.place()
        if self._exact is not None and self._exact[0] == self._key():
            painter.drawImage(target, self._exact[1])
        else:
            self._draw_live(painter, target)
        if self.editing():
            self._draw_frame(painter, target)

    def _draw_live(self, painter: QPainter, target: QRectF):
        picture = self.shown()
        if picture is None:
            return
        if self.choices.turn or self.choices.mirror:            # (Qt does the last one named first: turn, then mirror)
            picture = picture.transformed(QTransform().scale(-1 if self.choices.mirror else 1, 1).rotate(self.choices.turn))
        width, height = self._turned()
        crop = None if self.editing() else logic.real_crop(self.clip, self.choices)
        source = QRectF(picture.rect())
        if crop is not None:
            x, y = picture.width() / width, picture.height() / height
            source = QRectF(crop.x * x, crop.y * y, crop.width * x, crop.height * y)
        painter.drawImage(target, picture, source)

    def frame_rect(self) -> QRectF:
        """The crop frame in the widget."""
        target = self.place()
        width, height = self._turned()
        crop = logic.real_crop(self.clip, self.choices) or logic.Crop(0, 0, width, height)
        scale = target.width() / width
        return QRectF(target.x() + crop.x * scale, target.y() + crop.y * scale, crop.width * scale, crop.height * scale)

    def _draw_frame(self, painter: QPainter, target: QRectF):
        frame = self.frame_rect()
        veil = QColor(Qt.GlobalColor.black)                             # over a picture: the same in both palettes
        veil.setAlpha(150)
        for side in (QRectF(target.x(), target.y(), target.width(), frame.y() - target.y()),
                     QRectF(target.x(), frame.bottom(), target.width(), target.bottom() - frame.bottom()),
                     QRectF(target.x(), frame.y(), frame.x() - target.x(), frame.height()),
                     QRectF(frame.right(), frame.y(), target.right() - frame.right(), frame.height())):
            painter.fillRect(side, veil)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for colour, width in ((Qt.GlobalColor.black, 3), (Qt.GlobalColor.white, 1)):    # seen on any picture
            painter.setPen(QPen(QColor(colour), width))
            painter.drawRect(frame)
        for x, y in self._corners(frame):
            square = QRectF(x - _CORNER / 2, y - _CORNER / 2, _CORNER, _CORNER)
            painter.fillRect(square, QColor(Qt.GlobalColor.white))
            painter.setPen(QPen(QColor(Qt.GlobalColor.black), 1))
            painter.drawRect(square)
        if self.hasFocus():
            painter.setPen(QPen(QColor(theme.PALETTE['text']), theme.FRAME, Qt.PenStyle.DotLine))
            painter.drawRect(self.rect().adjusted(1, 1, -1, -1))

    @staticmethod
    def _corners(frame: QRectF):
        return ((frame.left(), frame.top()), (frame.right(), frame.top()), (frame.left(), frame.bottom()),
                (frame.right(), frame.bottom()))

    # ----- dragging and keys -----
    def _in_video(self, point: QPointF) -> tuple[float, float]:
        target, (width, height) = self.place(), self._turned()
        scale = width / target.width()
        return (min(width, max(0.0, (point.x() - target.x()) * scale)),
                min(height, max(0.0, (point.y() - target.y()) * scale)))

    def _grabbed(self, point: QPointF):
        """('corner', the opposite corner in video pixels), ('move', ...) or None."""
        frame = self.frame_rect()
        corners = self._corners(frame)
        for number, (x, y) in enumerate(corners):
            if abs(point.x() - x) <= _GRAB and abs(point.y() - y) <= _GRAB:
                crop = logic.real_crop(self.clip, self.choices) or logic.Crop(0, 0, *self._turned())
                across = crop.x + crop.width if number in (0, 2) else crop.x
                down = crop.y + crop.height if number in (0, 1) else crop.y
                return 'corner', (across, down), number
        if frame.contains(point):
            return 'move', self._in_video(point), logic.real_crop(self.clip, self.choices)
        return None

    def mousePressEvent(self, event):
        if self.editing() and event.button() == Qt.MouseButton.LeftButton:
            self._held = self._grabbed(event.position())

    def mouseMoveEvent(self, event):
        if not self.editing():
            self.unsetCursor()
            return
        point = event.position()
        if self._held is None:
            over = self._grabbed(point)
            shape = None if over is None else (Qt.CursorShape.SizeAllCursor if over[0] == 'move' else
                                               Qt.CursorShape.SizeFDiagCursor if over[2] in (0, 3) else
                                               Qt.CursorShape.SizeBDiagCursor)
            self.unsetCursor() if shape is None else self.setCursor(shape)
            return
        size = self._turned()
        if self._held[0] == 'corner':
            self.cropped.emit(logic.stretch_crop(self._held[1], self._in_video(point), size, self.shape))
        elif self._held[2] is not None:
            start, crop = self._held[1], self._held[2]
            now = self._in_video(point)
            self.cropped.emit(logic.move_crop(crop, round(now[0] - start[0]), round(now[1] - start[1]), size))

    def mouseReleaseEvent(self, _event):
        if self._held is not None:
            self._held = None
            self.let_go.emit()

    def keyReleaseEvent(self, event):
        super().keyReleaseEvent(event)
        if event.key() in self._ARROWS and not event.isAutoRepeat():
            self.let_go.emit()

    _ARROWS = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}

    def event(self, event):
        if event.type() == QEvent.Type.ShortcutOverride and self.editing() and event.key() in self._ARROWS:
            event.accept()                  # the arrows move the frame, not the video
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        way = self._ARROWS.get(event.key())
        if way is None or not self.editing():
            super().keyPressEvent(event)
            return
        size = self._turned()
        crop = logic.real_crop(self.clip, self.choices) or logic.Crop(0, 0, *size)
        step = _BIG_STEP if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else _STEP
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            anchor = (crop.x, crop.y)
            point = (crop.x + crop.width + way[0] * step, crop.y + crop.height + way[1] * step)
            if self.shape is not None and way[0] == 0:          # up and down change the width with it
                point = (crop.x + (crop.height + way[1] * step) * self.shape[0] / self.shape[1], point[1])
            elif self.shape is not None:
                point = (point[0], crop.y + (crop.width + way[0] * step) * self.shape[1] / self.shape[0])
            self.cropped.emit(logic.stretch_crop(anchor, point, size, self.shape))
        else:
            self.cropped.emit(logic.move_crop(crop, way[0] * step, way[1] * step, size))

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._later()

    def showEvent(self, event):
        super().showEvent(event)
        self._later()                       # what could not be made while the page was away
