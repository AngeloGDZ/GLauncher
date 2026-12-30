"""Preferencias guardadas en %APPDATA%\\GLauncher\\config.json."""
import copy
import json
import os
from pathlib import Path

PATH = Path(os.environ["APPDATA"]) / "GLauncher" / "config.json"
OLD = Path(os.environ["APPDATA"]) / "GameHub" / "config.json"  # cuando era parte de Game Hub
DEFAULTS = {
    "favorites": [],  # juegos favoritos, por tienda e identificador: "steam_730"
    "excluded": [],  # juegos que no se quieren ver
    "choices": {},  # con qué cuenta abrir un juego, si no es la habitual
    "sort": "recent",
    "reversed": False,  # orden al revés
    "place": None,  # [x, y, ancho, alto] de la ventana
    "maximized": False,
    "phone_code": "",  # código del celular vinculado; vacío si no hay
    "startup_added": False,  # si ya se apuntó una vez al inicio de Windows
}


def _read(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load():
    data = _read(PATH if PATH.is_file() else OLD)
    return {key: data.get(key, copy.deepcopy(value)) for key, value in DEFAULTS.items()}


def save(data):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
