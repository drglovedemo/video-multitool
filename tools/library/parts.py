"""Small pieces of the Library page: words that give way, a video's own frames, a cover, a sign with words."""
from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QEvent, QObject, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QToolTip, QWidget

from core import frames, icons, media, strip, tags, theme
from core.errors import MultitoolError
from core.widgets import label

from .background import Background

LIST_PICTURE = 64, 36           # px: a picture in the list
SHARPNESS = 2                   # pictures are made for screens up to this scale
KEPT_PICTURES = 600


class ShortLabel(QLabel):
    """One line of words that is shortened when the room ends, whole in the tooltip. Only what is painted is shortened."""

    def __init__(self, role: str | None = None, kind: str = '', where=Qt.TextElideMode.ElideMiddle):
        super().__init__()
        self.where = where
        if role:
            self.setProperty('role', role)
        if kind:
            self.setProperty('kind', kind)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)

    def set_words(self, text: str):
        self.setText(' '.join(text.split()))
        self.setAccessibleName(self.text())

    def shown_text(self) -> str:
        return self.fontMetrics().elidedText(self.text(), self.where, self.contentsRect().width())

    def is_cut(self) -> bool:
        return self.shown_text() != self.text()

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        painter = QPainter(self)
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(self.contentsRect(), int(self.alignment() | Qt.AlignmentFlag.AlignVCenter), self.shown_text())

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            QToolTip.showText(event.globalPos(), self.text() if self.is_cut() else '', self)
            return True
        return super().event(event)


class Sign(QWidget):
    """A sign and the words it belongs to: a check mark, or an amber triangle for what needs attention."""

    def __init__(self, role: str = 'strong'):
        super().__init__()
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(8)
        self.sign, self.words = QLabel(), label('', role, wrap=True)
        self.sign.setFixedSize(18, 20)
        line.addWidget(self.sign, 0, Qt.AlignmentFlag.AlignTop)
        line.addWidget(self.words, 1)
        self._drawn = 'check', 'text'
        theme.bind(self.sign, self._draw)

    def say(self, text: str, sign: str = 'check', colour: str = 'text'):
        self.words.setText(text)
        self._drawn = sign, colour
        self._draw()
        self._keep_height()

    def resizeEvent(self, event):       # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._keep_height()

    def _keep_height(self):
        """All its lines, always: in a small window Qt may take the room from words that wrap, before anything that scrolls."""
        wide = self.width() - self.sign.width() - self.layout().spacing()
        self.setMinimumHeight(max(self.sign.height(), self.words.heightForWidth(wide)))

    def _draw(self):
        sign, colour = self._drawn
        self.sign.setPixmap(icons.line_icon(sign, theme.PALETTE[colour], 18))


class Strip(QWidget):
    """The chosen video as its own frames. ``hold``: while the file is being saved nothing may read it; what is there stays."""

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.frames, self._held, self.state, self.done = None, None, 'done', 1.0
        self.setFixedHeight(strip.HEIGHT)

    def show_clip(self, clip):
        self.release()
        if clip is not None and clip.video is not None:
            self.frames = strip.Frames.of(clip)
            self.frames.ready.connect(self.update)
        self.set_state('done')
        self._fit()

    def set_state(self, state: str, done: float = 1.0):
        self.state, self.done = state, done
        if state == 'working' and self._held is None and self.frames is not None:
            self._held = _Held(self.frames)
            self.frames.drop()
        elif state != 'working':
            self._held = None
        self.update()

    def release(self):
        if self.frames is not None:
            self.frames.ready.disconnect(self.update)
            self.frames.drop()
        self.frames = self._held = None
        self.update()

    def _fit(self):
        upright = bool(self.frames and self.frames.clip.video.upright)
        self.setFixedHeight(round(strip.layout(self.width() or 340, upright)[2]) + 4)

    def resizeEvent(self, event):       # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        if event.oldSize().width() != event.size().width():
            self._fit()

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        painter, place = QPainter(self), QRectF(self.rect()).adjusted(1, 2, -1, -2)
        shown = self._held or self.frames
        if shown is None:
            count, wide, high = strip.layout(place.width(), False)
            for number in range(count):
                painter.fillRect(QRectF(place.x() + number * (wide + theme.GAP), place.y(), wide, high), QColor(theme.PALETTE['raised']))
        else:
            strip.paint(painter, place, shown, done=self.done, state=self.state)


class _Held:
    """The pictures a strip has now, without asking for more."""

    def __init__(self, shown):
        self.clip, self._shown = shown.clip, shown

    def want(self, _count, _upright):
        pass

    def at(self, part: float):
        return self._shown.at(part)


class CoverView(QWidget):
    """A cover, whole, in a square place; without one an outline."""

    def __init__(self, side: int):
        super().__init__()
        self.image: QImage | None = None
        self.setFixedSize(side, side)

    def show_image(self, image: QImage | None, name: str = ''):
        self.image = image if image is not None and not image.isNull() else None
        self.setAccessibleName(name)
        self.update()

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        painter = QPainter(self)
        if self.image is None:
            painter.setPen(QColor(theme.PALETTE['line']))
            painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        else:
            paint_whole(painter, self.image, QRectF(self.rect()), top_left=True)


def paint_whole(painter: QPainter, image: QImage, place: QRectF, top_left: bool = False):
    """All of the picture, as large as fits."""
    scale = min(place.width() / image.width(), place.height() / image.height())
    wide, high = image.width() * scale, image.height() * scale
    x, y = (0, 0) if top_left else ((place.width() - wide) / 2, (place.height() - high) / 2)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(QRectF(place.x() + x, place.y() + y, wide, high), image)
    painter.restore()


def fitted(cover: tags.Cover | None, side: int) -> QImage | None:
    """A cover as a picture no larger than this (also off the window's thread); None if it cannot be drawn."""
    image = QImage.fromData(cover.data) if cover else QImage()
    if image.isNull():
        return None
    if max(image.width(), image.height()) > side:
        image = image.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return image


class Pictures(QObject):
    """The small pictures of the list: a file's cover, else a frame of the video. Made when they are first painted."""
    arrived = Signal()

    def __init__(self, background: Background):
        super().__init__()
        self.background = background
        self.leave_alone = ''               # the key of the video that is being saved: nothing may read it
        self._made: OrderedDict[tuple, tuple[QImage | None, bool]] = OrderedDict()

    @staticmethod
    def _key(video) -> tuple:
        return 'picture', video.key, video.changed

    def of(self, video) -> tuple[QImage | None, bool]:
        """(the picture or None while it is not there, whether it is the cover)."""
        key = self._key(video)
        if key in self._made:
            self._made.move_to_end(key)
            return self._made[key]
        if video.ready and not video.away and not video.problem and video.key != self.leave_alone:
            path, cover, seconds = video.path, video.cover, video.seconds
            self.background.ask(key, lambda cancel: _picture(path, cover, seconds, cancel), self._arrived)
        return None, False

    def _arrived(self, key, result):
        self._made[key] = (None, False) if isinstance(result, Exception) else result
        while len(self._made) > KEPT_PICTURES:
            self._made.popitem(last=False)
        self.arrived.emit()


def _picture(path, cover: bool, seconds, cancel) -> tuple[QImage | None, bool]:
    height = LIST_PICTURE[1] * SHARPNESS
    if cover:
        try:
            if tags.family(path) and (image := fitted(tags.read(path).cover, LIST_PICTURE[0] * SHARPNESS)) is not None:
                return image, True
        except MultitoolError:
            pass                                # no cover this app can read: a frame instead
    clip = media.read(path, cancel=cancel)
    picture = frames.small(clip, (seconds or 0) * 0.3, height=height, cancel=cancel) if clip.video else None
    return (strip.image(picture) if picture else None), False
