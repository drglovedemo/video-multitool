"""Made-up footage for the README's pictures (``design/preview.py``): landscapes drawn with Qt and joined by ffmpeg. Nothing here is
filmed or taken from anybody, so the pictures can be shown anywhere."""
from __future__ import annotations

import math
import random
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPen, QPolygonF, QRadialGradient

WIDE, HIGH = 1280, 720
EACH = 4                    # seconds a drawn frame stays


def _tone(colour, alpha: int) -> QColor:
    made = QColor(colour)
    made.setAlpha(alpha)
    return made


def _sky(p, *colours, down=1.0):
    fill = QLinearGradient(0, 0, 0, HIGH * down)
    for number, colour in enumerate(colours):
        fill.setColorAt(number / (len(colours) - 1), QColor(colour))
    p.fillRect(0, 0, WIDE, HIGH, fill)


def _glow(p, x, y, size, colour, alpha=150):
    light = QRadialGradient(x, y, size)
    light.setColorAt(0, _tone(colour, alpha))
    light.setColorAt(1, _tone(colour, 0))
    p.setBrush(light)
    p.drawEllipse(QPointF(x, y), size, size)


def _disc(p, x, y, size, colour):
    _glow(p, x, y, size * 4.5, colour)
    p.setBrush(QColor(colour))
    p.drawEllipse(QPointF(x, y), size, size)


def _tops(level, tall, seed, move=0.0, rough=1.0):
    """Heights of a line of hills, moved sideways by ``move`` pixels."""
    waves = random.Random(seed)
    parts = [(0.0016 * 1.9 ** n, waves.uniform(0, 6.3), 0.56 ** n) for n in range(6 if rough else 2)]
    return [QPointF(x, level - tall * sum(math.sin((x + move) * f * 2 + at) * much for f, at, much in parts)) for x in range(0, WIDE + 8, 8)]


def _hills(p, tops, top, bottom=None):
    fill = QLinearGradient(0, min(point.y() for point in tops), 0, HIGH)
    fill.setColorAt(0, QColor(top))
    fill.setColorAt(1, QColor(bottom or top))
    p.setBrush(fill)
    p.drawPolygon(QPolygonF([QPointF(0, HIGH), *tops, QPointF(WIDE, HIGH)]))


def _pines(p, tops, colour, seed, size=60, count=60):
    p.setBrush(QColor(colour))
    some = random.Random(seed)
    for _ in range(count):
        root = tops[some.randrange(len(tops))]
        high = size * some.uniform(0.6, 1.4)
        for layer in range(4):
            y, half = root.y() + 8 - high * layer * 0.22, high * (0.26 - 0.05 * layer)
            p.drawPolygon(QPolygonF([QPointF(root.x() - half, y), QPointF(root.x(), y - high * 0.42), QPointF(root.x() + half, y)]))


def _water(p, level, top, bottom, light, x, seed, spread=60):
    """Water below ``level`` with the light of a sun or moon at ``x`` on it."""
    fill = QLinearGradient(0, level, 0, HIGH)
    fill.setColorAt(0, QColor(top))
    fill.setColorAt(1, QColor(bottom))
    p.fillRect(QRectF(0, level, WIDE, HIGH - level), fill)
    some = random.Random(seed)
    for _ in range(260):
        depth = some.random() ** 1.3
        y = level + 3 + depth * (HIGH - level)
        near = some.random() < 0.6
        at = some.gauss(x, spread * (0.5 + 2 * depth)) if near else some.uniform(0, WIDE)
        long = (12 + 70 * depth) * some.uniform(0.5, 1.3)
        p.setBrush(_tone(light, 130 if near else 28))
        p.drawRoundedRect(QRectF(at - long / 2, y, long, 1.5 + 3 * depth), 2, 2)


def _stars(p, seed, count=160, level=0.6):
    some = random.Random(seed)
    for _ in range(count):
        p.setBrush(_tone('#ffffff', some.randint(60, 230)))
        p.drawEllipse(QPointF(some.uniform(0, WIDE), some.uniform(0, HIGH * level)), *[some.uniform(0.7, 1.9)] * 2)


def _clouds(p, seed, colour, move=0.0, level=0.25, count=6):
    some = random.Random(seed)
    for _ in range(count):
        x, y, long = (some.uniform(0, WIDE + 400) + move) % (WIDE + 400) - 200, HIGH * level + some.uniform(-90, 90), some.uniform(140, 360)
        p.setBrush(_tone(colour, some.randint(35, 90)))
        for part in range(5):
            p.drawRoundedRect(QRectF(x + part * long * 0.09 - 0.1 * long * (part % 2), y - part * 7, long * (1 - part * 0.16), 12), 6, 6)


def _boat(p, x, y, size, hull, sail):
    p.setBrush(QColor(hull))
    p.drawPolygon(QPolygonF([QPointF(x - size, y - size * 0.22), QPointF(x + size, y - size * 0.22), QPointF(x + size * 0.7, y + size * 0.1),
                             QPointF(x - size * 0.7, y + size * 0.1)]))
    p.setBrush(QColor(sail))
    p.drawPolygon(QPolygonF([QPointF(x - 2, y - size * 0.3), QPointF(x - 2, y - size * 2.2), QPointF(x + size * 0.85, y - size * 0.3)]))
    p.drawPolygon(QPolygonF([QPointF(x - 8, y - size * 0.3), QPointF(x - 8, y - size * 1.9), QPointF(x - size * 0.65, y - size * 0.3)]))


def _lighthouse(p, x, y, size, beam=0.0, dark='#22232b', light='#f3e9da'):
    if beam:
        for side in (-1, 1):
            fill = QLinearGradient(x, 0, x + side * 700, 0)
            fill.setColorAt(0, _tone('#ffeeb8', 170))
            fill.setColorAt(1, _tone('#ffeeb8', 0))
            p.setBrush(fill)
            top = y - size * 1.08
            p.drawPolygon(QPolygonF([QPointF(x, top), QPointF(x + side * 700, top - 90 + 60 * beam * side), QPointF(x + side * 700, top + 20 + 60 * beam * side)]))
        _glow(p, x, y - size * 1.08, size * 0.5, '#ffeeb8', 230)
    for band in range(5):
        low, high = band / 5, (band + 1) / 5
        p.setBrush(QColor(light if band % 2 == 0 else '#b8443a'))
        a, b = size * (0.17 - 0.07 * low), size * (0.17 - 0.07 * high)
        p.drawPolygon(QPolygonF([QPointF(x - a, y - size * low), QPointF(x + a, y - size * low), QPointF(x + b, y - size * high), QPointF(x - b, y - size * high)]))
    p.setBrush(QColor(dark))
    p.drawRect(QRectF(x - size * 0.13, y - size * 1.03, size * 0.26, size * 0.035))
    p.setBrush(QColor('#ffeeb8'))
    p.drawRect(QRectF(x - size * 0.07, y - size * 1.14, size * 0.14, size * 0.11))
    p.setBrush(QColor(dark))
    p.drawPolygon(QPolygonF([QPointF(x - size * 0.11, y - size * 1.14), QPointF(x, y - size * 1.27), QPointF(x + size * 0.11, y - size * 1.14)]))


# ----- what is seen: function(painter, t), t from 0 to 1 -----
def evening_coast(p, t):
    _sky(p, '#1e2a55', '#8a4a74', '#f08a5d', '#ffd08a', down=0.62)
    _clouds(p, 5, '#ffd9b0', 80 * t)
    _disc(p, 500, 355 + 40 * t, 38, '#fff0c4')
    _hills(p, _tops(425, 16, 11, 60 * t), '#7d4a68')
    _water(p, 430, '#e08a6a', '#22284d', '#ffe3ae', 500, 3)
    _boat(p, 250 + 190 * t, 500, 34, '#2a1f33', '#fff1dc')
    cliff = [QPointF(1290 - 90 * t - 620 * (1 - n / 40) ** 0.75 * 1.0 + 0, 720 - 235 * (n / 40) ** 0.55 - 6 * math.sin(n)) for n in range(41)]
    p.setBrush(QColor('#2b2138'))
    p.drawPolygon(QPolygonF([*cliff, QPointF(WIDE, 480), QPointF(WIDE, HIGH)]))
    _lighthouse(p, 1090 - 90 * t, 520, 250)


def night_coast(p, t):
    _sky(p, '#070b1e', '#152449', '#36507e', down=0.65)
    _stars(p, 8)
    _disc(p, 960, 130, 26, '#eef2ff')
    _water(p, 450, '#2b4470', '#070b1a', '#cfdcff', 960, 4, 40)
    tops = [QPointF(x, 720 - 300 * max(0, 1 - x / 720) ** 0.6 - 5 * math.sin(x / 23)) for x in range(0, 721, 12)]
    p.setBrush(QColor('#0a0d1a'))
    p.drawPolygon(QPolygonF([QPointF(0, HIGH), *tops]))
    _lighthouse(p, 250, 508, 230, beam=math.sin(t * 9) or 0.1, light='#9aa3bd')


def morning_dunes(p, t):
    _sky(p, '#5fa8d3', '#bfe3ee', '#fdf3dc', down=0.6)
    _clouds(p, 21, '#ffffff', 120 * t)
    _water(p, 370, '#4d9fb8', '#8fd0cf', '#ffffff', 700, 6, 400)
    _boat(p, 900 - 120 * t, 420, 22, '#33475b', '#ffffff')
    _hills(p, _tops(560, 50, 31, 100 * t, 0), '#f1d9a7', '#d9b06f')
    _hills(p, _tops(650, 40, 35, 220 * t, 0), '#e2bd7f', '#b98848')
    some = random.Random(2)
    for _ in range(170):
        x, y = some.uniform(0, WIDE), some.uniform(610, 720)
        p.setPen(QPen(_tone('#6d7f3f', 210), 3))
        p.drawLine(QPointF(x, y), QPointF(x + some.uniform(-6, 16), y - some.uniform(20, 58)))
    p.setPen(Qt.PenStyle.NoPen)


def mountains(p, t):
    _sky(p, '#38598b', '#a2c4d9', '#fbe6cf', down=0.6)
    _disc(p, 930, 230, 34, '#fff6de')
    for number, (top, bottom) in enumerate((('#a9bccb', '#dfe3e2'), ('#7f9db0', '#c5d3d6'), ('#4f7689', '#9db7bb'), ('#2c5160', '#5f8588'))):
        _hills(p, _tops(330 + 85 * number, 74 - 9 * number, 41 + number, (30 + 50 * number) * t), top, bottom)
    front = _tops(665, 32, 55, 260 * t)
    _pines(p, front, '#12303a', 9, 84, 70)
    _hills(p, front, '#12303a')


def lake(p, t):
    _sky(p, '#2f7fb0', '#9fd3e0', '#f5efd9', down=0.55)
    _clouds(p, 33, '#ffffff', 90 * t, 0.18)
    _hills(p, _tops(300, 80, 61, 30 * t), '#7e93ab', '#c9d6dc')
    near = _tops(385, 26, 64, 60 * t)
    _pines(p, near, '#1f4f46', 12, 52, 90)
    _hills(p, near, '#1f4f46')
    _water(p, 410, '#3f8f96', '#0f3f50', '#e8fbf5', 640, 7, 300)
    x, y = 360 + 420 * t, 575
    p.setBrush(_tone('#08262f', 90))
    p.drawEllipse(QPointF(x, y + 16), 170, 12)
    p.setBrush(QColor('#e2502f'))
    p.drawPolygon(QPolygonF([QPointF(x - 170, y - 16), QPointF(x - 90, y - 4), QPointF(x + 90, y - 4), QPointF(x + 170, y - 16), QPointF(x + 100, y + 18),
                             QPointF(x - 100, y + 18)]))
    p.setBrush(QColor('#f2c230'))
    p.drawRoundedRect(QRectF(x - 24, y - 70, 46, 66), 14, 14)
    p.setBrush(QColor('#5a3a2c'))
    p.drawEllipse(QPointF(x, y - 88), 17, 19)
    p.setPen(QPen(QColor('#f7f3e6'), 6))
    turn = 60 * math.sin(t * 40)
    p.drawLine(QPointF(x - 105, y - 45 + turn), QPointF(x + 105, y - 45 - turn))
    p.setPen(Qt.PenStyle.NoPen)


def snow_night(p, t):
    _sky(p, '#0b1033', '#23407a', '#5a86a8', down=0.7)
    _stars(p, 15, 240)
    for band in range(3):
        for step in range(0, WIDE, 10):
            y = 150 + band * 55 + 45 * math.sin(step / 190 + band + 3 * t)
            fill = QLinearGradient(0, y - 90, 0, y + 30)
            fill.setColorAt(0, _tone('#5ff0b0', 0))
            fill.setColorAt(1, _tone('#5ff0b0', 40 + int(25 * math.sin(step / 60 + band))))
            p.fillRect(QRectF(step, y - 90, 10, 120), fill)
    _hills(p, _tops(440, 90, 71, 40 * t), '#8aa7cc', '#dbe7f5')
    front = _tops(600, 26, 75, 160 * t)
    _pines(p, front, '#13274a', 19, 90, 50)
    _hills(p, front, '#dfeaf8', '#9db6d6')
    p.setBrush(QColor('#3a2430'))
    p.drawRect(QRectF(800 - 160 * t, 560, 120, 66))
    p.setBrush(QColor('#f4f8ff'))
    p.drawPolygon(QPolygonF([QPointF(784 - 160 * t, 564), QPointF(860 - 160 * t, 508), QPointF(936 - 160 * t, 564)]))
    _glow(p, 860 - 160 * t, 594, 90, '#ffc864', 120)
    p.setBrush(QColor('#ffd27a'))
    p.drawRect(QRectF(845 - 160 * t, 580, 30, 26))


def _town(p, seed, level, colour, lit, move=0.0, tall=220, wide=70):
    some = random.Random(seed)
    x = -200 - move
    while x < WIDE:
        across, high = some.uniform(0.6, 1.4) * wide, some.uniform(0.35, 1) * tall
        p.setBrush(QColor(colour))
        p.drawRect(QRectF(x, level - high, across, HIGH))
        for row in range(int(high // 22)):
            for column in range(int((across - 12) // 16)):
                if some.random() < lit:
                    p.setBrush(_tone(some.choice(('#ffd98a', '#ffc36b', '#fff0c9', '#9fd4ff')), some.randint(120, 240)))
                    p.drawRect(QRectF(x + 9 + column * 16, level - high + 12 + row * 22, 8, 11))
        x += across + some.uniform(2, 14)


def city_night(p, t):
    _sky(p, '#0d1030', '#3a2a63', '#b0527a', down=0.75)
    _stars(p, 27, 80, 0.35)
    _disc(p, 300, 150, 36, '#ffe9c9')
    _town(p, 81, 520, '#2c2450', 0.3, 40 * t, 330, 90)
    _town(p, 83, 560, '#161531', 0.45, 110 * t, 300, 110)
    _water(p, 560, '#3b2a5c', '#0b0d22', '#ffc98a', 640, 5, 420)
    p.setBrush(QColor('#0b0c1d'))
    p.drawRect(QRectF(0, 548, WIDE, 16))
    for number in range(9):
        _glow(p, (number * 160 + 320 * t) % WIDE, 548, 26, '#ffe2a0' if number % 2 else '#ff6a5a', 230)


def city_fireworks(p, t, seed=0):
    _sky(p, '#060818', '#141a3e', '#3a2f5e', down=0.8)
    some = random.Random(int(t * 1000) + 7 + seed)
    for _ in range(4):
        x, y, size, colour = some.uniform(180, 1100), some.uniform(110, 330), some.uniform(90, 190), some.choice(
            ('#ffd36b', '#ff6b81', '#7ad7ff', '#b79bff', '#8dffb0'))
        _glow(p, x, y, size * 1.3, colour, 90)
        for ray in range(44):
            angle = ray / 44 * 2 * math.pi
            for step in range(9):
                far = size * (0.25 + step * 0.085) * (1 + 0.06 * (ray % 3))
                p.setBrush(_tone(colour if step < 7 else '#ffffff', 60 + 21 * step))
                p.drawEllipse(QPointF(x + math.cos(angle) * far, y + math.sin(angle) * far + step * step * 0.35), *[1.2 + step * 0.22] * 2)
    _town(p, 91, 590, '#0d0f24', 0.4, 0, 170, 90)
    _water(p, 590, '#1d1c40', '#05060f', '#ffc7a0', 640, 6, 420)


FILMS = {'coast': (evening_coast, morning_dunes, evening_coast, night_coast), 'skate': (mountains, snow_night, mountains),
         'pancakes': (city_night,), 'kayak': (lake, mountains, lake), 'fireworks': (city_fireworks,)}
LENGTHS = {'coast': 128, 'skate': 176, 'pancakes': 84, 'kayak': 212, 'fireworks': 64}


def frame(draw, t: float, path: Path, size=(WIDE, HIGH), left: float = 0.0):
    """One drawn picture. ``size``: another shape shows that part of it, from ``left`` on (0 to 1)."""
    image = QImage(WIDE, HIGH, QImage.Format.Format_RGB32)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    draw(p, t)
    p.end()
    if size != (WIDE, HIGH):
        across = round(HIGH * size[0] / size[1])
        image = image.copy(round((WIDE - across) * left), 0, across, HIGH).scaled(*size, mode=Qt.TransformationMode.SmoothTransformation)
    image.save(str(path))


def film(key: str, folder: Path) -> Path:
    """``folder/<key>.mp4``: the views of one film, each in as many drawn frames as its share of the length."""
    from conftest import ffmpeg
    target = folder / f'{key}.mp4'
    pictures = folder / f'{key} frames'
    pictures.mkdir(parents=True)
    count, views = LENGTHS[key] // EACH, FILMS[key]
    for number in range(count):
        place = number / count * len(views)
        frame(views[int(place)], place % 1, pictures / f'{number:03}.png')
    # (a steady stream, so that the sizes in the lists are those of real videos; one thread: runs then hardly differ)
    ffmpeg('-framerate', f'1/{EACH}', '-i', pictures / '%03d.png', '-f', 'lavfi', '-i', 'sine=220:sample_rate=48000', '-t', LENGTHS[key], '-r', 25,
           '-c:v', 'libx264', '-preset', 'ultrafast', '-threads', 1, '-pix_fmt', 'yuv420p', '-g', 50, '-b:v', '2M', '-minrate', '2M', '-maxrate',
           '2M', '-bufsize', '4M', '-x264-params', 'nal-hrd=cbr', '-c:a', 'aac', '-b:a', '128k', target)
    return target
