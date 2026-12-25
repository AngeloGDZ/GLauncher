"""Ventana de GLauncher: los juegos de todas las bibliotecas, su ficha y las cuentas."""
import os
import random
import threading
import time
from datetime import datetime

from PySide6.QtCore import (
    QAbstractListModel, QEasingCurve, QEvent, QModelIndex, QRect, QRectF, QSize, Qt, QTimer,
    QVariantAnimation, Signal)
from PySide6.QtGui import (
    QColor, QGuiApplication, QKeySequence, QLinearGradient, QPainter, QPen, QPixmap, QShortcut)
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QLineEdit, QListView, QPushButton, QStyle,
    QStyledItemDelegate, QVBoxLayout, QWidget)

import accounts
import achievements
import config
import library
from achievementsview import AchievementsView
from covers import AVATAR, Avatars, Covers
from filters import FilterPanel, spanish, traits
from frame import DETAILS, NAME, SIDE, HudWindow
from hud import (
    CYAN, LINE, MUTED, ORANGE, STEEL, STYLE, TEXT, HudButton, Popup, chamfer, clear,
    draw_icon, glow, label, row_button, scroll_column, shape)
from nowplaying import NowPlaying

COVER = QSize(140, 210)
CARD = QSize(176, 248)
BIG_COVER = QSize(184, 276)
VIEWS = {"installed": "Instalados", "missing": "No instalados", "favorites": "Favoritos",
         "all": "Todos", "excluded": "Excluidos"}
# orden -> (nombre en el botón, nombre completo)
SORTS = {"recent": ("Recientes", "Recientes"), "name": ("Nombre", "Nombre"),
         "played": ("Tiempo", "Tiempo de juego"), "achievements": ("Logros", "Logros conseguidos"),
         "newest": ("Año", "Año de salida"), "score": ("Nota", "Nota de la crítica")}
SPIN = 5000  # milisegundos que tarda en elegir un juego al azar
REREAD = 30  # segundos mínimos entre lecturas al volver a la ventana


def hours(minutes):
    return f"{max(1, round(minutes / 60))} h"


def draw_brackets(painter, rect, color, across, down, width=2.6, shine=False):
    """Esquinas reforzadas alrededor de una portada."""
    x, y, right, bottom = rect.left(), rect.top(), rect.right(), rect.bottom()
    for corner_x, corner_y, h, v in ((x, y, 1, 1), (right, y, -1, 1),
                                     (x, bottom, 1, -1), (right, bottom, -1, -1)):
        path = shape((corner_x + h * across, corner_y), (corner_x + h * 8, corner_y),
                     (corner_x, corner_y + v * 8), (corner_x, corner_y + v * down), closed=False)
        if shine:
            glow(painter, path, color, width, .7)
        else:
            painter.strokePath(path, QPen(QColor(color), width, Qt.SolidLine, Qt.FlatCap))


class GameModel(QAbstractListModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.games = []

    def show(self, games):
        self.beginResetModel()
        self.games = games
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.games)

    def data(self, index, role=Qt.DisplayRole):
        if role in (Qt.DisplayRole, Qt.AccessibleTextRole, Qt.ToolTipRole):
            return self.games[index.row()].title
        return None


class CardDelegate(QStyledItemDelegate):
    OUT = 7  # lo que sobresale el marco de la portada

    def __init__(self, launcher):
        super().__init__(launcher)
        self.launcher = launcher
        self.width = CARD.width()  # crece para repartir el espacio que sobra
        self.covers = Covers(COVER)
        self.avatars = Avatars()
        self._frames = {}

    def sizeHint(self, _option, _index):
        return QSize(self.width, CARD.height())

    def _frame(self, state, ratio):
        """Marco ya dibujado: trazar los brillos en cada tarjeta sería lento al desplazarse."""
        if (state, ratio) not in self._frames:
            room = self.OUT + 6
            image = QPixmap(QSize(COVER.width() + 2 * room, COVER.height() + 2 * room) * ratio)
            image.setDevicePixelRatio(ratio)
            image.fill(Qt.transparent)
            painter = QPainter(image)
            painter.setRenderHint(QPainter.Antialiasing)
            cover = QRectF(room, room, COVER.width(), COVER.height())
            band = chamfer(cover.adjusted(-6, -6, 6, 6), 9, True).subtracted(
                chamfer(cover, 7, True))
            painter.fillPath(band, QColor("#1a2833"))
            thin = chamfer(cover.adjusted(-2.5, -2.5, 2.5, 2.5), 8, True)
            outer = cover.adjusted(-self.OUT + 1, -self.OUT + 1, self.OUT - 1, self.OUT - 1)
            painter.strokePath(chamfer(outer, 8, True), QPen(QColor(LINE), 1))
            if state == "selected":
                glow(painter, thin, ORANGE, 2.2)
                draw_brackets(painter, outer, CYAN, 30, 38, 2.6, True)
            else:
                painter.strokePath(thin, QPen(QColor("#0b1219"), 1.6))
                draw_brackets(painter, outer, "#a9c6d3" if state == "hover" else STEEL, 30, 38)
            painter.end()
            self._frames[state, ratio] = image
        return self._frames[state, ratio]

    def paint(self, painter, option, index):
        game = index.model().games[index.row()]
        cover = QRect(option.rect.x() + (option.rect.width() - COVER.width()) // 2,
                      option.rect.y() + 9, COVER.width(), COVER.height())
        hover = bool(option.state & QStyle.State_MouseOver)
        selected = bool(option.state & QStyle.State_Selected)
        bright = game.installed or hover or selected
        ratio = painter.device().devicePixelRatioF()
        painter.save()
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        image = self.covers.get(game.cover, ratio) if game.cover else None
        if image:
            painter.setOpacity(1 if bright else .5)
            painter.drawPixmap(cover, image)
            painter.setOpacity(1)
        elif game.cover in self.covers.previews:
            painter.fillRect(cover, QColor("#0b1219"))
            painter.setOpacity(1 if bright else .5)
            painter.drawImage(cover, self.covers.previews[game.cover])
            painter.setOpacity(1)
        else:
            painter.fillPath(chamfer(QRectF(cover), 7, True), QColor("#22313c"))
        if not game.cover:
            painter.setPen(QColor(TEXT))
            painter.drawText(cover.adjusted(8, 34, -8, -34),
                             Qt.AlignCenter | Qt.TextWordWrap, game.title)
        frame = self._frame("selected" if selected else "hover" if hover else "normal", ratio)
        room = self.OUT + 6
        painter.drawPixmap(cover.x() - room, cover.y() - room, frame)

        stores = list(dict.fromkeys(library.STORES[c.store] for c in game.copies))
        text = stores[0] + (f"  +{len(stores) - 1}" if len(stores) > 1 else "")
        self._badge(painter, cover.left() + 5, cover.bottom() - 24, text)
        account = self.launcher.steam_account(game)
        if account:
            self.avatars.draw(painter, cover.right() - AVATAR - 4, cover.bottom() - AVATAR - 3,
                              account)
        if self.launcher.is_favorite(game):
            self._badge(painter, cover.left() + 5, cover.top() + 5, "★", ORANGE)
        painter.setPen(QColor(TEXT if bright else MUTED))
        line = QRect(cover.x() - 6, cover.bottom() + 9, cover.width() + 12, 20)
        painter.drawText(line, Qt.AlignCenter,
                         painter.fontMetrics().elidedText(game.title, Qt.ElideRight, line.width()))
        painter.restore()

    @staticmethod
    def _badge(painter, x, y, text, color="#ffffff"):
        rect = QRect(x, y, painter.fontMetrics().horizontalAdvance(text) + 11, 19)
        painter.setPen(QPen(QColor(80, 108, 124, 130), 1))
        painter.setBrush(QColor(16, 25, 33, 228))
        painter.drawRoundedRect(rect, 3, 3)
        painter.setPen(QColor(color))
        painter.drawText(rect, Qt.AlignCenter, text)


class GameGrid(QListView):
    typed = Signal(object)  # tecla que va al buscador
    picked = Signal(object)  # juego seleccionado
    options = Signal(object, QRect)  # clic derecho: juego y su tarjeta en pantalla
    touched = Signal()  # ratón, rueda o teclado

    def __init__(self, model, delegate):
        super().__init__(objectName="plain")
        self.setModel(model)
        self.setItemDelegate(delegate)
        self.setViewMode(QListView.IconMode)
        self.setMovement(QListView.Static)
        self.setResizeMode(QListView.Adjust)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)  # las columnas no bailan
        self.setFrameShape(QListView.NoFrame)
        self.verticalScrollBar().setSingleStep(40)
        self.setMouseTracking(True)
        self.viewport().setAttribute(Qt.WA_Hover)
        self.viewport().setAutoFillBackground(False)
        delegate.covers.loaded.connect(self.viewport().update)

    def resizeEvent(self, event):
        width = event.size().width() - 1
        self.itemDelegate().width = max(CARD.width(), width // max(1, width // CARD.width()))
        self.scheduleDelayedItemsLayout()
        super().resizeEvent(event)

    def currentChanged(self, current, previous):
        super().currentChanged(current, previous)
        if current.isValid():
            self.picked.emit(self.model().games[current.row()])

    def mousePressEvent(self, event):
        self.touched.emit()
        super().mousePressEvent(event)

    def wheelEvent(self, event):
        self.touched.emit()
        super().wheelEvent(event)

    def center_on(self, position):
        """Centra la fila de `position`, que puede quedar entre dos juegos."""
        columns = max(1, (self.viewport().width() - 1) // self.itemDelegate().width)
        self.verticalScrollBar().setValue(round(
            (position / columns + .5) * CARD.height() - self.viewport().height() / 2))

    def contextMenuEvent(self, event):
        index = self.indexAt(event.pos())
        if index.isValid():
            self.setCurrentIndex(index)
            rect = self.visualRect(index)
            self.options.emit(self.model().games[index.row()],
                              QRect(self.viewport().mapToGlobal(rect.topLeft()), rect.size()))

    def keyPressEvent(self, event):
        self.touched.emit()
        plain = not event.modifiers() & (Qt.ControlModifier | Qt.AltModifier)
        if event.key() == Qt.Key_Backspace or (
                plain and event.text().strip() and event.text().isprintable()):
            self.typed.emit(event)
        else:
            super().keyPressEvent(event)


class SearchBox(QWidget):
    """Buscador con lupa y un botón que vuelve al juego seleccionado."""
    leave = Signal()
    locate = Signal()

    def __init__(self):
        super().__init__(objectName="plain")
        self.setFixedHeight(27)
        self.field = QLineEdit(placeholderText="Buscar en todas tus bibliotecas")
        self.field.setAccessibleName("Buscar juegos")
        self.field.installEventFilter(self)
        self.target = QPushButton(toolTip="Ir al juego seleccionado")
        self.target.setAccessibleName("Ir al juego seleccionado")
        self.target.setStyleSheet("background: transparent; border: none;")
        self.target.setFixedSize(26, 25)
        self.target.setCursor(Qt.PointingHandCursor)
        self.target.setFocusPolicy(Qt.NoFocus)
        self.target.clicked.connect(self.locate)
        row = QHBoxLayout(self)
        row.setContentsMargins(26, 1, 2, 1)
        row.setSpacing(0)
        row.addWidget(self.field, 1)
        row.addWidget(self.target)
        self.setFocusProxy(self.field)

    def eventFilter(self, _, event):
        if event.type() in (QEvent.FocusIn, QEvent.FocusOut):
            self.update()
        elif event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Down:
                self.leave.emit()
                return True
            if event.key() == Qt.Key_Escape and self.field.text():
                self.field.clear()
                return True
        return False

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        body = chamfer(QRectF(self.rect()).adjusted(1, 1, -1, -1), 4, True)
        painter.fillPath(body, QColor("#15212b"))
        painter.strokePath(body, QPen(QColor(ORANGE if self.field.hasFocus() else LINE), 1.1))
        draw_icon(painter, "search", QRectF(8, 7, 13, 13), STEEL)
        draw_icon(painter, "target", QRectF(self.target.x() + 5, 5, 16, 16), STEEL)


class CoverFrame(QWidget):
    """Portada grande de la ficha."""

    def __init__(self, launcher, game):
        super().__init__()
        self.launcher, self.game = launcher, game
        self.setFixedHeight(BIG_COVER.height() + 10)

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        cover = QRect((self.width() - BIG_COVER.width()) // 2, 5, BIG_COVER.width(),
                      BIG_COVER.height())
        image = self.launcher.big_covers.get(self.game.cover, self.devicePixelRatioF()) \
            if self.game.cover else None
        if image:
            painter.drawPixmap(cover, image)
        else:
            painter.fillPath(chamfer(QRectF(cover), 8, True), QColor("#22313c"))
            painter.setPen(QColor(TEXT))
            painter.drawText(cover.adjusted(12, 0, -12, 0), Qt.AlignCenter | Qt.TextWordWrap,
                             self.game.title)
        edge = QRectF(cover).adjusted(-2, -2, 2, 2)
        painter.strokePath(chamfer(edge, 8, True), QPen(QColor(LINE), 1.2))
        draw_brackets(painter, edge, "#72dbe4", 24, 22, 2.8, True)


class ProgressRow(QWidget):
    """Logros conseguidos, con una insignia que se enciende al completarlos."""

    def __init__(self, progress):
        super().__init__()
        self.progress = progress
        self.text = f"{progress.done} de {progress.total} logros · {progress.percent} %"
        self.setAccessibleName(self.text)
        self.setFixedHeight(36)

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        width = self.width() - 40
        painter.setPen(QColor(MUTED))
        painter.drawText(QRect(0, 0, width, 19), Qt.AlignLeft | Qt.AlignVCenter, self.text)
        bar = QRectF(1, 23, width - 2, 7)
        painter.strokePath(chamfer(bar, 2, True), QPen(QColor("#6b5a44"), 1))
        if self.progress.done:
            inner = bar.adjusted(1.5, 1.5, -1.5, -1.5)
            inner.setWidth(max(4, inner.width() * self.progress.done / self.progress.total))
            fill = QLinearGradient(bar.topLeft(), bar.topRight())
            fill.setColorAt(0, QColor("#e0803f"))
            fill.setColorAt(1, QColor("#f3c567"))
            painter.fillRect(inner, fill)
        complete = not self.progress.missing
        x, y = self.width() - 17, 18

        def hexagon(r):
            return shape(*((x + r * a, y + r * b) for a, b in (
                (0, -1), (.87, -.5), (.87, .5), (0, 1), (-.87, .5), (-.87, -.5))))
        painter.fillPath(hexagon(15), QColor("#123540" if complete else "#1b2831"))
        color = CYAN if complete else "#476270"
        if complete:
            glow(painter, hexagon(15), color, 1.4)
        else:
            painter.strokePath(hexagon(15), QPen(QColor(color), 1.4))
        painter.strokePath(hexagon(11), QPen(QColor(color), 1))
        draw_icon(painter, "favorites", QRectF(x - 6, y - 6, 12, 12), color)


class Launcher(HudWindow):
    playing = Signal(object)  # copia que se acaba de abrir
    _scanned = Signal(object, object)
    _progress_read = Signal(object)

    def __init__(self, preferences):
        super().__init__()
        self.preferences = preferences
        self.setWindowTitle(NAME)
        self.setStyleSheet(STYLE)
        self.favorites = set(preferences["favorites"])  # claves de copias: "steam_730"
        self.excluded = set(preferences["excluded"])  # como los favoritos
        self.choices = dict(preferences["choices"])  # copia elegida para un juego -> cuenta, o ""
        self.sort = preferences["sort"] if preferences["sort"] in SORTS else "recent"
        self.games = []
        self.traits = {}  # juego (por identidad) -> lo que miran los filtros
        self.progress = {}  # clave de copia -> progresos, uno por cuenta
        self.known = accounts.Accounts()
        self.view, self.source = "installed", ("", "")  # tienda y cuenta del filtro
        self.reversed = bool(preferences["reversed"])
        self.selected = None
        self._route = []  # puntos por los que pasa la elección al azar; vacía si no hay
        self.spin = QVariantAnimation(self, startValue=0.0, duration=SPIN,
                                      easingCurve=QEasingCurve.OutQuart)
        self.spin.valueChanged.connect(self._spin_to)
        self.spin.finished.connect(self._end_spin)
        self._schemas = achievements.Schemas()
        self._scanning = self._reading = False
        self._read_at = 0.0
        self._save_timer = QTimer(self, singleShot=True, interval=400)
        self._save_timer.timeout.connect(self.save)

        self.popup = Popup(self)
        self.content.addWidget(self._sidebar())
        self.filters = FilterPanel(self)
        self.filters.changed.connect(lambda: self._show())
        self.filters.closed.connect(self._mark_filters)
        self.content.addWidget(self._main(), 1)
        self.content.addWidget(self._details())
        self._message_timer = QTimer(self, singleShot=True, interval=8000)
        self._message_timer.timeout.connect(self.message_bar.hide)
        self._scanned.connect(self._loaded)
        self._progress_read.connect(self._set_progress)
        QShortcut(QKeySequence.Find, self, self.search_box.setFocus)
        QShortcut(QKeySequence.Refresh, self, self.reload)
        self.song = NowPlaying(self)
        self.song.changed.connect(self.set_headline)

    # --- Construcción ---
    def _sidebar(self):
        side = QWidget(objectName="plain")
        side.setFixedWidth(SIDE)
        box = QVBoxLayout(side)
        box.setContentsMargins(13, 17, 0, 12)
        box.setSpacing(7)
        box.addWidget(label("JUEGOS", "caption"))
        views = QWidget(objectName="plain")
        column = QVBoxLayout(views)
        column.setContentsMargins(0, 0, 20, 5)
        column.setSpacing(6)
        self.view_buttons = {}
        for key, name in VIEWS.items():
            button = row_button(name, key == self.view, "view", icon=key)
            button.setAutoExclusive(True)
            button.clicked.connect(lambda _=False, k=key: self._set_view(k))
            self.view_buttons[key] = button
            column.addWidget(button)
        box.addWidget(views)
        box.addWidget(label("BIBLIOTECAS", "caption"))
        area, self.sources = scroll_column(20)
        area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        box.addWidget(area, 1)
        self.accounts_holder = QWidget(objectName="plain")
        self.accounts_box = QVBoxLayout(self.accounts_holder)
        self.accounts_box.setContentsMargins(0, 26, 20, 0)
        self.accounts_box.setSpacing(6)
        box.addWidget(self.accounts_holder)
        return side

    def accounts_top(self):
        if not self.known.all:
            return 0
        return self.accounts_holder.mapTo(self, self.accounts_holder.rect().topLeft()).y() + 8

    def _main(self):
        page = QWidget(objectName="plain")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(12, 11, 10, 8)
        self.games_page = QWidget(objectName="plain")
        box = QVBoxLayout(self.games_page)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(9)
        bar = QHBoxLayout()
        bar.setContentsMargins(0, 0, 8, 0)
        bar.setSpacing(9)
        self.search_box = SearchBox()
        self.search = self.search_box.field
        self.search.textChanged.connect(lambda: self._show())
        self.search.returnPressed.connect(self._play_found)
        self.search_box.leave.connect(lambda: self.grid.setFocus())
        self.search_box.locate.connect(lambda: self.grid.scrollTo(
            self.grid.currentIndex(), QAbstractItemView.PositionAtCenter))
        self.count = HudButton("", "chip")
        self.count.setAttribute(Qt.WA_TransparentForMouseEvents)  # solo informa
        self.count.setFocusPolicy(Qt.NoFocus)
        self.sort_button = HudButton("", "chip")
        self.sort_button.setToolTip("Orden de los juegos")
        self.sort_button.clicked.connect(self._open_sorts)
        self.filter_button = HudButton("Filtros", "chip", "filter")
        self.filter_button.setCheckable(True)
        self.filter_button.clicked.connect(self._open_filters)
        self.random_button = HudButton("Al azar", "chip", "dice")
        self.random_button.setToolTip("Elegir al azar uno de los juegos de la lista")
        self.random_button.clicked.connect(self._pick_random)
        self.unfilter = HudButton("✕", "chip")
        self.unfilter.setToolTip("Quitar filtros")
        self.unfilter.setAccessibleName("Quitar filtros")
        self.unfilter.clicked.connect(self.filters.clear)
        self.unfilter.hide()
        bar.addWidget(self.search_box, 1)
        for button in (self.count, self.sort_button, self.random_button, self.unfilter,
                       self.filter_button):
            bar.addWidget(button)
        box.addLayout(bar)
        self.model = GameModel(self)
        self.grid = GameGrid(self.model, CardDelegate(self))
        self.grid.typed.connect(self._type)
        self.grid.picked.connect(self._pick)
        self.grid.options.connect(self._open_options)
        self.grid.touched.connect(self._end_spin)
        self.grid.activated.connect(lambda index: self.play(self.model.games[index.row()]))
        box.addWidget(self.grid, 1)
        self.empty = label("Buscando tus juegos…", "muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setWordWrap(True)
        box.addWidget(self.empty, 1)
        self.grid.hide()
        outer.addWidget(self.games_page, 1)
        self.achievements = AchievementsView(self.popup)
        self.achievements.closed.connect(self._show_games)
        self.achievements.failed.connect(self.say)
        self.achievements.hide()
        outer.addWidget(self.achievements, 1)
        self.message = label("", "status")
        self.message.setWordWrap(True)
        self.undo = HudButton("Deshacer", "chip")
        self.undo.clicked.connect(self._undo)
        self.message_bar = QWidget(objectName="plain")
        row = QHBoxLayout(self.message_bar)
        row.setContentsMargins(4, 0, 10, 0)
        row.addWidget(self.message, 1)
        row.addWidget(self.undo)
        self.message_bar.hide()
        outer.addWidget(self.message_bar)
        return page

    def _details(self):
        side = QWidget(objectName="plain")
        side.setFixedWidth(DETAILS)
        box = QVBoxLayout(side)
        box.setContentsMargins(15, 5, 3, 16)
        self.details_area, self.details = scroll_column(11)
        self.details.setSpacing(7)
        box.addWidget(self.details_area)
        self.big_covers = Covers(BIG_COVER, 8)
        self.big_covers.loaded.connect(self.details_area.viewport().update)
        return side

    # --- Ventana ---
    def open(self):
        if not self.isVisible():
            self._restore_place()
        if self.preferences["maximized"] and not self.isVisible():
            self.showMaximized()
        else:
            self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
            self.show()
        self.raise_()
        self.activateWindow()
        self.grid.setFocus()
        self.reload()

    def _restore_place(self):
        place = self.preferences["place"]
        rect = QRect(*place) if place else QRect(0, 0, 1244, 800)
        screen = QGuiApplication.screenAt(rect.center()) if place else None
        area = (screen or QGuiApplication.primaryScreen()).availableGeometry()
        rect.setSize(rect.size().boundedTo(area.size()))
        if not screen:
            rect.moveCenter(area.center())
        self.setGeometry(rect)

    def remember(self, key, value):
        self.preferences[key] = value
        self._save_timer.start()

    def save(self):
        self.preferences["maximized"] = self.isMaximized()
        if not self.isMaximized() and not self.isMinimized():
            self.preferences["place"] = list(self.geometry().getRect())
        try:
            config.save(self.preferences)
        except OSError:
            self.say("No se pudieron guardar las preferencias.")

    def closeEvent(self, event):
        self.save()
        self.song.set_active(False)
        super().closeEvent(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange:
            self.song.set_active(not self.isMinimized())
        if event.type() == QEvent.ActivationChange and self.isActiveWindow() and self._read_at:
            if time.monotonic() - self._read_at > REREAD:
                self.reload()  # puede haberse instalado algo mientras tanto
            else:
                self._refresh_accounts()

    def showEvent(self, event):
        super().showEvent(event)
        self.song.set_active(True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.count.setVisible(self.width() >= 1150)  # sin sitio, manda el buscador

    def _open_filters(self):
        self.filters.open_below(self.filter_button)
        self._mark_filters()

    def _mark_filters(self):
        """El botón queda encendido con el panel abierto o con algún filtro puesto."""
        self.filter_button.setChecked(self.filters.isVisible() or bool(self.filters.active))

    def _show_games(self):
        self.achievements.hide()
        self.games_page.show()

    def _show_achievements(self, progress, galaxy_key):
        self.achievements.show_game(progress, galaxy_key)
        self.games_page.hide()
        self.achievements.show()

    def say(self, text, undo=None):
        self.message.setText(text)
        self._undo_action = undo
        self.undo.setVisible(undo is not None)
        self.message_bar.show()
        self._message_timer.start()

    def _undo(self):
        self.message_bar.hide()
        self._undo_action()

    # --- Datos ---
    def reload(self):
        """Vuelve a leer las bibliotecas sin detener la interfaz."""
        if not self._scanning:
            self._scanning = True
            threading.Thread(target=self._scan, daemon=True).start()

    def _scan(self):
        known, games = accounts.Accounts(), None
        try:
            known = accounts.load()
            games = library.scan(known)
        finally:
            self._send(self._scanned, known, games)

    @staticmethod
    def _send(signal, *values):
        try:
            signal.emit(*values)
        except (RuntimeError, TypeError):
            pass  # la aplicación se está cerrando

    def _loaded(self, known, games):
        self._scanning = False
        self._read_at = time.monotonic()
        if games is None:
            if not self.games:
                self.empty.setText("No se pudieron leer tus bibliotecas.")
            return
        self.known, self.games = known, games
        self.grid.itemDelegate().avatars.clear()
        self._read_traits()
        self._fill_sources()
        self._fill_accounts()
        self._show(keep_place=True)
        # Después de las portadas que se ven al abrir
        QTimer.singleShot(1000, lambda: self.grid.itemDelegate().covers.prepare(
            [game.cover for game in self.games]))
        if not self._reading:
            self._reading = True
            threading.Thread(target=self._read_progress, args=(known, games), daemon=True).start()

    def _read_progress(self, known, games):
        found = None
        try:
            found = achievements.scan(self._schemas, known, games)
        finally:
            self._send(self._progress_read, found)

    def _set_progress(self, found):
        """Progreso de los logros, para la ficha y los filtros."""
        self._reading = False
        if found is None:
            return
        self.progress = {}
        for item in found:
            self.progress.setdefault(item.key, []).append(item)
        self._read_traits()
        self._show(keep_place=True)
        self._fill_details()

    def _read_traits(self):
        self.traits = {id(game): traits(game, [
            p for c in game.copies for p in self.progress.get(c.key, [])]) for game in self.games}
        self.filters.set_library(list(self.traits.values()))

    # --- Lista ---
    def _matches(self, game):
        store, account = self.source
        return not store or any(
            c.store == store and (not account or account in c.owners) for c in game.copies)

    def _show(self, keep_place=False):
        self._end_spin()
        text = library.simplify(self.search.text())
        games = [g for g in self.games if self._matches(g)
                 and self.is_excluded(g) == (self.view == "excluded")]
        if text:  # la búsqueda mira en todos, no solo en los instalados
            games = [g for g in games if text in g.search]
        elif self.view == "installed":
            games = [g for g in games if g.installed]
        elif self.view == "missing":
            games = [g for g in games if not g.installed]
        elif self.view == "favorites":
            games = [g for g in games if self.is_favorite(g)]
        self.filters.show_counts([self.traits[id(g)] for g in games])
        games = [g for g in games if self.filters.matches(self.traits[id(g)])]
        active = self.filters.active
        self.filter_button.setText(f"Filtros ({active})" if active else "Filtros")
        self.unfilter.setVisible(bool(active))
        self._mark_filters()
        self._order(games)
        if text:
            games.sort(key=lambda g: not g.search.startswith(text))
        self.count.setText(f"{len(games)} juego{'' if len(games) == 1 else 's'}")
        self.sort_button.setText(f"Orden: {SORTS[self.sort][0]} {'↑' if self.reversed else '↓'}")
        place = self.grid.verticalScrollBar().value() if keep_place else 0
        self.model.show(games)
        self.grid.setVisible(bool(games))
        self.empty.setVisible(not games)
        self.grid.doItemsLayout()
        self._restore_selection(games, first=bool(text) and not keep_place)
        self.grid.verticalScrollBar().setValue(place)
        if not games:
            self.empty.setText(
                "Buscando tus juegos…" if self._scanning and not self.games
                else "Ningún juego cumple todos los filtros." if active
                else "Ningún juego coincide con la búsqueda." if text
                else "Aún no tienes favoritos. Añádelos desde la ficha de un juego."
                if self.view == "favorites"
                else "No has excluido ningún juego." if self.view == "excluded"
                else "No hay juegos que mostrar con este filtro.")

    def _order(self, games):
        """Ordena la lista. Los juegos sin ese dato quedan al final en los dos sentidos."""
        games.sort(key=lambda g: g.title.lower(), reverse=self.sort == "name" and self.reversed)
        if self.sort == "name":
            return
        value = {"recent": lambda g: g.played or None, "played": lambda g: g.minutes,
                 "achievements": self._completion, "newest": lambda g: g.year or None,
                 "score": lambda g: g.score or None}[self.sort]
        sign = 1 if self.reversed else -1

        def key(game):
            number = value(game)
            return number is None, sign * (number or 0)
        games.sort(key=key)
        if self.sort == "recent":
            games.sort(key=lambda g: (not g.installed, not self.is_favorite(g)))

    def _completion(self, game):
        """Parte de los logros conseguida, con la cuenta que más tenga; None si no se sabe."""
        return max((p.done / p.total for c in game.copies for p in self.progress.get(c.key, [])
                    if p.total), default=None)

    # --- Al azar ---
    def _pick_random(self):
        """Recorre toda la lista y frena hasta parar en un juego. Otra pulsación lo adelanta."""
        if self._route:
            self.spin.setCurrentTime(SPIN)
            return
        count = len(self.model.games)
        if not count:
            self.say("No hay juegos entre los que elegir.")
            return
        start, last = max(0, self.grid.currentIndex().row()), count - 1
        target = random.choice([i for i in range(count) if i != start] or [start])
        # Al extremo más cercano, de ahí al otro y de vuelta: así pasa por todos
        ends = [last, 0] if start > last / 2 else [0, last]
        self._route = [start, *ends, target]
        self._position = start
        self.grid.setAutoScroll(False)
        self.grid.setFocus()
        self.message_bar.hide()
        self.spin.setEndValue(float(sum(
            abs(b - a) for a, b in zip(self._route, self._route[1:]))))
        self.spin.start()

    def _spin_to(self, distance):
        if not self._route:
            return
        for start, end in zip(self._route, self._route[1:]):
            length = abs(end - start)
            if distance <= length:
                break
            distance -= length
        position = start + (distance if end >= start else -distance)
        position = min(max(position, 0), len(self.model.games) - 1)
        # A toda velocidad bastan las miniaturas; al frenar se cargan las portadas
        self.grid.itemDelegate().covers.hurry = abs(position - self._position) > 1
        self._position = position
        self.grid.center_on(position)
        self.grid.setCurrentIndex(self.model.index(round(position)))

    def _end_spin(self):
        """Al terminar, o si se interrumpe: se queda en el juego por el que iba."""
        if not self._route:
            return
        done = self.spin.state() == QVariantAnimation.Stopped
        self._route = []
        self.spin.stop()
        self.grid.itemDelegate().covers.hurry = False
        self.grid.viewport().update()
        self.grid.setAutoScroll(True)
        row = self.grid.currentIndex().row()
        if 0 <= row < len(self.model.games):
            self._pick(self.model.games[row])
            if done:
                self.say(f"Te ha tocado {self.selected.title}.")
                # El aviso quita sitio a la cuadrícula
                QTimer.singleShot(50, lambda: self.grid.scrollTo(self.grid.currentIndex()))

    def _restore_selection(self, games, first):
        """Sigue en el mismo juego aunque la lista se haya rehecho."""
        keys = {copy.key for copy in self.selected.copies} if self.selected else set()
        same = next((i for i, g in enumerate(games) if any(c.key in keys for c in g.copies)), None)
        row = 0 if first or same is None else same
        if games:
            self.grid.setCurrentIndex(self.model.index(row))
        else:
            self._pick(None)

    def _set_view(self, view):
        self.view = view
        self._show_games()
        self.search.clear()
        self._show()

    def _type(self, event):
        self.search.setFocus()
        self.search.event(event)

    def _play_found(self):
        if self.search.text() and self.selected and self.model.games:
            self.play(self.selected)

    def _open_sorts(self):
        self.popup.fill("Orden")

        def choose(key):
            self.reversed = key == self.sort and not self.reversed
            self.sort = key
            self.remember("sort", key)
            self.remember("reversed", self.reversed)
            self.popup.hide()
            self._show()
        for key, (_, name) in SORTS.items():
            current = key == self.sort
            arrow = ("   ↑" if self.reversed else "   ↓") if current else ""
            self.popup.row(name + arrow, current, lambda k=key: choose(k))
        self.popup.text("Pulsa otra vez el elegido para invertirlo.")
        self.popup.open_below(self.sort_button)

    def _fill_sources(self):
        counts = {}
        shown = [g for g in self.games if not self.is_excluded(g)]
        for game in shown:
            for key in {(c.store, owner) for c in game.copies for owner in ("", *c.owners)}:
                counts[key] = counts.get(key, 0) + 1
        rows = [(("", ""), f"Todas ({len(shown)})", "all")]
        for store, name in library.STORES.items():
            if (store, "") not in counts:
                continue
            rows.append(((store, ""), f"{name} ({counts[store, '']})", store))
            owners = [a for a in self.known.of(store) if (store, a.id) in counts]
            for account in owners if len(owners) > 1 else []:
                rows.append(((store, account.id),
                             f"{account.name} ({counts[store, account.id]})", "people"))
        if self.source not in [row[0] for row in rows]:
            self.source = "", ""
        clear(self.sources)
        for source, text, icon in rows:
            button = row_button(text, source == self.source, icon=icon, dot=True)
            button.setAutoExclusive(True)
            button.clicked.connect(lambda _=False, s=source: self._set_source(s))
            self.sources.addWidget(button)

    def _set_source(self, source):
        self.source = source
        self._show_games()
        self._show()

    # --- Cuentas ---
    def _refresh_accounts(self):
        self.known = accounts.load()  # la cuenta puede haber cambiado desde fuera
        self._fill_accounts()

    def _fill_accounts(self):
        clear(self.accounts_box)
        if self.known.all:
            self.accounts_box.addWidget(label("Cuenta en uso", "muted"))
        for store, name in library.STORES.items():
            if self.known.of(store):
                active = self.known.get(self.known.active.get(store))
                photo = QPixmap(accounts.avatar(active)) if active else QPixmap()
                button = HudButton(f"{name}: {active.name if active else 'otra'}", "row", store,
                                   picture=None if photo.isNull() else photo)
                button.clicked.connect(lambda _=False, s=store, b=button: self._open_accounts(s, b))
                self.accounts_box.addWidget(button)
        self.accounts_box.activate()
        self.update()

    def _open_accounts(self, store, button):
        self.popup.fill(f"Cuenta de {library.STORES[store]}")
        for account in self.known.of(store):
            current = self.known.active.get(store) == account.id

            def pick(account=account, current=current):
                self.popup.hide()
                if not current and self._can_switch(account) and self._start(
                        lambda: accounts.switch(account), "No se pudo cambiar de cuenta."):
                    self.say(f"Cambiando a {account.name}…")
                    QTimer.singleShot(6000, self._refresh_accounts)
            self.popup.row(account.name, current, pick)
        self.popup.open_below(button)

    def _can_switch(self, account):
        """Cambiar de cuenta cierra la tienda, y con ella podría cerrarse el juego."""
        if account.store == "steam":
            busy = accounts.steam_game_running()
        else:
            busy = accounts.running_game([c.folder for g in self.games for c in g.copies
                                          if c.store == account.store and c.folder])
        if busy:
            self.say(f"Tienes un juego de {library.STORES[account.store]} abierto. Ciérralo "
                     f"antes de cambiar a la cuenta {account.name}.")
        return not busy

    # --- Preferencias por juego ---
    def is_favorite(self, game):
        return any(copy.key in self.favorites for copy in game.copies)

    def _toggle_favorite(self, game):
        if self.is_favorite(game):
            self.favorites -= {copy.key for copy in game.copies}
        else:
            self.favorites.add(game.copies[0].key)
        self.remember("favorites", sorted(self.favorites))
        self._show(keep_place=True)
        self._fill_details()

    def is_excluded(self, game):
        return any(copy.key in self.excluded for copy in game.copies)

    def _exclude(self, game, excluded=True):
        """Lo quita de la lista, o lo devuelve. No desinstala ni borra nada."""
        keys = {copy.key for copy in game.copies}
        self.excluded = self.excluded | keys if excluded else self.excluded - keys
        self.remember("excluded", sorted(self.excluded))
        self._fill_sources()
        self._show(keep_place=True)
        self._fill_details()
        self.say(f"{game.title} {'excluido' if excluded else 'vuelve a la lista'}.",
                 lambda: self._exclude(game, not excluded))

    def _open_options(self, game, card):
        self.popup.fill(game.title)

        def option(text, action):
            def run():
                self.popup.hide()
                action()
            return text, run
        self.popup.buttons(
            option("Jugar" if game.installed else "Ver en la tienda", lambda: self.play(game)),
            option(self._favorite_text(game), lambda: self._toggle_favorite(game)),
            option(self._exclude_text(game),
                   lambda: self._exclude(game, not self.is_excluded(game))))
        self.popup.open_beside(card)

    def _favorite_text(self, game):
        return "Quitar de favoritos" if self.is_favorite(game) else "Añadir a favoritos"

    def _exclude_text(self, game):
        return "Volver a mostrar" if self.is_excluded(game) else "Excluir de la lista"

    def selection(self, game):
        """(copia, cuenta) con las que se abrirá. La cuenta es None si no se gestiona."""
        copy = next((c for c in game.copies if c.key in self.choices), game.copies[0])
        if game.installed and not copy.installed:  # ya no está instalada
            copy = game.copies[0]
        options = self.known.of(copy.store)
        ids = [account.id for account in options]
        active = self.known.active.get(copy.store)
        for candidate in (self.choices.get(copy.key), self.known.profiles.get(copy.key),
                          active if active in copy.owners or not copy.owners else None,
                          *copy.owners, active):
            if candidate in ids:
                return copy, self.known.get(candidate)
        return copy, None

    def steam_account(self, game):
        """Cuenta de Steam a la que pertenece el juego: si está en varias, con la que se abre."""
        copy, account = self.selection(game)
        if copy.store != "steam" or not account:
            return None
        assigned = self.choices.get(copy.key) or self.known.profiles.get(copy.key)
        return account if account.id in copy.owners or account.id == assigned else None

    def _choose_copy(self, game, copy, account):
        for other in game.copies:
            self.choices.pop(other.key, None)
        self.choices[copy.key] = account.id if account else ""
        self.remember("choices", self.choices)
        self._fill_details()
        self.grid.viewport().update()

    # --- Abrir ---
    def play(self, game):
        """Juega, cambiando antes de cuenta si hace falta; sin instalar, abre su ficha en la tienda."""
        self.known = accounts.load()
        copy, account = self.selection(game)
        managed = copy.installed and account
        if managed and self.known.active.get(copy.store) != account.id \
                and not self._can_switch(account):
            return
        action = (lambda: accounts.launch(copy.store, copy.id, account)) if managed else copy.open
        if self._start(action, f"No se pudo abrir {copy.title}.") and copy.installed:
            self.playing.emit(copy)

    def _start(self, action, problem):
        try:
            action()
        except OSError:
            self.say(problem)
            return False
        return True

    # --- Ficha ---
    def _pick(self, game):
        if self._route:
            return  # la ficha espera a que acabe la elección al azar
        if game is not self.selected:
            self.selected = game
            self._fill_details()
            self.details_area.verticalScrollBar().setValue(0)

    def _fill_details(self):
        clear(self.details)
        game = self.selected
        if not game:
            return
        self.details.addWidget(CoverFrame(self, game))
        self._note(game.title, "heading")
        facts = [f"{hours(game.minutes)} jugadas"] if game.minutes else []
        if game.played:
            facts.append(f"última vez el {datetime.fromtimestamp(game.played):%d/%m/%Y}")
        about = [str(game.year)] if game.year else []
        about += game.developers[:1]
        if game.score:
            about.append(f"nota {game.score:.0f}")
        note = self._note("\n".join(filter(None, (" · ".join(facts), " · ".join(about)))), "facts")
        note.setToolTip(", ".join(spanish(game.genres)))

        chosen, account = self.selection(game)
        play = HudButton("Jugar" if game.installed else "Ver en Steam"
                         if chosen.store == "steam" else "Ver en GOG Galaxy", "play")
        play.clicked.connect(lambda: self.play(game))
        self.details.addWidget(play)
        self._add_progress(chosen, account)
        self._add_copies(game, chosen, account)

        favorite = HudButton(self._favorite_text(game))
        favorite.clicked.connect(lambda: self._toggle_favorite(game))
        self.details.addWidget(favorite)
        holder = QWidget(objectName="plain")
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(7)
        if chosen.installed:
            folder = HudButton("Abrir carpeta")
            folder.clicked.connect(lambda: self._start(
                lambda: os.startfile(chosen.folder), "No se pudo abrir la carpeta."))
            row.addWidget(folder, 1)
        exclude = HudButton("Recuperar" if self.is_excluded(game) else "Excluir")
        exclude.setToolTip(f"{self._exclude_text(game)}. No desinstala el juego.")
        exclude.clicked.connect(lambda: self._exclude(game, not self.is_excluded(game)))
        row.addWidget(exclude, 1)
        self.details.addWidget(holder)

    def _add_copies(self, game, chosen, account):
        """Tiendas y cuentas con las que se puede abrir."""
        self._note("Se abre con:" if game.installed else "Lo tienes en:")
        for copy in game.copies:
            if game.installed and not copy.installed:
                continue
            for option in (self.known.of(copy.store) if copy.installed else []) or [None]:
                text = library.STORES[copy.store] + (f" - {option.name}" if option else "")
                if option and copy.owners.get(option.id):
                    text += f"  ({hours(copy.owners[option.id])})"
                current = copy is chosen and (
                    option is None or option.id == (account and account.id))
                button = row_button(text, current, "option")
                button.clicked.connect(
                    lambda _=False, c=copy, o=option: self._choose_copy(game, c, o))
                self.details.addWidget(button)
        others = [library.STORES[c.store] for c in game.copies if not c.installed]
        if game.installed and others:
            self._note("También lo tienes, sin instalar, en " + ", ".join(dict.fromkeys(others)))

    def _note(self, text, name="muted"):
        note = label(text, name)
        note.setWordWrap(True)
        self.details.addWidget(note)  # antes de mostrarla: suelta sería una ventana
        note.setVisible(bool(text))
        return note

    def _add_progress(self, copy, account):
        found = next((p for p in self.progress.get(copy.key, []) if p.total and (
            not p.account or (account and p.account.id == account.id))), None)
        if not found:
            return
        self.details.addWidget(ProgressRow(found))
        button = HudButton("Ver logros")
        button.clicked.connect(lambda: self._show_achievements(found, copy.galaxy_key))
        self.details.addWidget(button)
