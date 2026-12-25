"""Portadas de los juegos y fotos de las cuentas, listas para dibujar."""
from collections import OrderedDict

from PySide6.QtCore import (
    QCoreApplication, QObject, QRect, QRectF, QRunnable, Qt, QThread, QThreadPool, Signal)
from PySide6.QtGui import QBrush, QColor, QImage, QImageReader, QPainter, QPainterPath, QPixmap

import accounts
from hud import chamfer

AVATAR = 26


class _Signals(QObject):
    ready = Signal(str, QImage)


class _CoverJob(QRunnable):
    def __init__(self, path, size, cut, signals):
        super().__init__()
        self.path, self.size, self.cut, self.signals = path, size, cut, signals

    def run(self):
        reader = QImageReader(self.path)
        size = reader.size()
        if size.isValid():
            reader.setScaledSize(size.scaled(self.size, Qt.KeepAspectRatioByExpanding))
        image = self._trimmed(reader.read())
        try:
            self.signals.ready.emit(self.path, image)
        except (RuntimeError, TypeError):
            pass  # la aplicación se está cerrando

    def _trimmed(self, image):
        """A la medida exacta y con esquinas cortadas, para que dibujarla sea inmediato."""
        if image.isNull():
            return image
        result = QImage(self.size, QImage.Format_ARGB32_Premultiplied)
        result.fill(Qt.transparent)
        shape = chamfer(QRectF(result.rect()), self.cut, every=True)
        place = image.rect()
        place.moveCenter(result.rect().center())
        painter = QPainter(result)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(place.topLeft())
        painter.fillPath(shape.translated(-place.x(), -place.y()), QBrush(image))
        painter.end()
        return result


class _PreviewJob(QRunnable):
    """Miniaturas de toda la biblioteca, una tras otra y sin prisa."""

    def __init__(self, paths, size, covers):
        super().__init__()
        self.paths, self.size, self.covers = paths, size, covers

    def run(self):
        for path in self.paths:
            if self.covers.stopped:
                return
            reader = QImageReader(path)
            reader.setScaledSize(self.size)
            image = reader.read()
            if not image.isNull():
                self.covers.previews[path] = image.convertToFormat(QImage.Format_RGB16)


class Covers(QObject):
    """Portadas cargadas en segundo plano, solo las que se van viendo.

    Las miniaturas de `prepare` sirven para los desplazamientos demasiado rápidos.
    """
    LIMIT = 240
    loaded = Signal()

    def __init__(self, size, cut=7):
        super().__init__()
        self.size, self.cut = size, cut
        self._images = OrderedDict()
        self._turn = 0
        self._signals = _Signals()
        self._signals.ready.connect(self._store)
        self._pool = QThreadPool(self, maxThreadCount=2)
        self.previews = {}
        self.hurry = False  # con prisa no se cargan portadas que ya tengan miniatura
        self.stopped = False
        self._slow_pool = QThreadPool(self, maxThreadCount=1)
        self._slow_pool.setThreadPriority(QThread.LowPriority)
        QCoreApplication.instance().aboutToQuit.connect(self._stop)

    def _stop(self):
        self.stopped = True

    def prepare(self, paths):
        """Prepara en segundo plano las miniaturas que falten."""
        missing = [p for p in dict.fromkeys(paths) if p and p not in self.previews]
        if missing:
            self._slow_pool.start(_PreviewJob(missing, self.size / 2, self))

    def get(self, path, ratio):
        if path not in self._images:
            if self.hurry and path in self.previews:
                return None
            self._images[path] = None
            self._turn += 1  # primero la última pedida: es la que se está viendo
            self._pool.start(_CoverJob(
                path, self.size * ratio, self.cut * ratio, self._signals), self._turn)
            while len(self._images) > self.LIMIT:
                self._images.popitem(last=False)
        else:
            self._images.move_to_end(path)
        return self._images[path]

    def clear(self):
        self._images.clear()

    def _store(self, path, image):
        if path in self._images and not image.isNull():
            self._images[path] = QPixmap.fromImage(image)
            self.loaded.emit()


class Avatars:
    """Fotos de las cuentas, ya recortadas. Se vacía al releer las bibliotecas."""

    def __init__(self):
        self._images = {}  # (cuenta, escala)

    def clear(self):
        self._images.clear()

    def draw(self, painter, x, y, account):
        painter.drawPixmap(QRect(x, y, AVATAR, AVATAR), self.get(
            account, painter.device().devicePixelRatioF()))

    def get(self, account, ratio):
        key = account.id, ratio
        if key not in self._images:
            self._images[key] = self._round(account, ratio)
        return self._images[key]

    @staticmethod
    def _round(account, ratio):
        """Foto redonda con borde oscuro, o la inicial del nombre si no hay foto."""
        side = round(AVATAR * ratio)
        result = QPixmap(side, side)
        result.fill(Qt.transparent)
        painter = QPainter(result)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(18, 24, 27))
        painter.drawEllipse(result.rect())
        edge = 2 * ratio
        circle = QRectF(result.rect()).adjusted(edge, edge, -edge, -edge)
        photo = QImage(accounts.avatar(account))
        if photo.isNull():
            painter.setBrush(QColor("#3b6b86"))
            painter.drawEllipse(circle)
            font = painter.font()
            font.setPixelSize(round(14 * ratio))
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(circle, Qt.AlignCenter, account.name[:1].upper())
        else:
            shape = QPainterPath()
            shape.addEllipse(circle)
            painter.setClipPath(shape)
            painter.drawImage(circle, photo.scaled(
                circle.size().toSize(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
        painter.end()
        return result
