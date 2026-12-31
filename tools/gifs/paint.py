"""Writing still pictures and drawing the contact sheet. Qt's painting on plain images: no widget, so jobs may call it.

A sheet is a file, so its look is fixed (``theme.SHEET``): nearly black, the app's own fonts, whatever the window shows.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter

from core import fonts, theme
from core.errors import FileProblem

from . import logic, texts

JPG_QUALITY = 95


@dataclass(frozen=True)
class Cell:
    picture: QImage         # already at the cell's size
    words: str              # its time


def image(picture) -> QImage:
    """A core.frames.Picture as a QImage of its own."""
    return QImage(picture.rgb, picture.width, picture.height, 3 * picture.width, QImage.Format.Format_RGB888).copy()


def save(made: QImage, path: Path, kind: str):
    """As PNG (nothing lost) or JPG (95)."""
    quality = JPG_QUALITY if kind == logic.JPG else -1
    if not made.save(str(path), 'JPEG' if kind == logic.JPG else 'PNG', quality):
        raise FileProblem(texts.NOT_WRITTEN)


def sheet(layout: logic.Sheet, title: str, facts: str, cells: list[Cell]) -> QImage:
    """The grid: the video's name and facts on top, then the frames from left to right, each with its time under it."""
    fonts.load()
    colours = theme.SHEET
    made = QImage(layout.width, layout.height, QImage.Format.Format_RGB888)
    if made.isNull():
        raise FileProblem(texts.SHEET_TOO_BIG)
    made.fill(QColor(colours['ground']))
    painter = QPainter(made)
    painter.setRenderHints(QPainter.RenderHint.TextAntialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    room = layout.width - 2 * layout.margin
    name_font, data_font, time_font = theme.font(26, 600), theme.font(16, mono=True), theme.font(15, mono=True)
    painter.setFont(name_font)
    painter.setPen(QColor(colours['text']))
    shortened = QFontMetrics(name_font).elidedText(title, Qt.TextElideMode.ElideMiddle, room)
    painter.drawText(QRectF(layout.margin, layout.margin - 6, room, 36), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                     shortened)
    painter.setFont(data_font)
    painter.setPen(QColor(colours['muted']))
    painter.drawText(QRectF(layout.margin, layout.margin + 34, room, 24), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                     facts)
    wide, high = layout.cell
    grid = layout.across * wide + (layout.across - 1) * layout.gap
    left = (layout.width - grid) // 2
    painter.setFont(time_font)
    for number, cell in enumerate(cells):
        row, column = divmod(number, layout.across)
        x = left + column * (wide + layout.gap)
        y = layout.margin + layout.head + row * (high + layout.line + layout.gap)
        painter.drawImage(QRectF(x, y, wide, high), cell.picture)
        painter.setPen(QColor(colours['text']))
        painter.drawText(QRectF(x, y + high + 4, wide, layout.line - 4),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, cell.words)
    painter.end()
    return made
