"""Colores de la ficha de cada juego, sacados de su portada."""
import colorsys
from dataclasses import dataclass
from functools import lru_cache

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QImage, QImageReader

HUES = 36
SAMPLE = QSize(30, 45)


@dataclass(frozen=True)
class Theme:
    accent: str = "#ec7f38"  # botón de jugar y progreso
    second: str = "#4fd1dc"  # cuenta elegida
    top: str = "#213042"  # fondo de la ficha, de arriba abajo
    bottom: str = "#1d2433"

    @property
    def ink(self):
        """Color del texto que se lee sobre `accent`."""
        red, green, blue = (part ** 2.2 for part in QColor(self.accent).getRgbF()[:3])
        return "#ffffff" if .213 * red + .715 * green + .072 * blue < .36 else "#14181f"


DEFAULT = Theme()


def _color(hue, saturation, value):
    return QColor.fromHsvF(hue % 1, saturation, value).name()


def _limit(value, low, high):
    return min(max(value, low), high)


@lru_cache(maxsize=1000)
def of(path):
    """Los dos tonos vivos que más ocupan. Sin portada, o si es gris, los de la aplicación."""
    reader = QImageReader(path)
    reader.setScaledSize(SAMPLE)
    image = reader.read().convertToFormat(QImage.Format_RGB888) if path else QImage()
    if image.isNull():
        return DEFAULT
    weights = [0.0] * HUES
    totals = [[0.0, 0.0, 0.0] for _ in range(HUES)]
    data, line = bytes(image.constBits()), image.bytesPerLine()
    for y in range(image.height()):
        for i in range(y * line, y * line + 3 * image.width(), 3):
            hue, saturation, value = colorsys.rgb_to_hsv(*(part / 255 for part in data[i:i + 3]))
            weight = saturation ** 1.5 * value
            if saturation < .25 or value < .2:
                continue
            slot = int(hue * HUES) % HUES
            weights[slot] += weight
            for k, part in enumerate((hue, saturation, value)):
                totals[slot][k] += part * weight
    if sum(weights) < .006 * image.width() * image.height():
        return DEFAULT
    around = [weights[i - 1] / 2 + weights[i] + weights[(i + 1) % HUES] / 2 for i in range(HUES)]

    def tone(slot):
        slot = max((slot, slot - 1, (slot + 1) % HUES), key=lambda i: weights[i])
        return [part / weights[slot] for part in totals[slot]]
    first = max(range(HUES), key=around.__getitem__)
    hue, saturation, value = tone(first)
    others = [i for i in range(HUES) if min((i - first) % HUES, (first - i) % HUES) >= 5]
    other = max(others, key=around.__getitem__)
    if around[other] > .08 * around[first]:
        hue2, saturation2, _ = tone(other)
    else:
        hue2, saturation2 = hue + .04, saturation * .6
    return Theme(
        _color(hue, _limit(saturation, .55, .82), _limit(value, .78, .93)),
        _color(hue2, _limit(saturation2, .4, .7), .88),
        _color(hue, _limit(saturation, .4, .62), .27),
        _color(hue2, _limit(saturation2, .35, .55), .15))
