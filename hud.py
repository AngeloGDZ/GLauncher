"""Aspecto de la aplicación: colores, contornos, iconos, botones y panel desplegable."""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetrics, QGradient, QGuiApplication, QImage,
    QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QPen, QPolygonF, QTransform)
from PySide6.QtWidgets import (
    QFrame, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from theme import DEFAULT

LOGO = str(Path(__file__).with_name("logo.png"))
BACKGROUND, PANEL, PLATE = "#121b2a", "#1f2a39", "#202938"
FILL_HOVER, LINE = "#2f3c4e", "#33404f"
TEXT, MUTED, STEEL = "#e6ebf2", "#9aa6b5", "#74839a"
ORANGE, CYAN = "#f2994a", "#4fd1dc"

STYLE = f"""
* {{ font-family: 'Segoe UI Variable Text', 'Segoe UI'; font-size: 13px; color: {TEXT}; }}
QLabel, QScrollArea, QWidget#plain {{ background: transparent; border: none; }}
QLabel#heading {{ font-size: 15px; font-weight: 600; }}
QLabel#muted, QLabel#status, QLabel#caption {{ color: {MUTED}; }}
QLabel#caption {{ font-size: 12px; }}
QFrame#line {{ background: {LINE}; border: none; }}
QLabel#facts {{ color: {MUTED}; font-size: 12px; }}
QLineEdit {{ background: transparent; border: none; selection-background-color: #b8652c; }}
QLineEdit#boxed {{ background: #18222f; border: 1px solid {LINE}; border-radius: 6px; padding: 4px 7px; }}
QLineEdit#boxed:focus {{ border-color: {ORANGE}; }}
QListView, QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item:hover {{ background: {FILL_HOVER}; }}
QListWidget::indicator {{ width: 12px; height: 12px; border: 1px solid {STEEL}; border-radius: 2px; }}
QListWidget::indicator:checked {{ background: {ORANGE}; border-color: {ORANGE}; }}
QScrollBar:vertical {{ width: 6px; background: transparent; }}
QScrollBar::handle {{ background: {LINE}; border-radius: 3px; min-height: 40px; }}
QScrollBar::handle:hover {{ background: {STEEL}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QToolTip {{ background: {PANEL}; color: {TEXT}; border: 1px solid {LINE}; padding: 3px; }}
"""


# --- Contornos ---
def shape(*points, closed=True):
    path = QPainterPath()
    path.addPolygon(QPolygonF([QPointF(*point) for point in points]))
    if closed:
        path.closeSubpath()
    return path


def rounded(rect, radius):
    path = QPainterPath()
    path.addRoundedRect(QRectF(rect), radius, radius)
    return path


def blend(start, end, *colors):
    """Degradado de `start` a `end`."""
    gradient = QLinearGradient(start, end)
    for i, color in enumerate(colors):
        gradient.setColorAt(i / (len(colors) - 1), QColor(color))
    return gradient


def glow(painter, path, color, width=1.4, strength=1.0):
    """Línea luminosa, de un color o de un degradado."""
    brush = QBrush(color if isinstance(color, QGradient) else QColor(color))
    opacity = painter.opacity()
    painter.setBrush(Qt.NoBrush)
    for extra, alpha in ((9, 14), (6, 26), (3, 60)):
        painter.setOpacity(opacity * alpha * strength / 255)
        painter.setPen(QPen(brush, width + extra, Qt.SolidLine, Qt.FlatCap, Qt.RoundJoin))
        painter.drawPath(path)
    painter.setOpacity(opacity)
    painter.setPen(QPen(brush, width))
    painter.drawPath(path)


# --- Iconos ---
GLYPHS = {"favorites": "\ue735", "missing": "\ue753",
          "excluded": "\ued1a", "search": "\ue721", "back": "\ue72b", "star": "\ue734",
          "folder": "\ue8b7", "add": "\ue710", "phone": "\ue8ea", "open": "\ue70e",
          "closed": "\ue70d"}


def _letters(text, box, family="Arial Black", italic=False):
    font = QFont(family)
    font.setPixelSize(40)
    font.setItalic(italic)
    path = QPainterPath()
    path.addText(0, 0, font, text)
    size = path.boundingRect()
    return (QTransform.fromTranslate(box.x(), box.y())
            .scale(box.width() / size.width(), box.height() / size.height())
            .translate(-size.x(), -size.y()).map(path))


def _circle(x, y, radius):
    path = QPainterPath()
    path.addEllipse(QPointF(x, y), radius, radius)
    return path


def _stroke(path, width):
    pen = QPainterPathStroker()
    pen.setWidth(width)
    pen.setCapStyle(Qt.RoundCap)
    return pen.createStroke(path)


@lru_cache(maxsize=64)
def icon_path(name):
    """Dibujo de 24 × 24, o None si es un símbolo de la fuente de Windows."""
    result = QPainterPath()
    if name == "all":
        for x in (2.5, 13):
            for y in (2.5, 13):
                result.addRoundedRect(QRectF(x, y, 8.5, 8.5), 1.5, 1.5)
    elif name == "random":  # como "all", solo el contorno
        for x in (3, 13.6):
            for y in (3, 13.6):
                square = QPainterPath()
                square.addRoundedRect(QRectF(x, y, 7.4, 7.4), 2, 2)
                result = result.united(_stroke(square, 1.8))
    elif name == "filter":
        for y, inset in ((6, 2.5), (12, 6), (18, 9.5)):
            path = QPainterPath(QPointF(inset, y))
            path.lineTo(24 - inset, y)
            result = result.united(_stroke(path, 2))
    elif name in ("installed", "shield"):  # flecha sobre una bandeja, y escudo con un aspa
        lines = (((12, 3), (12, 15)), ((7, 10.5), (12, 15.5), (17, 10.5)),
                 ((3, 15), (3, 20.5), (21, 20.5), (21, 15))) if name == "installed" else (
            ((12, 1.8), (20.5, 5), (20.5, 12), (17.5, 18), (12, 22), (6.5, 18), (3.5, 12),
             (3.5, 5), (12, 1.8)), ((9.3, 8.6), (14.7, 14)), ((14.7, 8.6), (9.3, 14)))
        for points in lines:
            result = result.united(_stroke(shape(*points, closed=False), 1.8))
    elif name == "play":
        result = _stroke(shape((6, 4), (20, 12), (6, 20)), 2.4).united(
            shape((6, 4), (20, 12), (6, 20)))
    elif name == "people":
        def person(x, y, size):
            body = QPainterPath()
            body.addRoundedRect(QRectF(x - 6.6 * size, y + 5.2 * size, 13.2 * size, 12), 5 * size,
                                5 * size)
            return _circle(x, y, 4.1 * size).united(
                body.intersected(shape((0, 0), (24, 0), (24, 20.5), (0, 20.5))))
        front = person(9, 7.5, 1.05)
        gap = _stroke(front, 2.6).united(front)
        result = front.united(person(17, 8, .88).subtracted(gap))
    elif name == "target":
        result = _stroke(_circle(12, 12, 7), 1.8)
        for line in ((12, 1, 12, 7.5), (12, 16.5, 12, 23), (1, 12, 7.5, 12), (16.5, 12, 23, 12)):
            path = QPainterPath(QPointF(*line[:2]))
            path.lineTo(*line[2:])
            result = result.united(_stroke(path, 1.8))
    elif name == "steam":
        arm = QPainterPath(QPointF(0, 11.8))
        arm.lineTo(8.8, 15.8)
        link = QPainterPath(QPointF(9, 15.8))
        link.lineTo(15.4, 9)
        hole = _stroke(arm, 4.4).united(_circle(15.4, 9, 5)).united(_circle(8.8, 15.8, 3.5)) \
            .united(_stroke(link, 4))
        light = _circle(15.4, 9, 3.7).subtracted(_circle(15.4, 9, 2.2)).united(
            _circle(8.8, 15.8, 2.4))
        result = _circle(12, 12, 11).subtracted(hole).united(light)
    elif name == "epic":
        body = shape((3, 1.5), (21, 1.5), (21, 18), (12, 23), (3, 18))
        result = body.subtracted(_letters("EPIC", QRectF(5.2, 5, 13.6, 7.5))) \
            .subtracted(shape((7, 15.5), (17, 15.5), (12, 18.5)))
    elif name == "gog":
        result.addRoundedRect(QRectF(2, 2, 20, 20), 3, 3)
        result = result.subtracted(_letters("GOG", QRectF(4.6, 5, 14.8, 6.4))) \
            .subtracted(_letters("COM", QRectF(4.6, 13, 14.8, 5.6)))
    elif name == "amazon":
        smile = QPainterPath(QPointF(3, 18))
        smile.quadTo(12, 24, 20.5, 18.5)
        result = _letters("a", QRectF(6, 3, 12, 12.5), "Arial Black").united(_stroke(smile, 1.9))
    elif name == "ea":
        result = _circle(12, 12, 11).subtracted(_letters("EA", QRectF(4.6, 8, 14.8, 8), italic=True))
    elif name == "ubisoft":
        result = _stroke(_circle(12, 12, 9.3), 2.6).united(
            _stroke(_circle(12.5, 13, 4.6), 2.2)).united(_circle(12.5, 13, 1.6))
    elif name == "riot":  # un puño
        for i in range(4):
            x = 2.2 + i * 5
            result = result.united(shape((x, 6.5 - i * .9), (x + 4.3, 5.6 - i * .9),
                                         (x + 4.3, 14 - i * .4), (x + .8, 14.6 - i * .4)))
        result = result.united(shape((3.4, 16), (21.6, 14), (20, 21.5), (6, 21.5)))
        result = result.subtracted(shape((10, 16.4), (17.5, 15.6), (17, 17.4), (10.4, 18)))
    else:
        return None
    return result


def draw_icon(painter, name, rect, color):
    painter.save()
    path = icon_path(name)
    if path is None:
        font = QFont("Segoe Fluent Icons")
        if not QFont(font).exactMatch():
            font = QFont("Segoe MDL2 Assets")  # Windows 10
        font.setPixelSize(round(rect.height()))
        painter.setFont(font)
        painter.setPen(QColor(color))
        painter.drawText(QRectF(rect).adjusted(-4, -4, 4, 4), Qt.AlignCenter, GLYPHS.get(name, ""))
    else:
        painter.translate(rect.x(), rect.y())
        painter.scale(rect.width() / 24, rect.height() / 24)
        painter.fillPath(path, QColor(color))
    painter.restore()


@lru_cache(maxsize=16)
def _logo(width, height):
    return QImage(LOGO).scaled(width, height, Qt.KeepAspectRatio, Qt.SmoothTransformation)


def draw_logo(painter, rect):
    """Emblema de la aplicación, centrado en el recuadro sin deformarlo."""
    ratio = painter.device().devicePixelRatioF()
    image = QImage(_logo(round(rect.width() * ratio), round(rect.height() * ratio)))
    image.setDevicePixelRatio(ratio)
    size = image.deviceIndependentSize()
    painter.drawImage(QPointF(rect.center().x() - size.width() / 2,
                              rect.center().y() - size.height() / 2), image)


# --- Botones ---
class HudButton(QPushButton):
    """`kind`: "view" (apartado), "source" (biblioteca, con su número en `badge`), "row" (cuenta o
    fila de un panel), "option" (cuenta de un juego: solo la elegida ocupa todo el ancho), "fold"
    (filtro plegable), "button" (texto centrado), "chip" (barra superior) o "play"."""
    HEIGHTS = {"play": 40, "chip": 27, "view": 35, "source": 35, "row": 30}

    def __init__(self, text="", kind="button", icon="", badge="", picture=None, theme=DEFAULT):
        super().__init__(text)
        self.kind, self.icon_name, self.badge = kind, icon, badge
        self.picture, self.theme = picture, theme
        self.ruled = False  # con una línea debajo, que lo separa del siguiente
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)
        self.setFixedHeight(self.HEIGHTS.get(kind, 29))
        if kind not in ("chip", "option"):
            self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

    def choose(self, chosen):
        """Marca una opción: la elegida es más alta y ocupa todo el ancho."""
        self.setChecked(chosen)
        self.setFixedHeight(37 if chosen else 27)
        self.setSizePolicy(QSizePolicy.Ignored if chosen else QSizePolicy.Maximum,
                           QSizePolicy.Fixed)

    def sizeHint(self):
        width = QFontMetrics(self._font()).horizontalAdvance(self.text())
        return QSize(width + 20 + (21 if self.icon_name or self.picture else 0), self.height())

    def minimumSizeHint(self):
        return QSize(40, self.height()) if self.kind == "option" else self.sizeHint()

    def _font(self):
        font = QFont(self.font())
        if self.kind == "play":
            font.setPixelSize(16)
            font.setWeight(QFont.DemiBold)
        return font

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if not self.isEnabled():
            painter.setOpacity(.45)
        lit = self.isChecked()
        hover = self.underMouse() or self.hasFocus()
        rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        if self.kind in ("view", "source"):
            rect.adjust(0, 1.5, 0, -1.5)
        self._paint_body(painter, rect, lit, hover)
        painter.setFont(self._font())
        if self.kind in ("button", "play"):
            self._paint_centred(painter)
            return
        ink = QColor("#ffffff" if lit and self.kind == "view" else TEXT)
        middle, left = self.height() / 2, 10
        if self.picture:
            side = 24 if self.kind == "option" and lit else 20
            place = QRectF(9, middle - side / 2, side, side)
            painter.save()
            painter.setClipPath(rounded(place, 4))
            painter.drawPixmap(place.toRect(), self.picture)
            painter.restore()
            left = 9 + side + (9 if lit else 8)
        elif self.icon_name:
            size = 16 if self.kind in ("view", "source", "row") else 14
            draw_icon(painter, self.icon_name, QRectF(10, middle - size / 2, size, size),
                      ink if self.kind == "view" and lit else "#f7c79c" if lit else "#b4bfcc")
            left = 32 if size == 16 else 31
        right = 9
        if self.badge:
            right = self._paint_badge(painter, rect, lit) + 6
        elif self.kind == "option" and lit:
            centre = QPointF(rect.right() - 17, middle)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(self.theme.second), 1.3))
            painter.drawEllipse(centre, 7, 7)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(self.theme.second))
            painter.drawEllipse(centre, 4, 4)
            right = 32
        elif self.kind == "fold":
            draw_icon(painter, "open" if lit else "closed",
                      QRectF(rect.right() - 21, middle - 5, 10, 10), MUTED)
            right = 30
        text = self.text().upper() if self.kind == "view" and lit else self.text()
        area = self.rect().adjusted(left, 0, -right, 0)
        painter.setPen(ink)
        painter.drawText(area, Qt.AlignLeft | Qt.AlignVCenter,
                         painter.fontMetrics().elidedText(text, Qt.ElideRight, area.width()))

    def _paint_centred(self, painter):
        """Icono y texto juntos en el centro."""
        play = self.kind == "play"
        ink = QColor(self.theme.ink if play else TEXT)
        size = (15 if play else 14) if self.icon_name else 0
        gap = 7 if size else 0
        text = self.text().upper() if play else self.text()
        metrics = painter.fontMetrics()
        text = metrics.elidedText(text, Qt.ElideRight, self.width() - size - gap - 14)
        x = (self.width() - size - gap - metrics.horizontalAdvance(text)) / 2
        if size:
            draw_icon(painter, self.icon_name, QRectF(x, (self.height() - size) / 2, size, size), ink)
        painter.setPen(ink)
        painter.drawText(QRectF(x + size + gap, 0, self.width(), self.height()),
                         Qt.AlignLeft | Qt.AlignVCenter, text)

    def _paint_badge(self, painter, rect, lit):
        """Número en una píldora. Devuelve lo que ocupa desde el borde derecho."""
        font = QFont(painter.font())
        font.setPixelSize(12)
        painter.save()
        painter.setFont(font)
        width = max(26, painter.fontMetrics().horizontalAdvance(self.badge) + 14)
        pill = QRectF(rect.right() - width - 5, rect.center().y() - 9, width, 18)
        painter.fillPath(rounded(pill, 9), QColor(255, 255, 255, 38 if lit else 24))
        painter.setPen(QColor(TEXT if lit else "#c3ccd8"))
        painter.drawText(pill, Qt.AlignCenter, self.badge)
        painter.restore()
        return width + 6

    def _paint_body(self, painter, rect, lit, hover):
        body = rounded(rect, 8 if self.kind in ("play", "option") else 6)
        flat = self.kind in ("view", "source")
        if self.kind == "play" or (self.kind == "view" and lit):
            accent = QColor(self.theme.accent if self.kind == "play" else ORANGE)
            start = accent.lighter(112 if hover else 104)
            end = QColor.fromHsvF((accent.hueF() - .035) % 1, min(1, accent.saturationF() * 1.12),
                                  accent.valueF() * (1 if hover else .95))
            painter.save()
            painter.setOpacity(painter.opacity() * .8)
            glow(painter, body, accent, 1, .8)
            painter.restore()
            painter.fillPath(body, blend(rect.topLeft(), rect.bottomRight(), start, end))
            painter.strokePath(body, QPen(accent.lighter(135), 1))
        elif self.kind == "option" and lit:
            tint = QColor(self.theme.second)
            glow(painter, body, tint, 1.3, .6)
            tint.setAlpha(48)
            painter.fillPath(body, tint)
        elif flat and not lit:
            if hover:
                painter.fillPath(body, QColor(255, 255, 255, 14))
            if self.ruled:
                painter.fillRect(QRectF(8, self.height() - 1, self.width() - 16, 1),
                                 QColor(255, 255, 255, 20))
        else:
            painter.fillPath(body, QColor(255, 255, 255, 34 if lit else 28 if hover else 17))
            painter.strokePath(body, QPen(
                QColor(ORANGE) if lit and self.kind in ("row", "chip")
                else QColor(255, 255, 255, 60 if hover else 30), 1))


# --- Utilidades de interfaz ---
def label(text="", name=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)  # los títulos de los juegos son texto ajeno
    widget.setObjectName(name)
    return widget


def rule():
    """Línea que separa dos partes."""
    line = QFrame(objectName="line")
    line.setFixedHeight(1)
    return line


def row_button(text, checked, kind="row", **options):
    button = HudButton(text, kind, **options)
    button.setToolTip(text)
    button.setCheckable(True)
    if kind == "option":
        button.choose(checked)
    else:
        button.setChecked(checked)
    return button


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()


def scroll_column(right=8):
    """Área con desplazamiento vertical y el layout donde añadir filas."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setFrameShape(QScrollArea.NoFrame)
    content = QWidget(objectName="plain")
    layout = QVBoxLayout(content)
    layout.setContentsMargins(0, 0, right, 0)
    layout.setSpacing(6)
    layout.setAlignment(Qt.AlignTop)
    area.setWidget(content)
    area.viewport().setAutoFillBackground(False)
    return area, layout


class Popup(QWidget):
    """Panel desplegable. Su contenido se rehace cada vez que se abre."""
    WIDTH = 270

    def __init__(self, parent):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoMouseReplay)  # el clic que lo cierra no pulsa nada más
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(16, 14, 16, 16)
        self.box.setSpacing(8)

    def _add(self, widget):
        widget.setFixedWidth(self.WIDTH)
        self.box.addWidget(widget)

    def fill(self, title):
        clear(self.box)
        self.text(title, "heading")

    def text(self, text, name="muted"):
        note = label(text, name)
        note.setWordWrap(True)
        self._add(note)

    def row(self, text, checked, action):
        self._button(row_button(text, checked), action)

    def buttons(self, *buttons):
        for text, action in buttons:
            self._button(HudButton(text), action)

    def _button(self, button, action):
        # Tras terminar el clic: la acción puede rehacer el panel y borrar el propio botón
        button.clicked.connect(lambda: QTimer.singleShot(0, action))
        self._add(button)

    def open_below(self, button):
        self.open_beside(QRect(button.mapToGlobal(QPoint(0, 0)), button.size()))

    def open_beside(self, place):
        """Debajo de `place`, en coordenadas de pantalla; sin sitio, encima."""
        self.box.activate()
        self.adjustSize()
        top = place.topLeft()
        screen = QGuiApplication.screenAt(top) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry().adjusted(8, 8, -8, -8)
        x = max(area.left(), min(top.x(), area.right() - self.width()))
        y = top.y() + place.height() + 6
        if y + self.height() > area.bottom():
            y = max(area.top(), top.y() - self.height() - 6)
        self.move(x, y)
        self.show()

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        body = rounded(QRectF(self.rect()).adjusted(1, 1, -1, -1), 10)
        painter.fillPath(body, QColor("#1c2635"))
        painter.strokePath(body, QPen(QColor("#3c4a5e"), 1.2))
