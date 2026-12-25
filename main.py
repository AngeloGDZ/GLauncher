"""GLauncher: arranque de la aplicación."""
import ctypes
import subprocess
import sys

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

import config
import startup
from hud import BACKGROUND, draw_logo
from launcher import Launcher

INSTANCE = "GLauncher-single-instance"


def app_icon():
    icon = QIcon()
    for side in (16, 24, 32, 48, 256):
        image = QPixmap(side, side)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(BACKGROUND)
        painter.drawRoundedRect(image.rect(), side * .2, side * .2)
        draw_logo(painter, QRectF(side * .13, side * .11, side * .74, side * .74))
        painter.end()
        icon.addPixmap(image)
    return icon


def already_running():
    """Si ya está abierta, le pide que pase al frente."""
    socket = QLocalSocket()
    ctypes.windll.user32.AllowSetForegroundWindow(-1)
    socket.connectToServer(INSTANCE)
    if not socket.waitForConnected(300):
        return False
    socket.disconnectFromServer()
    return True


def wait_for(copy):
    """Deja un proceso mínimo que volverá a abrir GLauncher cuando acabe el juego."""
    subprocess.Popen(
        [startup.PYTHON, "-I", "-S", startup.MAIN.with_name("waiting.py"), copy.folder,
         copy.id if copy.store == "steam" else "", config.PATH.with_name("playing")],
        cwd=startup.MAIN.parent)


def main():
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("GLauncher")
    app = QApplication(sys.argv)
    if already_running():
        return 0
    app.setApplicationName("GLauncher")
    app.setWindowIcon(app_icon())
    window = Launcher(config.load())
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)
    server.listen(INSTANCE)

    def second_launch():
        server.nextPendingConnection().deleteLater()
        window.open()

    server.newConnection.connect(second_launch)

    def suspend(copy):
        """Mientras se juega, la aplicación se cierra para liberar memoria."""
        try:
            window.save()
            wait_for(copy)
        except OSError:
            window.showMinimized()
            return
        server.close()
        window.hide()
        QTimer.singleShot(1500, app.quit)  # margen para que Windows entregue la orden de abrir

    window.playing.connect(suspend)
    window.open()
    if startup.register(first=not window.preferences["startup_added"]):
        window.remember("startup_added", True)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
