"""Ventana sin el marco de Windows, con el armazón del diseño dibujado alrededor.

Conserva lo que da Windows: acoplar a los lados, maximizar con doble clic, sombra y animaciones.
"""
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient)
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from hud import (
    BACKGROUND, CYAN, LINE, ORANGE, PANEL, PLATE, STEEL, TEXT, draw_logo, glow, shape, stripes)

NAME = "GAME HUB • JUEGOS"
BAR, SIDE, DETAILS = 32, 211, 262  # alto de la barra y ancho de los paneles laterales

user32 = ctypes.WinDLL("user32")
dwmapi = ctypes.WinDLL("dwmapi")
GWL_STYLE = -16
FRAME_STYLES = 0x00C00000 | 0x00080000 | 0x00040000 | 0x00020000 | 0x00010000
SWP_FRAMECHANGED = 0x0020 | 0x0001 | 0x0002 | 0x0004 | 0x0010
WM_NCCALCSIZE, WM_NCHITTEST = 0x0083, 0x0084
HTCLIENT, HTCAPTION = 1, 2
# (arriba, abajo, izquierda, derecha) -> borde que se arrastra
EDGES = {(1, 0, 1, 0): 13, (1, 0, 0, 1): 14, (0, 1, 1, 0): 16, (0, 1, 0, 1): 17,
         (1, 0, 0, 0): 12, (0, 1, 0, 0): 15, (0, 0, 1, 0): 10, (0, 0, 0, 1): 11}
GRIP = 6


class MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.IsZoomed.argtypes = [wintypes.HWND]
user32.MonitorFromRect.argtypes = [ctypes.POINTER(wintypes.RECT), wintypes.DWORD]
user32.MonitorFromRect.restype = wintypes.HMONITOR
user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MonitorInfo)]
dwmapi.DwmSetWindowAttribute.argtypes = [
    wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]


class _BarButton(QPushButton):
    """Minimizar, maximizar o cerrar."""

    def __init__(self, name, action):
        super().__init__()
        self.setAccessibleName(name)
        self.setToolTip(name)
        self.setFixedSize(38, 27)
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_Hover)
        self.name = name
        self.clicked.connect(action)

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if self.underMouse():
            painter.fillRect(self.rect(), QColor("#b8402f" if self.name == "Cerrar" else "#33495a"))
        painter.setPen(QPen(QColor(TEXT), 1.2))
        x, y = self.width() / 2, self.height() / 2 + .5
        if self.name == "Minimizar":
            painter.drawLine(QPointF(x - 5, y), QPointF(x + 5, y))
        elif self.name == "Cerrar":
            painter.drawLine(QPointF(x - 4.5, y - 4.5), QPointF(x + 4.5, y + 4.5))
            painter.drawLine(QPointF(x - 4.5, y + 4.5), QPointF(x + 4.5, y - 4.5))
        elif self.window().isMaximized():
            painter.drawRect(QRectF(x - 5, y - 2.5, 7.5, 7.5))
            painter.drawPath(shape((x - 2.5, y - 2.5), (x - 2.5, y - 5), (x + 5, y - 5),
                                   (x + 5, y + 2.5), (x + 2.5, y + 2.5), closed=False))
        else:
            painter.drawRect(QRectF(x - 4.5, y - 4.5, 9, 9))


class HudWindow(QWidget):
    """Coloca el contenido en `content`, bajo la barra de título."""
    minimised = Signal(bool)

    def __init__(self):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setMinimumSize(1000, 600)
        self.headline = ""  # texto de la placa central
        self._cache = None, None
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.buttons = QWidget(objectName="plain")
        row = QHBoxLayout(self.buttons)
        row.setContentsMargins(0, 1, 2, 4)
        row.setSpacing(0)
        for name, action in (("Minimizar", self.showMinimized),
                             ("Maximizar", self._toggle_maximized), ("Cerrar", self.close)):
            row.addWidget(_BarButton(name, action))
        self.buttons.setFixedHeight(BAR)
        root.addWidget(self.buttons, 0, Qt.AlignRight)
        self.content = QHBoxLayout()
        self.content.setSpacing(0)
        root.addLayout(self.content, 1)

    def accounts_top(self):
        """Altura a la que empieza el recuadro de las cuentas, o 0 si no hay."""
        return 0

    # --- Ventana de Windows ---
    def showEvent(self, event):
        super().showEvent(event)
        hwnd = int(self.winId())
        style = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
        if style & FRAME_STYLES != FRAME_STYLES:
            user32.SetWindowLongPtrW(hwnd, GWL_STYLE, style | FRAME_STYLES)
            user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, SWP_FRAMECHANGED)
            for attribute, value in ((20, 1), (34, 0x0065563D)):  # modo oscuro y color del borde
                number = wintypes.DWORD(value)
                dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(number), 4)

    def nativeEvent(self, _, message):
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == WM_NCCALCSIZE and msg.wParam:
            if user32.IsZoomed(msg.hWnd):  # maximizada, Windows la hace mayor que la pantalla
                rect = wintypes.RECT.from_address(msg.lParam)
                info = MonitorInfo(cbSize=ctypes.sizeof(MonitorInfo))
                user32.GetMonitorInfoW(user32.MonitorFromRect(ctypes.byref(rect), 2),
                                       ctypes.byref(info))
                rect.left, rect.top = info.rcWork.left, info.rcWork.top
                rect.right, rect.bottom = info.rcWork.right, info.rcWork.bottom
            return True, 0
        if msg.message == WM_NCHITTEST:
            return True, self._hit(msg)
        return False, 0

    def _hit(self, msg):
        rect = wintypes.RECT()
        user32.GetWindowRect(msg.hWnd, ctypes.byref(rect))
        ratio = self.devicePixelRatioF()
        x = ctypes.c_short(msg.lParam & 0xFFFF).value - rect.left
        y = ctypes.c_short(msg.lParam >> 16 & 0xFFFF).value - rect.top
        width, height, grip = rect.right - rect.left, rect.bottom - rect.top, GRIP * ratio
        if not self.isMaximized():
            edge = (y < grip, y >= height - grip, x < grip, x >= width - grip)
            if any(edge):
                return EDGES.get(tuple(map(int, edge)), HTCLIENT)
        if y < BAR * ratio and x < self.buttons.x() * ratio:
            return HTCAPTION
        return HTCLIENT

    def _toggle_maximized(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    # --- Armazón ---
    def set_headline(self, text):
        if text != self.headline:
            self.headline = text
            self.update(0, 0, self.width(), BAR + 8)

    def _plate(self):
        """(centro, mitad del ancho) de la placa central."""
        return self.width() / 2, max(100, min(250, self.width() / 2 - 335, self.width() * .135))

    def paintEvent(self, event):
        ratio = self.devicePixelRatioF()
        key = self.size(), ratio, self.accounts_top(), self.isMaximized()
        if self._cache[0] != key:
            image = QPixmap(self.size() * ratio)
            image.setDevicePixelRatio(ratio)
            image.fill(QColor(BACKGROUND))
            painter = QPainter(image)
            painter.setRenderHint(QPainter.Antialiasing)
            self._draw_frame(painter, self.width(), self.height())
            painter.end()
            self._cache = key, image
        painter = QPainter(self)
        painter.setClipRect(event.rect())
        painter.drawPixmap(0, 0, self._cache[1])
        if self.headline:
            painter.setRenderHint(QPainter.TextAntialiasing)
            centre, half = self._plate()
            area = QRectF(centre - half + 14, 0, 2 * half - 28, 28)
            font = QFont(self.font())
            for size in (16, 15, 14, 13, 12):
                font.setPixelSize(size)
                if QFontMetrics(font).horizontalAdvance(self.headline) <= area.width():
                    break
            painter.setFont(font)
            painter.setPen(QColor("#f2f7f8"))
            painter.drawText(area, Qt.AlignCenter, painter.fontMetrics().elidedText(
                self.headline, Qt.ElideRight, int(area.width())))

    def _draw_frame(self, painter, width, height):
        pen = QPen(QColor(LINE), 1.2)
        shade = QRadialGradient(width / 2, height * .45, width * .6)
        shade.setColorAt(0, QColor("#111b24"))
        shade.setColorAt(1, QColor("#0b1219"))
        painter.fillRect(0, 0, width, height, shade)
        self._draw_left(painter, height, pen)
        self._draw_right(painter, width, height, pen)
        self._draw_top(painter, width, pen)
        painter.setPen(QPen(QColor(LINE), 1))
        painter.setBrush(Qt.NoBrush)
        if not self.isMaximized():
            painter.drawRoundedRect(QRectF(.5, .5, width - 1, height - 1), 7, 7)

    @staticmethod
    def _panel(painter, points, pen, height):
        fill = QLinearGradient(0, 0, 0, height)
        for at, color in ((0, "#1b2a35"), (.35, PANEL), (1, "#15202a")):
            fill.setColorAt(at, QColor(color))
        body = shape(*points)
        painter.fillPath(body, fill)
        painter.strokePath(body, pen)

    def _draw_left(self, painter, height, pen):
        top = self.accounts_top()
        low = top or height - 40
        wide, narrow = SIDE, SIDE - 7
        self._panel(painter, [
            (0, 0), (narrow, 0), (narrow, 118), (wide, 126), (wide, 245), (narrow, 252),
            (narrow, height * .5), (wide, height * .5 + 8), (wide, low - 48), (narrow, low - 38),
            (narrow, low + 12), (wide, low + 20), (wide, height), (0, height)], pen, height)
        painter.strokePath(shape((narrow, 50), (narrow + 5, 54), (narrow + 5, 66), (narrow, 69)), pen)
        for i in range(6):  # rejilla naranja del borde
            y = low - 33 + i * 7.5
            painter.fillPath(shape((narrow + 1.5, y + 3), (wide - 1, y), (wide - 1, y + 4),
                                   (narrow + 1.5, y + 7)), QColor("#d9713a"))
        if not top:
            return
        fill = QLinearGradient(0, top, 0, height)
        fill.setColorAt(0, QColor("#20303c"))
        fill.setColorAt(1, QColor("#18242e"))
        box = shape((0, top), (97, top), (112, top + 14), (193, top + 14), (wide, top + 30),
                    (wide, height), (0, height))
        painter.fillPath(box, fill)
        painter.strokePath(box, pen)
        painter.fillPath(shape((106, top + 5), (131, top + 5), (136, top + 11), (111, top + 11)),
                         QColor("#476270"))
        stripes(painter, 134, top + 5, 24, 6, 3, "#476270", 5, 1)
        glow(painter, shape((wide - .5, top + 34), (wide - .5, height - 18), closed=False),
             ORANGE, 2.2)

    def _draw_right(self, painter, width, height, pen):
        left = width - DETAILS
        self._panel(painter, [
            (left + 5, 0), (width, 0), (width, height), (left - 6, height), (left - 6, height - 58),
            (left + 2, height - 66), (left + 2, 212), (left - 3, 206), (left - 3, 117),
            (left + 5, 108)], pen, height)
        painter.fillPath(shape((left - 3, 117), (left + 5, 108), (left + 5, 156), (left - 3, 163)),
                         QColor("#1d2c37"))
        for i in range(3):
            y = 130 + i * 11
            painter.fillPath(shape((left - 2, y + 6), (left + 5, y), (left + 5, y + 7),
                                   (left - 2, y + 13)), QColor("#476270"))
        glow(painter, shape((left + 5, 30), (left + 5, 92), closed=False), ORANGE, 2.2)
        glow(painter, shape((left - 1, 166), (left - 1, 211), closed=False), ORANGE, 2)
        bottom = height - 8
        painter.strokePath(shape((left + 66, height), (left + 73, bottom + 1), (width - 29, bottom + 1),
                                 (width, height - 36), closed=False), pen)
        stripes(painter, width - 144, bottom - 5, 40, 4, 8, CYAN, -3, -1)
        bar = shape((width - 97, bottom - 5), (width - 26, bottom - 5), (width - 30, bottom - 1),
                    (width - 101, bottom - 1))
        glow(painter, bar, ORANGE, .8)
        painter.fillPath(bar, QColor("#ffb173"))

    def _draw_top(self, painter, width, pen):
        fill = QLinearGradient(0, 0, 0, BAR)
        fill.setColorAt(0, QColor("#1a2833"))
        fill.setColorAt(1, QColor(PLATE))
        # franja que une las tres placas
        painter.fillRect(QRectF(210, 0, width - 420, 18), QColor("#121c25"))
        # (el contorno inferior se ve; el superior queda en el borde de la ventana)
        title = [(0, -2), (0, 36), (90, 36), (97, 30), (198, 30), (218, 12), (295, 12), (306, -2)]
        right = [(width - 307, -2), (width - 297, 12), (width - 184, 12), (width - 164, 27),
                 (width, 27), (width, -2)]
        painter.setPen(pen)
        painter.drawLine(QPointF(262, 19), QPointF(width - 260, 19))
        for points in (title, right):
            painter.fillPath(shape(*points), fill)
            painter.strokePath(shape(*points), pen)
        glow(painter, shape((112, 30), (186, 30), closed=False), CYAN, 1.2)
        glow(painter, shape((width - 254, 12), (width - 194, 12), closed=False), CYAN, 1.2)
        bar = shape((221, 17), (261, 17), (257, 21), (217, 21))
        glow(painter, bar, ORANGE, .8)
        painter.fillPath(bar, QColor("#ffb173"))
        painter.fillPath(shape((width - 184, 13), (width - 145, 13), (width - 131, 26),
                               (width - 166, 26)), QColor("#1d2c37"))
        stripes(painter, width - 177, 15, 36, 8, 3, "#57707e", 7)

        centre, half = self._plate()
        base = half - 23
        room = centre - half - 312  # entre la placa del título y la central
        length = max(0, min(56, room))
        if length > 20:
            stripes(painter, centre - half - length + 2, 6, length, 8, 9, CYAN, 6, -1)
            stripes(painter, centre + half - 2, 6, length, 8, 9, CYAN, -6, 1)
        plate = shape((centre - half, -2), (centre - base, 28), (centre + base, 28),
                      (centre + half, -2))
        painter.fillPath(plate, fill)
        painter.strokePath(plate, QPen(QColor(STEEL), 1.2))
        glow(painter, shape((centre - base * .75, 28), (centre + base * .75, 28), closed=False),
             CYAN, 1.3)

        draw_logo(painter, QRectF(13, 6, 18, 18))
        font = QFont("Bahnschrift")
        font.setPixelSize(16)
        font.setWeight(QFont.DemiBold)
        painter.setFont(font)
        painter.setPen(QColor("#f2f7f8"))
        painter.drawText(QRectF(38, 0, 162, 31), Qt.AlignLeft | Qt.AlignVCenter, NAME)
