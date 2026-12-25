"""Aspecto de la aplicación: colores, contornos biselados, iconos, botones y panel desplegable."""
from functools import lru_cache

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QColor, QFont, QFontMetrics, QGuiApplication, QLinearGradient, QPainter, QPainterPath,
    QPainterPathStroker, QPen, QPolygonF, QTransform)
from PySide6.QtWidgets import (
    QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

BACKGROUND, PANEL, PLATE = "#0e161e", "#17232d", "#223340"
FILL, FILL_HOVER, LINE = "#1c2a35", "#263a47", "#3d5665"
TEXT, MUTED, STEEL = "#e8eef0", "#9fb0b8", "#6f8ea0"
ORANGE, CYAN = "#f2944b", "#5fe0ee"

STYLE = f"""
* {{ font-family: 'Segoe UI Variable Text', 'Segoe UI'; font-size: 13px; color: {TEXT}; }}
QLabel, QScrollArea, QWidget#plain {{ background: transparent; border: none; }}
QLabel#heading {{ font-size: 15px; font-weight: 600; }}
QLabel#muted, QLabel#status, QLabel#caption {{ color: {MUTED}; }}
QLabel#facts {{ color: {MUTED}; font-size: 12px; }}
QLineEdit {{ background: transparent; border: none; selection-background-color: #a8612c; }}
QLineEdit#boxed {{ background: #14202a; border: 1px solid {LINE}; border-radius: 3px; padding: 4px 7px; }}
QLineEdit#boxed:focus {{ border-color: {ORANGE}; }}
QListView, QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item:hover {{ background: {FILL_HOVER}; }}
QListWidget::indicator {{ width: 12px; height: 12px; border: 1px solid {STEEL}; border-radius: 2px; }}
QListWidget::indicator:checked {{ background: {ORANGE}; border-color: {ORANGE}; }}
QScrollBar:vertical {{ width: 7px; background: transparent; }}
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


def chamfer(rect, cut, every=False):
    """Rectángulo con las esquinas superior izquierda e inferior derecha cortadas, o las cuatro."""
    x, y, right, bottom = rect.left(), rect.top(), rect.right(), rect.bottom()
    other = cut if every else 0
    return shape((x + cut, y), (right - other, y), (right, y + other), (right, bottom - cut),
                 (right - cut, bottom), (x + other, bottom), (x, bottom - other), (x, y + cut))


def glow(painter, path, color, width=1.4, strength=1.0):
    """Línea luminosa."""
    painter.setBrush(Qt.NoBrush)
    for extra, alpha in ((9, 14), (6, 26), (3, 60)):
        tint = QColor(color)
        tint.setAlpha(round(alpha * strength))
        painter.setPen(QPen(tint, width + extra, Qt.SolidLine, Qt.FlatCap, Qt.RoundJoin))
        painter.drawPath(path)
    painter.setPen(QPen(QColor(color), width))
    painter.drawPath(path)


def stripes(painter, x, y, width, height, count, color, slant=6, fade=0):
    """Franjas inclinadas. `fade`: 1 las apaga hacia la derecha, -1 hacia la izquierda."""
    step = width / count
    painter.setPen(Qt.NoPen)
    for i in range(count):
        tint = QColor(color)
        if fade:
            tint.setAlphaF((count - i if fade > 0 else i + 1) / count)
        painter.setBrush(tint)
        left = x + i * step
        painter.drawPath(shape((left, y), (left + step * .6, y), (left + step * .6 + slant, y + height),
                               (left + slant, y + height)))


# --- Iconos ---
GLYPHS = {"favorites": "\ue735", "missing": "\ue753", "excluded": "\ued1a",
          "search": "\ue721", "filter": "\ue71c", "back": "\ue72b"}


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
    elif name == "dice":
        result.addRoundedRect(QRectF(2.5, 2.5, 19, 19), 4, 4)
        for x, y in ((7.8, 7.8), (16.2, 7.8), (12, 12), (7.8, 16.2), (16.2, 16.2)):
            result = result.subtracted(_circle(x, y, 1.9))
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
    elif name == "installed":
        result = shape((9.6, 2), (14.4, 2), (14.4, 9), (18.5, 9), (12, 15.5), (5.5, 9), (9.6, 9))
        result = result.united(shape((2, 15), (5, 15), (5, 18.6), (19, 18.6), (19, 15), (22, 15),
                                     (22, 22), (2, 22)))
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


def draw_logo(painter, rect):
    """Barras del logotipo, en un cuadro de 24 × 24."""
    painter.save()
    painter.setPen(Qt.NoPen)
    painter.translate(rect.x(), rect.y())
    painter.scale(rect.width() / 24, rect.height() / 24)
    for x, top, width, color in ((1.5, 14, 4.2, "#c9cf96"), (7.6, 6.5, 3.6, "#efe0b4"),
                                 (11.2, 2.5, 5, "#f2a06a"), (18, 9, 4.2, "#e9cf8c")):
        painter.setBrush(QColor(color))
        painter.drawRect(QRectF(x, top, width, 22 - top))
    painter.restore()


def _crest(painter, rect):
    """Adorno del apartado elegido."""
    painter.save()
    painter.translate(rect.x(), rect.y())
    painter.scale(rect.width() / 40, rect.height() / 24)
    for points, alpha in ((((2, 1), (8, 3), (20, 15), (32, 3), (38, 1), (20, 21)), 150),
                          (((10, 2), (30, 2), (24, 8), (20, 10), (16, 8)), 80),
                          (((5, 9), (18, 21), (13, 23), (9, 19)), 95),
                          (((35, 9), (22, 21), (27, 23), (31, 19)), 95)):
        color = QColor("#f7b27a")
        color.setAlpha(alpha)
        painter.fillPath(shape(*points), color)
    painter.restore()


# --- Botones ---
class HudButton(QPushButton):
    """`kind`: "row" (lista lateral), "view" (como row, con adorno), "option" (esquina marcada),
    "button" (texto centrado), "chip" (barra superior), "fold" (filtro) o "play"."""
    HEIGHTS = {"play": 42, "chip": 27}

    def __init__(self, text="", kind="button", icon="", dot=False, picture=None):
        super().__init__(text)
        self.kind, self.icon_name, self.dot, self.picture = kind, icon, dot, picture
        self.setFixedHeight(self.HEIGHTS.get(kind, 29))
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)
        if kind != "chip":
            self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

    def sizeHint(self):
        width = QFontMetrics(self._font()).horizontalAdvance(self.text())
        return QSize(width + 18 + (20 if self.icon_name else 0), self.height())

    minimumSizeHint = sizeHint

    def _font(self):
        font = QFont(self.font())
        if self.kind == "play":
            font.setFamilies(["Bahnschrift", "Segoe UI"])
            font.setPixelSize(18)
            font.setWeight(QFont.DemiBold)
        return font

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if not self.isEnabled():
            painter.setOpacity(.45)
        rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        lit = self.isChecked()
        hover = self.underMouse() or self.hasFocus()
        if self.kind == "play":
            self._paint_play(painter, rect, hover)
        else:
            self._paint_body(painter, rect, lit, hover)
        painter.setFont(self._font())
        left = 8
        ink = QColor("#fbd9b8" if lit and self.kind in ("row", "view") else TEXT)
        if self.picture:
            painter.drawPixmap(QRect(8, (self.height() - 20) // 2, 20, 20), self.picture)
            left = 36
        elif self.icon_name:
            size = 16 if self.kind != "chip" else 13
            draw_icon(painter, self.icon_name, QRectF(9, (self.height() - size) / 2, size, size),
                      "#f7b27a" if lit else "#aebfc7")
            left = 32 if self.kind != "chip" else 27
        text = self.text().upper() if self.kind == "play" or (self.kind == "view" and lit) \
            else self.text()
        painter.setPen(QColor("#fff1e2") if self.kind == "play" else ink)
        centred = self.kind in ("button", "play")
        area = self.rect() if centred else self.rect().adjusted(
            left, 0, -20 if self.dot or self.kind == "option" else -7, 0)
        painter.drawText(area, Qt.AlignCenter if centred else Qt.AlignLeft | Qt.AlignVCenter,
                         painter.fontMetrics().elidedText(text, Qt.ElideRight, area.width()))

    def _paint_body(self, painter, rect, lit, hover):
        body = chamfer(rect, 8)
        fill = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        if lit and self.kind == "option":
            painter.fillPath(body, QColor("#3f3229"))
            painter.strokePath(body, QPen(QColor("#a8703f"), 1.1))
        elif lit:
            fill.setColorAt(0, QColor("#7a4826"))
            fill.setColorAt(.5, QColor("#573722"))
            fill.setColorAt(1, QColor("#7a4826"))
            painter.fillPath(body, fill)
            if self.kind == "view":
                _crest(painter, QRectF(rect.right() - 44, rect.top() + 3, 38, rect.height() - 6))
            glow(painter, body, ORANGE)
        else:
            fill.setColorAt(0, QColor(FILL_HOVER if hover else "#1f2e39"))
            fill.setColorAt(1, QColor("#2c4452" if hover else FILL))
            painter.fillPath(body, fill)
            painter.strokePath(body, QPen(QColor(STEEL if hover else LINE), 1.1))
        if self.kind == "option":
            right, bottom = rect.right(), rect.bottom()
            painter.fillPath(shape((right, bottom - 11), (right, bottom - 6), (right - 6, bottom),
                                   (right - 11, bottom)), QColor(ORANGE if lit else STEEL))
        if self.dot:
            centre = QPointF(rect.right() - 12, rect.center().y())
            painter.setPen(Qt.NoPen)
            if lit:
                painter.setBrush(QColor("#8a5a34"))
                painter.drawRect(QRectF(centre.x() - 2, centre.y() - 2, 4, 4))
            else:
                painter.setBrush(QColor(242, 148, 75, 50))
                painter.drawEllipse(centre, 5.5, 5.5)
                painter.setBrush(QColor("#f5a662"))
                painter.drawEllipse(centre, 3.4, 3.4)

    @staticmethod
    def _paint_play(painter, rect, hover):
        rect = rect.adjusted(2, 2, -2, -2)
        x, y, right, bottom = rect.left(), rect.top(), rect.right(), rect.bottom()
        body = chamfer(rect, 11)
        fill = QLinearGradient(rect.topLeft(), rect.topRight())
        for at, color in ((0, "#c96a2b"), (.3, "#7a4a2b"), (.7, "#7a4a2b"), (1, "#c96a2b")):
            fill.setColorAt(at, QColor(color).lighter(118 if hover else 100))
        painter.fillPath(body, fill)
        painter.save()
        painter.setClipPath(body)
        painter.setPen(QPen(QColor(247, 178, 122, 85), 1))
        for sign, start in ((1, x), (-1, right)):  # circuito grabado
            painter.drawPath(shape((start + sign * 8, y + 20), (start + sign * 24, y + 20),
                                   (start + sign * 34, y + 11), (start + sign * 58, y + 11),
                                   closed=False))
            painter.drawPath(shape((start + sign * 14, y + 26), (start + sign * 30, y + 26),
                                   (start + sign * 38, y + 18), closed=False))
        painter.restore()
        glow(painter, body, "#f79a4e", 1.6, 1.4 if hover else 1)
        bright = QColor("#ffb173")
        for path in (((x - 1, y + 9), (x + 9, y - 2), (x + 58, y - 2), (x + 56, y + 1),
                      (x + 11, y + 1), (x - 1, y + 13)),
                     ((right + 1, bottom - 9), (right - 9, bottom + 2), (right - 58, bottom + 2),
                      (right - 56, bottom - 1), (right - 11, bottom - 1), (right + 1, bottom - 13)),
                     ((x + 26, bottom - 1), (x + 52, bottom - 1), (x + 50, bottom + 1.5),
                      (x + 24, bottom + 1.5)),
                     ((right - 52, y - 1.5), (right - 26, y - 1.5), (right - 28, y + 1),
                      (right - 50, y + 1))):
            painter.fillPath(shape(*path), bright)


# --- Utilidades de interfaz ---
def label(text="", name=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)  # los títulos de los juegos son texto ajeno
    widget.setObjectName(name)
    return widget


def row_button(text, checked, kind="row", **options):
    button = HudButton(text, kind, **options)
    button.setToolTip(text)
    button.setCheckable(True)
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
        body = chamfer(QRectF(self.rect()).adjusted(1, 1, -1, -1), 12)
        painter.fillPath(body, QColor("#16222c"))
        painter.strokePath(body, QPen(QColor(STEEL), 1.2))
