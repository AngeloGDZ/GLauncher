"""Logros de un juego: los que faltan primero, con enlaces a guías."""
import os

from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QHBoxLayout, QListView, QStyle, QStyledItemDelegate, QVBoxLayout,
    QWidget)

import achievements
from hud import FILL_HOVER, LINE, MUTED, ORANGE, STEEL, TEXT, HudButton, chamfer, label


def _count(value):
    return f"{value:,.0f}".replace(",", " ")


def _rarity(percent):
    return f"{percent:.1f} %".replace(".", ",")


class _Model(QAbstractListModel):
    items = ()

    def show(self, items):
        self.beginResetModel()
        self.items = items
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)

    def data(self, index, role=Qt.DisplayRole):
        if role in (Qt.DisplayRole, Qt.AccessibleTextRole):
            return self.items[index.row()].name
        return self.items[index.row()].description if role == Qt.ToolTipRole else None


class _Row(QStyledItemDelegate):
    def sizeHint(self, _option, _index):
        return QSize(100, 62)

    def paint(self, painter, option, index):
        item = index.model().items[index.row()]
        rect = QRectF(option.rect).adjusted(1, 1, -10, -7)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        hover = bool(option.state & (QStyle.State_MouseOver | QStyle.State_Selected))
        body = chamfer(rect, 9)
        painter.fillPath(body, QColor(FILL_HOVER if hover else "#18242e"))
        painter.strokePath(body, QPen(QColor(STEEL if hover else LINE), 1.1))
        painter.fillRect(QRectF(rect.x() + 10, rect.y() + 14, 3, rect.height() - 24),
                         QColor(ORANGE if item.done else "#476270"))
        left = round(rect.x()) + 24
        side = QRect(round(rect.right()) - 130, round(rect.y()), 116, round(rect.height()))
        width = side.left() - left - 10
        font = painter.font()
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(TEXT))
        metrics = painter.fontMetrics()
        painter.drawText(left, round(rect.y()) + 22, metrics.elidedText(item.name, Qt.ElideRight, width))
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor(MUTED))
        painter.drawText(left, round(rect.y()) + 42, painter.fontMetrics().elidedText(
            item.description, Qt.ElideRight, width))
        facts = ["Conseguido"] if item.done else []
        if not item.done and item.target > 1:
            facts.append(f"{_count(min(item.value, item.target))} de {_count(item.target)}")
        if item.rarity:
            facts.append(_rarity(item.rarity))
        painter.drawText(side, Qt.AlignRight | Qt.AlignVCenter, "\n".join(facts))
        painter.restore()


class AchievementsView(QWidget):
    closed = Signal()
    failed = Signal(str)

    def __init__(self, popup):
        super().__init__(objectName="plain")
        self.popup = popup
        self.game = None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 10, 0)
        back = HudButton("Volver a los juegos", "chip", "back")
        back.clicked.connect(self.closed)
        self.title = label("", "heading")
        self.guide = HudButton("Guía del juego", "chip")
        self.guide.clicked.connect(lambda: self._open(None, QRect(
            self.guide.mapToGlobal(self.guide.rect().topLeft()), self.guide.size())))
        row.addWidget(back)
        row.addSpacing(6)
        row.addWidget(self.title, 1)
        row.addWidget(self.guide)
        box.addLayout(row)
        self.model = _Model(self)
        self.list = QListView()
        self.list.setModel(self.model)
        self.list.setItemDelegate(_Row(self))
        self.list.setUniformItemSizes(True)
        self.list.setMouseTracking(True)
        self.list.setFrameShape(QFrame.NoFrame)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.verticalScrollBar().setSingleStep(30)
        self.list.viewport().setAutoFillBackground(False)
        self.list.clicked.connect(self._clicked)
        box.addWidget(self.list, 1)

    def show_game(self, game, galaxy_key=""):
        self.game = game
        items = achievements.details(game, galaxy_key)
        self.title.setText(f"{game.title} · {game.done} de {game.total} logros")
        self.model.show(items)
        self.list.scrollToTop()

    def _clicked(self, index):
        rect = self.list.visualRect(index)
        self._open(self.model.items[index.row()],
                   QRect(self.list.viewport().mapToGlobal(rect.topLeft()), rect.size()))

    def _open(self, item, place):
        self.popup.fill(item.name if item else self.game.title)
        if item and item.description:
            self.popup.text(item.description)
        if item and item.rarity:
            self.popup.text(f"Lo tiene el {_rarity(item.rarity)} de los jugadores.")
        if not item or not item.done:
            links = [("Resumen con IA", achievements.assistant_link(self.game, item)),
                     *achievements.guide_links(self.game, item)]
            self.popup.buttons(*((name, lambda u=url: self._browse(u)) for name, url in links))
        self.popup.open_beside(place)

    def _browse(self, url):
        self.popup.hide()
        try:
            os.startfile(url)
        except OSError:
            self.failed.emit("No se pudo abrir el navegador.")
