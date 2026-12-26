"""Ventana sin el marco de Windows, con su propia barra de título.

Conserva lo que da Windows: acoplar a los lados, maximizar con doble clic, sombra y animaciones.
"""
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from hud import (
    BACKGROUND, LINE, MUTED, PLATE, TEXT, blend, draw_logo, shape)

NAME = "GLAUNCHER"
BAR, SIDE, DETAILS = 29, 202, 266  # alto de la barra y ancho de los paneles laterales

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
        self.setFixedSize(39, 27)
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_Hover)
        self.name = name
        self.clicked.connect(action)

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if self.underMouse():
            painter.fillRect(self.rect(), QColor("#b8402f" if self.name == "Cerrar" else "#364457"))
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
        self.headline = ""  # texto en el centro de la barra
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.buttons = QWidget(objectName="plain")
        row = QHBoxLayout(self.buttons)
        row.setContentsMargins(0, 1, 2, 1)
        row.setSpacing(0)
        for name, action in (("Minimizar", self.showMinimized),
                             ("Maximizar", self._toggle_maximized), ("Cerrar", self.close)):
            row.addWidget(_BarButton(name, action))
        self.buttons.setFixedHeight(BAR)
        root.addWidget(self.buttons, 0, Qt.AlignRight)
        self.content = QHBoxLayout()
        self.content.setSpacing(0)
        root.addLayout(self.content, 1)

    # --- Ventana de Windows ---
    def showEvent(self, event):
        super().showEvent(event)
        hwnd = int(self.winId())
        style = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
        if style & FRAME_STYLES != FRAME_STYLES:
            user32.SetWindowLongPtrW(hwnd, GWL_STYLE, style | FRAME_STYLES)
            user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, SWP_FRAMECHANGED)
            for attribute, value in ((20, 1), (34, 0x00594838)):  # modo oscuro y color del borde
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
            self.update(0, 0, self.width(), BAR)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setClipRect(event.rect())
        width, height = self.width(), self.height()
        painter.fillRect(self.rect(), QColor(BACKGROUND))
        painter.fillRect(QRectF(0, BAR, SIDE, height - BAR), blend(
            QPointF(0, BAR), QPointF(0, height), "#202b3a", "#1e2939", "#1c2534"))
        painter.fillRect(QRectF(0, 0, width, BAR), QColor(PLATE))
        painter.fillRect(QRectF(SIDE - 1, BAR, 1, height - BAR), QColor(LINE))
        painter.fillRect(QRectF(0, BAR - 1, width, 1), QColor(LINE))
        draw_logo(painter, QRectF(13, 4, 20, 20))
        font = QFont(self.font())
        font.setPixelSize(14)
        font.setWeight(QFont.DemiBold)
        painter.setFont(font)
        painter.setPen(QColor(TEXT))
        painter.drawText(QRectF(41, 0, 150, BAR - 1), Qt.AlignLeft | Qt.AlignVCenter, NAME)
        if self.headline:
            half = min(300, width / 2 - SIDE)
            area = QRectF(width / 2 - half, 0, 2 * half, BAR - 1)
            font.setWeight(QFont.Normal)
            painter.setFont(font)
            painter.setPen(QColor(MUTED))
            painter.drawText(area, Qt.AlignCenter, painter.fontMetrics().elidedText(
                self.headline, Qt.ElideRight, int(area.width())))
