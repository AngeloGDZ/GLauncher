"""Nota de cada juego, guardada en %APPDATA%\\GLauncher\\scores.json.

La de Metacritic, que Steam publica en la ficha del juego. Si no tiene, la media de la crítica que
da GOG Galaxy y, en último lugar, el porcentaje de reseñas positivas de Steam.
A Steam solo se le envía el número del juego, o su título si no se conoce.
"""
import json
import threading
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal

import config
from library import simplify

STORE = "https://store.steampowered.com/"
REVIEWS = "https://api.steampowered.com/IStoreBrowseService/GetItems/v1"
TIMEOUT = 10
KEEP = 30 * 24 * 3600  # segundos hasta volver a preguntar
FEWEST = 10  # reseñas mínimas para fiarse del porcentaje


@dataclass(frozen=True)
class Score:
    value: int
    source: str
    url: str = ""

    @property
    def color(self):
        return "#2ecc5f" if self.value >= 75 else "#e0a92e" if self.value >= 50 else "#d9483b"


def _ask(address, **params):
    request = urllib.request.Request(address + "?" + urllib.parse.urlencode(params),
                                     headers={"User-Agent": "GLauncher/1.0"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)


def _steam_id(game):
    """Número del juego en Steam, aunque se tenga en otra tienda; vacío si no está."""
    for copy in game.copies:
        if copy.store == "steam":
            return copy.id
    for copy in game.copies:
        for release in copy.related:
            platform, _, number = release.partition("_")
            if platform == "steam" and number.isdigit():
                return number
    items = _ask(STORE + "api/storesearch/", term=game.title, cc="us", l="en").get("items") or []
    return next((str(item["id"]) for item in items if simplify(item["name"]) == game.search), "")


def _find(game):
    """{"metacritic": [nota, dirección], "steam": [porcentaje, dirección]}, lo que haya."""
    found = {}
    number = _steam_id(game)
    if not number:
        return found
    # Sin datos, Steam responde una lista vacía en vez de un objeto
    data = (_ask(STORE + "api/appdetails", appids=number, filters="metacritic") or {}).get(number) or {}
    critic = (data.get("data") or {}).get("metacritic") or {}
    if critic.get("score"):
        url = str(critic.get("url") or "").partition("?")[0]
        found["metacritic"] = [int(critic["score"]),
                               url if url.startswith("https://www.metacritic.com/") else ""]
        return found
    if game.score:
        return found
    items = _ask(REVIEWS, input_json=json.dumps({
        "ids": [{"appid": int(number)}], "context": {"language": "english", "country_code": "US"},
        "data_request": {"include_reviews": True}}))["response"].get("store_items") or [{}]
    total = (items[0].get("reviews") or {}).get("summary_filtered") or {}
    if total.get("review_count", 0) >= FEWEST:
        found["steam"] = [total["percent_positive"], f"{STORE}app/{number}/#app_reviews_hash"]
    return found


class Scores(QObject):
    """Pregunta en segundo plano y avisa con la clave del juego."""
    ready = Signal(str)

    def __init__(self):
        super().__init__()
        self._path = config.PATH.with_name("scores.json")
        self._asking = set()
        self._lock = threading.Lock()
        try:
            self._known = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._known = {}
        if not isinstance(self._known, dict):
            self._known = {}

    def get(self, game):
        """La nota, o None si no hay o aún no se sabe."""
        saved = self._known.get(game.copies[0].key)
        if saved is None:
            return None
        if saved.get("metacritic"):
            return Score(saved["metacritic"][0], "Metacritic", saved["metacritic"][1])
        if game.score:
            return Score(round(game.score), "Crítica")
        return Score(saved["steam"][0], "Steam", saved["steam"][1]) if saved.get("steam") else None

    def ask(self, game):
        key = game.copies[0].key
        saved = self._known.get(key)
        fresh = saved is not None and time.time() - saved.get("checked", 0) < KEEP
        if not fresh and key not in self._asking:
            self._asking.add(key)
            threading.Thread(target=self._run, args=(key, game), daemon=True).start()

    def _run(self, key, game):
        try:
            found = {**_find(game), "checked": time.time()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            found = self._known.get(key) or {}  # sin conexión: se intentará otra vez
        with self._lock:
            self._known[key] = found
            self._asking.discard(key)
            if found.get("checked"):
                try:
                    self._path.write_text(json.dumps(self._known), encoding="utf-8")
                except OSError:
                    pass
        try:
            self.ready.emit(key)
        except RuntimeError:
            pass  # la aplicación se está cerrando
