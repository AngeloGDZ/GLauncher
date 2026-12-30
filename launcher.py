"""Ventana de GLauncher: los juegos de todas las bibliotecas, su ficha y las cuentas."""
import os
import random
import secrets
import threading
import time
from datetime import datetime

from PySide6.QtCore import (
    QAbstractListModel, QEasingCurve, QEvent, QModelIndex, QPointF, QRect, QRectF, QSize, Qt,
    QTimer, QVariantAnimation, Signal)
from PySide6.QtGui import (
    QColor, QFont, QGuiApplication, QKeySequence, QPainter, QPen, QPixmap, QShortcut)
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QLineEdit, QListView, QPushButton, QStyle,
    QStyledItemDelegate, QVBoxLayout, QWidget)

import accounts
import achievements
import config
import library
import waiting
from achievementsview import AchievementsView
from covers import AVATAR, Avatars, Covers
from filters import FilterPanel, spanish, traits
from frame import DETAILS, NAME, SIDE, HudWindow
from hud import (
    CYAN, LINE, MUTED, ORANGE, STEEL, STYLE, TEXT, HudButton, Popup, blend, clear, draw_icon, glow,
    label, row_button, rounded, rule, scroll_column)
from nowplaying import NowPlaying
from playstatus import PlayStatus, address
from scores import Scores
from theme import DEFAULT, of as theme_of

COVER = QSize(140, 210)
PAD, NAME_ROW = 7, 32  # borde de la tarjeta y alto del nombre
BOX = QSize(COVER.width() + 2 * PAD, COVER.height() + PAD + NAME_ROW)
CARD = QSize(176, BOX.height() + 15)
BIG_COVER = QSize(186, 279)
VIEWS = {"all": "Todos", "installed": "Instalados", "missing": "No instalados",
         "favorites": "Favoritos", "excluded": "Excluidos"}
# orden -> (nombre en el botón, nombre completo)
SORTS = {"recent": ("Recientes", "Recientes"), "name": ("Nombre", "Nombre"),
         "played": ("Tiempo", "Tiempo de juego"), "achievements": ("Logros", "Logros conseguidos"),
         "newest": ("Año", "Año de salida"), "score": ("Nota", "Nota de la crítica")}
SPIN = 5000  # milisegundos que tarda en elegir un juego al azar
REREAD = 30  # segundos mínimos entre lecturas al volver a la ventana


def hours(minutes):
    return f"{max(1, round(minutes / 60))} h"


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
    GLOW = 8  # sitio para el brillo alrededor de la tarjeta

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
        """Tarjeta ya dibujada: trazar los brillos cada vez sería lento al desplazarse."""
        if (state, ratio) not in self._frames:
            room = self.GLOW
            image = QPixmap(QSize(BOX.width() + 2 * room, BOX.height() + 2 * room) * ratio)
            image.setDevicePixelRatio(ratio)
            image.fill(Qt.transparent)
            painter = QPainter(image)
            painter.setRenderHint(QPainter.Antialiasing)
            box = QRectF(room, room, BOX.width(), BOX.height()).adjusted(.5, .5, -.5, -.5)
            body = rounded(box, 10)
            painter.fillPath(body, QColor("#1f2a39" if state == "normal" else "#2a3546"))
            if state == "selected":
                edge = blend(box.topLeft(), box.topRight(), CYAN, "#a9b6a6", ORANGE)
                glow(painter, body, edge, 1.8, 1.1)
            else:
                painter.strokePath(body, QPen(QColor("#5a6a80" if state == "hover" else "#303d4e"), 1))
            painter.end()
            self._frames[state, ratio] = image
        return self._frames[state, ratio]

    def paint(self, painter, option, index):
        game = index.model().games[index.row()]
        cover = QRect(option.rect.x() + (option.rect.width() - COVER.width()) // 2,
                      option.rect.y() + self.GLOW + PAD, COVER.width(), COVER.height())
        hover = bool(option.state & QStyle.State_MouseOver)
        selected = bool(option.state & QStyle.State_Selected)
        bright = game.installed or hover or selected
        ratio = painter.device().devicePixelRatioF()
        painter.save()
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        painter.drawPixmap(
            cover.x() - PAD - self.GLOW, cover.y() - PAD - self.GLOW,
            self._frame("selected" if selected else "hover" if hover else "normal", ratio))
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
            painter.fillPath(rounded(cover, 7), QColor("#2b384a"))
        if not game.cover:
            painter.setPen(QColor(TEXT))
            painter.drawText(cover.adjusted(8, 34, -8, -34),
                             Qt.AlignCenter | Qt.TextWordWrap, game.title)
        others = len({c.store for c in game.copies}) - 1
        text = library.STORES[self.launcher.selection(game)[0].store] + (
            f"  +{others}" if others else "")
        self._badge(painter, cover.left() + 5, cover.bottom() - 25, text)
        account = self.launcher.steam_account(game)
        if account:
            self.avatars.draw(painter, cover.right() - AVATAR - 4, cover.bottom() - AVATAR - 3,
                              account)
        if self.launcher.is_favorite(game):
            self._badge(painter, cover.left() + 5, cover.top() + 5, "★", ORANGE)
        painter.setPen(QColor("#6cc7dc" if selected else TEXT if bright else MUTED))
        line = QRect(cover.x(), cover.bottom() + 1, cover.width(), NAME_ROW)
        painter.drawText(line, Qt.AlignCenter,
                         painter.fontMetrics().elidedText(game.title, Qt.ElideRight, line.width()))
        painter.restore()

    @staticmethod
    def _badge(painter, x, y, text, color="#ffffff"):
        rect = QRect(x, y, painter.fontMetrics().horizontalAdvance(text) + 11, 19)
        painter.setPen(QPen(QColor(255, 255, 255, 36), 1))
        painter.setBrush(QColor(24, 29, 38, 225))
        painter.drawRoundedRect(rect, 4, 4)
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
        body = rounded(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6)
        painter.fillPath(body, QColor("#1c2736"))
        painter.strokePath(body, QPen(QColor(ORANGE if self.field.hasFocus() else LINE), 1.1))
        draw_icon(painter, "search", QRectF(8, 7, 13, 13), STEEL)
        draw_icon(painter, "target", QRectF(self.target.x() + 5, 5, 16, 16), STEEL)


class ScoreBadge(QPushButton):
    """Medidor circular con la nota. Al pulsarlo se abre la página de donde sale."""

    def __init__(self, parent, failed):
        super().__init__(parent)
        self.setFixedSize(84, 99)
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_Hover)
        self.score = None
        self.failed = failed
        self.clicked.connect(self._open)
        self.hide()

    def show_score(self, score):
        self.score = score
        self.setVisible(score is not None)
        if score:
            origin = {"Crítica": "media de la crítica, según GOG Galaxy",
                      "Steam": "reseñas positivas en Steam"}.get(score.source, score.source)
            self.setToolTip(f"{score.value} de 100: {origin}")
            self.setAccessibleName(f"Nota {self.toolTip()}")
            self.setCursor(Qt.PointingHandCursor if score.url else Qt.ArrowCursor)
            self.update()

    def _open(self):
        if self.score and self.score.url:
            try:
                os.startfile(self.score.url)
            except OSError:
                self.failed("No se pudo abrir el navegador.")

    def paintEvent(self, _):
        if not self.score:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor(self.score.color)
        if self.underMouse() and self.score.url:
            color = color.lighter(120)

        def write(box, text, size, weight, ink):
            font = QFont(self.font())
            font.setPixelSize(size)
            font.setWeight(weight)
            painter.setFont(font)
            painter.setPen(QColor(ink))
            painter.drawText(box, Qt.AlignCenter, text)

        circle = QRectF(2, 1, 80, 80)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(38, 44, 52, 232))
        painter.drawEllipse(circle)
        ring = circle.adjusted(6, 6, -6, -6)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 28), 4.5))
        painter.drawEllipse(ring)
        painter.setPen(QPen(color, 4.5, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(ring, 90 * 16, round(-360 * 16 * self.score.value / 100))
        write(QRectF(2, 16, 80, 32), str(self.score.value), 29, QFont.Bold, color)
        write(QRectF(2, 46, 80, 15), f"{self.score.value} / 100", 11, QFont.Normal, "#c3c9d1")
        pill = QRectF(4, 80, 76, 18)
        painter.fillPath(rounded(pill, 9), QColor(52, 58, 67, 245))
        label = {"Metacritic": "METASCORE"}.get(self.score.source, self.score.source.upper())
        write(pill, label, 10, QFont.DemiBold, "#ffffff")


class CoverFrame(QWidget):
    """Portada grande de la ficha."""

    def __init__(self, launcher, game):
        super().__init__()
        self.launcher, self.game = launcher, game
        self.setFixedHeight(BIG_COVER.height() + 6)
        self.badge = ScoreBadge(self, launcher.say)

    def resizeEvent(self, _):
        self.badge.move(self.width() - self.badge.width(), 0)

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        cover = QRect((self.width() - BIG_COVER.width()) // 2, 1, BIG_COVER.width(),
                      BIG_COVER.height())
        image = self.launcher.big_covers.get(self.game.cover, self.devicePixelRatioF()) \
            if self.game.cover else None
        if image:
            painter.drawPixmap(cover, image)
        else:
            painter.fillPath(rounded(cover, 10), QColor(255, 255, 255, 20))
            painter.setPen(QColor(TEXT))
            painter.drawText(cover.adjusted(12, 0, -12, 0), Qt.AlignCenter | Qt.TextWordWrap,
                             self.game.title)


class ProgressRow(QWidget):
    """Logros conseguidos, con una estrella que se enciende al completarlos."""

    def __init__(self, progress, theme):
        super().__init__()
        self.progress, self.theme = progress, theme
        self.text = f"{progress.done} de {progress.total} logros - {progress.percent} %"
        self.setAccessibleName(self.text)
        self.setFixedHeight(34)

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        bar = QRectF(1, 22, self.width() - 41, 6)
        painter.fillPath(rounded(bar, 3), QColor(255, 255, 255, 26))
        accent = QColor(self.theme.accent)
        if self.progress.done:
            inner = QRectF(bar)
            inner.setWidth(max(6, bar.width() * self.progress.done / self.progress.total))
            light = QColor.fromHsvF((accent.hueF() + .04) % 1, accent.saturationF() * .65, 1)
            painter.fillPath(rounded(inner, 3), blend(bar.topLeft(), bar.topRight(), accent, light))
        painter.setPen(QColor("#b9c3cf"))
        painter.drawText(QRectF(0, 0, bar.width(), 19), Qt.AlignLeft | Qt.AlignVCenter, self.text)
        complete = not self.progress.missing
        box = QRectF(self.width() - 29.5, 2.5, 28, 28)
        painter.fillPath(rounded(box, 6), QColor(255, 255, 255, 17))
        painter.strokePath(rounded(box, 6), QPen(accent if complete else QColor(255, 255, 255, 30), 1))
        draw_icon(painter, "favorites" if complete else "star", box.adjusted(7, 7, -7, -7),
                  accent if complete else QColor("#c3ccd8"))


class DetailsPanel(QWidget):
    """Fondo de la ficha, que pasa poco a poco a los colores de cada juego."""

    def __init__(self):
        super().__init__()
        self.setFixedWidth(DETAILS)
        self.theme = DEFAULT
        self._shown = self._before = (QColor(DEFAULT.top), QColor(DEFAULT.bottom))
        self._fade = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=300)
        self._fade.valueChanged.connect(self._step)

    def set_theme(self, theme):
        if theme != self.theme:
            self.theme, self._before = theme, self._shown
            self._fade.stop()
            self._fade.start()

    def _step(self, part):
        self._shown = tuple(QColor.fromRgbF(*(
            a + (b - a) * part for a, b in zip(old.getRgbF(), QColor(new).getRgbF())))
            for old, new in zip(self._before, (self.theme.top, self.theme.bottom)))
        self.update()

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.fillRect(self.rect(), blend(
            QPointF(0, 0), QPointF(self.width() / 2, self.height()), *self._shown))
        painter.fillRect(0, 0, 1, self.height(), QColor(255, 255, 255, 26))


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
        self.view = "installed"
        self.chosen = set()  # bibliotecas del filtro: (tienda, cuenta o ""); vacío son todas
        self.clients = set()  # tiendas con su programa instalado
        self.sign_ins = {}  # tienda donde se puede iniciar sesión -> su programa
        self.reversed = bool(preferences["reversed"])
        self.selected = None
        self._route = []  # puntos por los que pasa la elección al azar; vacía si no hay
        self.spin = QVariantAnimation(self, startValue=0.0, duration=SPIN,
                                      easingCurve=QEasingCurve.OutQuart)
        self.spin.valueChanged.connect(self._spin_to)
        self.spin.finished.connect(self._end_spin)
        self.scores = Scores()
        self.scores.ready.connect(self._show_score)
        self._score_timer = QTimer(self, singleShot=True, interval=350)  # no al pasar de largo
        self._score_timer.timeout.connect(
            lambda: self.selected and self.scores.ask(self.selected))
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
        self._status = None  # lo que le responde al celular, si hay uno vinculado
        self._start_status()

    # --- Construcción ---
    def _sidebar(self):
        side = QWidget(objectName="plain")
        side.setFixedWidth(SIDE)
        box = QVBoxLayout(side)
        box.setContentsMargins(11, 20, 0, 9)
        box.setSpacing(4)
        box.addWidget(label("JUEGOS", "caption"))
        views = QWidget(objectName="plain")
        column = QVBoxLayout(views)
        column.setContentsMargins(0, 0, 11, 8)
        column.setSpacing(0)
        self.view_buttons = {}
        for key, name in VIEWS.items():
            button = row_button(name, key == self.view, "view", icon=key)
            button.setAutoExclusive(True)
            button.ruled = key != list(VIEWS)[-1]
            button.clicked.connect(lambda _=False, k=key: self._set_view(k))
            self.view_buttons[key] = button
            column.addWidget(button)
        box.addWidget(views)
        box.addWidget(label("BIBLIOTECAS", "caption"))
        area, self.sources = scroll_column(11)
        self.sources.setSpacing(0)
        area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        box.addWidget(area, 1)
        self.accounts_holder = QWidget(objectName="plain")
        self.accounts_box = QVBoxLayout(self.accounts_holder)
        self.accounts_box.setContentsMargins(0, 8, 11, 0)
        self.accounts_box.setSpacing(5)
        box.addWidget(rule())
        box.addWidget(self.accounts_holder)
        return side

    def _main(self):
        page = QWidget(objectName="plain")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(18, 13, 9, 0)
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
        self.random_button = HudButton("Al azar", "chip", "random")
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
        row.setContentsMargins(4, 0, 10, 8)
        row.addWidget(self.message, 1)
        row.addWidget(self.undo)
        self.message_bar.hide()
        outer.addWidget(self.message_bar)
        return page

    def _details(self):
        side = self.details_panel = DetailsPanel()
        box = QVBoxLayout(side)
        box.setContentsMargins(17, 12, 3, 10)
        self.details_area, self.details = scroll_column(8)
        self.details.setSpacing(6)
        box.addWidget(self.details_area)
        self.big_covers = Covers(BIG_COVER, 10)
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
        self.clients = library.ready_clients()
        self.sign_ins = library.sign_in_clients()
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
        return not self.chosen or any(self._in_chosen(copy) for copy in game.copies)

    def _in_chosen(self, copy):
        return any((copy.store, owner) in self.chosen for owner in ("", *copy.owners))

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
        rows = [(("", ""), "Todas", "all", len(shown))]
        for store, name in library.STORES.items():
            if (store, "") not in counts:
                continue
            rows.append(((store, ""), name, store, counts[store, ""]))
            owners = [a for a in self.known.of(store) if (store, a.id) in counts]
            for account in owners if len(owners) > 1 else []:
                rows.append(((store, account.id), account.name, "people",
                             counts[store, account.id]))
        self.chosen &= {row[0] for row in rows}
        clear(self.sources)
        self.source_buttons = {}
        for source, text, icon, count in rows:
            button = row_button(text, False, "source", icon=icon, badge=str(count))
            button.ruled = source != rows[-1][0]
            button.setToolTip(f"{text}\nClic derecho: sumarla a las elegidas o quitarla")
            button.clicked.connect(lambda _=False, s=source: self._choose_source(s))
            button.setContextMenuPolicy(Qt.CustomContextMenu)
            button.customContextMenuRequested.connect(lambda _, s=source: self._toggle_source(s))
            self.source_buttons[source] = button
            self.sources.addWidget(button)
        self._mark_sources()

    def _mark_sources(self):
        for source, button in self.source_buttons.items():
            button.setChecked(source in self.chosen if source[0] else not self.chosen)

    def _choose_source(self, source):
        """Clic izquierdo: solo esa biblioteca."""
        self.chosen.clear()
        self._toggle_source(source)

    def _toggle_source(self, source):
        """Clic derecho: pone o quita una biblioteca del filtro. "Todas" lo vacía."""
        store, account = source
        if not store:
            self.chosen.clear()
        elif source in self.chosen:
            self.chosen.remove(source)
        else:  # una cuenta sustituye a su tienda entera, y al revés
            self.chosen = {s for s in self.chosen if s[0] != store or (account and s[1])}
            self.chosen.add(source)
        self._mark_sources()
        self._show_games()
        self._show()

    # --- Cuentas ---
    def _refresh_accounts(self):
        before = {account.id for account in self.known.all}
        self.known = accounts.load()  # la cuenta puede haber cambiado desde fuera
        self._fill_accounts()
        if before != {account.id for account in self.known.all}:
            self.reload()  # una cuenta nueva trae sus juegos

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
        add = HudButton("Añadir cuenta", "row", "add")
        add.setToolTip("Iniciar sesión en Steam o en otra tienda")
        add.clicked.connect(lambda: self._open_sign_in(add, self.sign_ins))
        self.accounts_box.addWidget(add)
        phone = self.phone_button = HudButton(self._phone_text(), "row", "phone")
        phone.setToolTip("Para que GB Personal cambie las notificaciones del reloj mientras juegas")
        phone.clicked.connect(self._open_phone)
        self.accounts_box.addWidget(phone)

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
        if store in self.sign_ins:
            self.popup.buttons(("Añadir otra cuenta", lambda: self._open_sign_in(button, [store])))
        self.popup.open_below(button)

    def _open_sign_in(self, button, stores):
        """Tiendas donde iniciar sesión. La contraseña se escribe en el programa de cada una."""
        self.popup.fill("Iniciar sesión")
        if not stores:
            self.popup.text("No hay ninguna tienda instalada. Instala Steam u otra y pulsa F5.")
        for store in stores:
            def pick(store=store):
                self.popup.hide()
                self._sign_in(store)
            self.popup.buttons((f"Iniciar sesión en {library.STORES[store]}", pick))
        if "steam" in stores:
            self.popup.text("Steam se cerrará y volverá a abrirse para que entres con otra cuenta. "
                            "Marca «Recordarme» para poder cambiar entre ellas desde aquí.")
        if set(stores) - {"steam"}:
            self.popup.text("Las demás tiendas abren su programa: si ya hay una sesión, ciérrala "
                            "en él para entrar con otra.")
        self.popup.open_below(button)

    def _sign_in(self, store):
        name = library.STORES[store]
        if store == "steam":
            if self._can_close(store, "iniciar sesión con otra cuenta") and self._start(
                    accounts.sign_in_steam, "No se pudo abrir Steam."):
                self.say("Abriendo Steam. Inicia sesión en su ventana y vuelve aquí.")
        elif store == "epic" and accounts.EXE.is_file() and accounts.MANAGER.is_file():
            self._start(lambda: os.startfile(accounts.MANAGER), "No se pudo abrir AccountSwitcher.")
        elif self._start(lambda: library.open_client(store, self.sign_ins[store]),
                         f"No se pudo abrir {name}."):
            self.say(f"Inicia sesión en la ventana de {name}.")

    # --- Celular ---
    def _phone_text(self):
        return "Celular vinculado" if self.preferences["phone_code"] else "Vincular celular"

    def _open_phone(self):
        """Datos que se escriben en GB Personal. El código se crea la primera vez."""
        if not self.preferences["phone_code"]:
            self._set_phone_code(f"{secrets.randbelow(10 ** 6):06}")
        place = address()
        self.popup.fill("Vincular celular")
        if place:
            self.popup.text("En GB Personal: Ajustes > Notificaciones > Mientras juegas > "
                            "Vincular un equipo.")
            self.popup.text(f"Dirección: {place}", "heading")
            self.popup.text(f"Código: {self.preferences['phone_code']}", "heading")
            self.popup.text("El celular tiene que estar en la misma red. Si Windows pregunta, "
                            "permite el acceso en redes privadas.")
        else:
            self.popup.text("Este equipo no está conectado a ninguna red.")

        def unlink():
            self.popup.hide()
            self._set_phone_code("")
            self.say("Celular desvinculado. Quita también este equipo en GB Personal.")
        self.popup.buttons(("Desvincular", unlink))
        self.popup.open_below(self.phone_button)

    def _set_phone_code(self, code):
        self.remember("phone_code", code)
        self._start_status()
        self.phone_button.setText(self._phone_text())

    def _start_status(self):
        self.stop_status()
        if self.preferences["phone_code"]:
            self._status = PlayStatus(self.preferences["phone_code"], self._is_playing)

    def stop_status(self):
        if self._status:
            self._status.stop()
            self._status = None

    def _is_playing(self):
        """Los juegos abiertos fuera de GLauncher. Se llama desde otro hilo."""
        return waiting.open_game([copy.folder for game in self.games if not self.is_excluded(game)
                                  for copy in game.copies if copy.folder])

    def _can_switch(self, account):
        return self._can_close(account.store, f"cambiar a la cuenta {account.name}")

    def _can_close(self, store, purpose):
        """Cambiar de cuenta cierra la tienda, y con ella podría cerrarse el juego."""
        if store == "steam":
            busy = accounts.steam_game_running()
        else:
            busy = accounts.running_game([c.folder for g in self.games for c in g.copies
                                          if c.store == store and c.folder])
        if busy:
            self.say(f"Tienes un juego de {library.STORES[store]} abierto. Ciérralo "
                     f"antes de {purpose}.")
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
            option("Jugar" if game.installed else "Descargar", lambda: self.play(game)),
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
        copy = min(game.copies, key=lambda c: (
            not c.installed, not c.downloading, c.key not in self.choices,
            not self._in_chosen(c), c.store not in self.clients))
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
        """Juega, cambiando antes de cuenta si hace falta. Sin instalar, lo descarga."""
        self.known = accounts.load()
        copy, account = self.selection(game)
        if not copy.installed:
            self._download(copy, account)
            return
        if account and self.known.active.get(copy.store) != account.id \
                and not self._can_switch(account):
            return
        action = (lambda: accounts.launch(copy.store, copy.id, account)) if account else copy.open
        if self._start(action, f"No se pudo abrir {copy.title}."):
            self.playing.emit(copy)

    def _download(self, copy, account):
        """Abre la instalación en su tienda, con una cuenta que tenga el juego."""
        client = library.CLIENTS[copy.store][0]
        if copy.store not in self.clients:
            self.say(f"Para descargar {copy.title} hace falta {client}, que no está instalado.")
            return
        launch = copy.install
        if account and account.id in copy.owners and not copy.downloading \
                and self.known.active.get(copy.store) != account.id:
            if not self._can_switch(account):
                return
            # Steam ofrece instalarlo cuando se le pide abrir un juego que no está
            def launch():
                accounts.launch(copy.store, copy.id, account)
        if self._start(launch, f"No se pudo abrir {client}.") and not copy.downloading:
            self.say({"ea": f"Busca {copy.title} en la biblioteca de EA app para descargarlo.",
                      "amazon": "Confirma la descarga en Amazon Games. Si estaba cerrado, vuelve a "
                                "pulsar Descargar cuando termine de abrirse."}.get(
                copy.store, f"Confirma la descarga de {copy.title} en {client}."))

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
        theme = theme_of(game.cover)
        self.details_panel.set_theme(theme)
        self.cover_frame = CoverFrame(self, game)
        self.cover_frame.badge.show_score(self.scores.get(game))
        self.details.addWidget(self.cover_frame)
        self._score_timer.start()
        self._note(game.title, "heading")
        facts = [f"{hours(game.minutes)} jugadas"] if game.minutes else []
        if game.played:
            facts.append(f"última vez el {datetime.fromtimestamp(game.played):%d/%m/%Y}")
        about = [str(game.year)] if game.year else []
        about += game.developers[:1]
        note = self._note("\n".join(filter(None, (" - ".join(facts), " - ".join(about)))), "facts")
        note.setToolTip(", ".join(spanish(game.genres)))

        chosen, account = self.selection(game)
        play = HudButton("Jugar" if game.installed else "Ver descarga" if chosen.downloading
                         else "Descargar", "play", "play" if game.installed else "installed",
                         theme=theme)
        play.clicked.connect(lambda: self.play(game))
        self.details.addWidget(play)
        if not chosen.installed and chosen.store not in self.clients:
            name, page, _ = library.CLIENTS[chosen.store]
            play.setEnabled(False)
            self._note(f"Para descargarlo hace falta {name}, que no está instalado.")
            get = HudButton(f"Conseguir {name}")
            get.setToolTip(page)
            get.clicked.connect(lambda: self._start(
                lambda: os.startfile(page), "No se pudo abrir la página."))
            self.details.addWidget(get)
        self._add_progress(chosen, account, theme)
        self._add_copies(game, chosen, account, theme)
        self.details.addSpacing(2)
        self.details.addWidget(rule())
        self.details.addSpacing(2)

        favorite = HudButton(self._favorite_text(game),
                             icon="favorites" if self.is_favorite(game) else "star")
        favorite.clicked.connect(lambda: self._toggle_favorite(game))
        self.details.addWidget(favorite)
        holder = QWidget(objectName="plain")
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(7)
        if chosen.installed:
            folder = HudButton("Abrir carpeta", icon="folder")
            folder.clicked.connect(lambda: self._start(
                lambda: os.startfile(chosen.folder), "No se pudo abrir la carpeta."))
            row.addWidget(folder, 6)
        exclude = HudButton("Recuperar" if self.is_excluded(game) else "Excluir", icon="shield")
        exclude.setToolTip(f"{self._exclude_text(game)}. No desinstala el juego.")
        exclude.clicked.connect(lambda: self._exclude(game, not self.is_excluded(game)))
        row.addWidget(exclude, 5)
        self.details.addWidget(holder)

    def _show_score(self, key):
        if self.selected and self.selected.copies[0].key == key:
            self.cover_frame.badge.show_score(self.scores.get(self.selected))

    def _add_copies(self, game, chosen, account, theme):
        """Tiendas y cuentas con las que se puede abrir."""
        self._note("CUENTAS DISPONIBLES" if game.installed else "LO TIENES EN", "caption")
        for copy in game.copies:
            if game.installed and not copy.installed:
                continue
            options = [a for a in self.known.of(copy.store) if copy.installed or a.id in copy.owners]
            for option in options or [None]:
                text = library.STORES[copy.store] + (f" · {option.name}" if option else "")
                if option and copy.owners.get(option.id):
                    text += f" ({hours(copy.owners[option.id])})"
                current = copy is chosen and (
                    option is None or option.id == (account and account.id))
                photo = QPixmap(accounts.avatar(option)) if option and current else QPixmap()
                button = row_button(text, current, "option", icon=copy.store, theme=theme,
                                    picture=None if photo.isNull() else photo)
                button.clicked.connect(
                    lambda _=False, c=copy, o=option: self._choose_copy(game, c, o))
                self.details.addWidget(button)
        if chosen.store in self.sign_ins:
            add = HudButton("Añadir cuenta", "option", "add")
            add.choose(False)
            add.setToolTip(f"Iniciar sesión en {library.STORES[chosen.store]}")
            add.clicked.connect(lambda: self._open_sign_in(add, [chosen.store]))
            self.details.addWidget(add)
        others = [library.STORES[c.store] for c in game.copies if not c.installed]
        if game.installed and others:
            self._note("También lo tienes, sin instalar, en " + ", ".join(dict.fromkeys(others)))

    def _note(self, text, name="muted"):
        note = label(text, name)
        note.setWordWrap(True)
        self.details.addWidget(note)  # antes de mostrarla: suelta sería una ventana
        note.setVisible(bool(text))
        return note

    def _add_progress(self, copy, account, theme):
        found = next((p for p in self.progress.get(copy.key, []) if p.total and (
            not p.account or (account and p.account.id == account.id))), None)
        if not found:
            return
        self.details.addWidget(ProgressRow(found, theme))
        button = HudButton("Ver logros")
        button.clicked.connect(lambda: self._show_achievements(found, copy.galaxy_key))
        self.details.addWidget(button)
