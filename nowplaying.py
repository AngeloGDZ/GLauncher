"""Línea que se está cantando en YouTube Music, para la placa de la ventana."""
import time
from bisect import bisect_right

from PySide6.QtCore import QObject, QTimer, Signal

from lyrics import LyricsStore
from media import MediaWatcher


class NowPlaying(QObject):
    changed = Signal(str)
    STABLE = 0.8  # al cambiar de canción, título y duración no llegan a la vez

    def __init__(self, parent):
        super().__init__(parent)
        self.media = MediaWatcher()
        self.store = LyricsStore()
        self._track = None
        self._since = 0.0
        self._timer = QTimer(self, interval=150)
        self._timer.timeout.connect(lambda: self.changed.emit(self.line()))

    def set_active(self, active):
        """Solo trabaja mientras la ventana se ve."""
        self.media.set_active(active)
        self._timer.start() if active else self._timer.stop()

    def line(self):
        now = self.media.now
        if now is None or not now.track.known:
            return ""
        if now.track != self._track:
            self._track, self._since = now.track, time.monotonic()
        if time.monotonic() - self._since < self.STABLE:
            return ""
        lyrics, _ = self.store.get(now.track)
        if lyrics and lyrics.synced:
            at = bisect_right(lyrics.synced, now.current_position() + lyrics.offset,
                              key=lambda line: line[0]) - 1
            return lyrics.synced[at][1] if at >= 0 else ""
        return now.track.title if lyrics else ""
