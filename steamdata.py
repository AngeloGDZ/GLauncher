"""Archivos binarios de Steam."""
import struct

# appcache\appinfo: datos de cada juego. Cabecera, índice, nombres de las claves y contenido
APPINFO = 0x0756442A
HEADER, ENTRY = struct.Struct("<11I"), struct.Struct("<3I68x")  # app, posición y tamaño
CHECKSUM = 20  # bytes antes del contenido de cada juego
# appcache\packageinfo.vdf: licencias
PACKAGES = 0x06565528
PACKAGE = struct.Struct("<I32x")
FREE_LICENSE = 12  # se consigue gratis cuando se quiera
FREE_GENRE = "37"


def _parse(data, position=0, names=None):
    """(contenido, dónde acaba). Con `names`, las claves son números de esa lista."""

    def text():
        nonlocal position
        end = data.index(0, position)
        value = data[position:end].decode("utf-8", "replace")
        position = end + 1
        return value

    def number(kind, size):
        nonlocal position
        value, = struct.unpack_from(kind, data, position)
        position += size
        return value

    def node():
        nonlocal position
        result = {}
        while position < len(data):
            kind = data[position]
            position += 1
            if kind == 8:
                break
            key = (text() if names is None else names[number("<I", 4)]).lower()
            if kind == 0:
                result[key] = node()
            elif kind == 1:
                result[key] = text()
            elif kind in (2, 4, 6):
                result[key] = number("<i", 4)
            elif kind == 3:
                result[key] = number("<f", 4)
            elif kind in (7, 10):
                result[key] = number("<Q", 8)
            else:
                raise ValueError(f"tipo desconocido: {kind}")
        return result

    return node(), position


def parse_binary(data):
    """Formato binario de Valve. Las claves quedan en minúsculas."""
    return _parse(data)[0]


def _apps(data):
    """Datos de los juegos de un archivo de appinfo."""
    magic, _, _, _, count, index, _, text, *_ = HEADER.unpack_from(data)
    if magic != APPINFO:
        return
    start = HEADER.size + index  # puede llevar relleno al final del índice
    names = data[start:start + text].decode("utf-8", "replace").split("\0")
    start += text
    for app, position, _ in ENTRY.iter_unpack(data[HEADER.size:HEADER.size + count * ENTRY.size]):
        info = _parse(data, start + position + CHECKSUM, names)[0]
        yield str(app), info.get("appinfo", info)


def _free_licenses(path):
    """Juegos con alguna licencia gratuita."""
    found = set()
    try:
        data = path.read_bytes()
        if struct.unpack_from("<I", data)[0] != PACKAGES:
            return found
        position = 8
        while position + PACKAGE.size < len(data):
            info, position = _parse(data, position + PACKAGE.size)
            info = next(iter(info.values()), {}) if "billingtype" not in info else info
            if info.get("billingtype") == FREE_LICENSE:
                found.update(map(str, info.get("appids", {}).values()))
    except (OSError, ValueError, AttributeError, struct.error):
        pass  # sirve lo leído hasta aquí
    return found


def free_apps(steam):
    """Identificadores de los juegos gratuitos.

    Los que Steam ofrece gratis, y los ya retirados que lo eran: tienen ese género y esa licencia.
    """
    licensed = _free_licenses(steam / "appcache" / "packageinfo.vdf")
    found = set()
    for path in (steam / "appcache" / "appinfo").glob("appinfo_*.vdf"):
        try:
            for app, info in _apps(path.read_bytes()):
                genres = map(str, (info.get("common", {}).get("genres") or {}).values())
                if str(info.get("extended", {}).get("isfreeapp")) == "1" or (
                        app in licensed and FREE_GENRE in genres):
                    found.add(app)
        except (OSError, ValueError, IndexError, AttributeError, struct.error):
            continue  # a medio escribir o de otra versión de Steam
    return found
