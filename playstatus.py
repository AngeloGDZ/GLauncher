"""Responde al celular, por la red de la casa, si se está jugando en este equipo.

Lo usan GLauncher y el proceso mínimo de `waiting.py`, así que solo depende de lo básico de Python.
Se pide con `GET /playing` y el código del vínculo en la cabecera `X-GLauncher-Code`.
"""
import socket
import threading
import time

PORT = 48620
RETRY = 2  # segundos hasta volver a intentarlo si el puerto sigue ocupado
LIMIT = 2  # segundos que se espera a quien pregunta


def address():
    """Dirección de este equipo en la red, o "" si no está conectado."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))  # no envía nada: solo elige la red de salida
            return probe.getsockname()[0]
        except OSError:
            return ""


def answer(request, code, playing):
    """Respuesta HTTP a `request`, el texto de la petición."""
    first, *lines = request.split("\r\n")
    headers = dict(line.lower().split(":", 1) for line in lines if ":" in line)
    if first.split(" ")[:2] != ["GET", "/playing"]:
        status, body = "404 Not Found", "{}"
    elif not code or headers.get("x-glauncher-code", "").strip() != code:
        status, body = "403 Forbidden", "{}"
    else:
        status = "200 OK"
        body = '{"app": "GLauncher", "playing": %s}' % ("true" if playing() else "false")
    return (f"HTTP/1.1 {status}\r\nContent-Type: application/json\r\n"
            f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n{body}").encode()


class PlayStatus:
    """Atiende en su propio hilo hasta `stop`. `playing` se llama desde ese hilo."""

    def __init__(self, code, playing, port=PORT):
        self._code, self._playing, self._port = code, playing, port
        self._stopped = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self._stopped.set()

    def _run(self):
        while not self._stopped.is_set():
            try:
                with socket.create_server(("", self._port)) as server:
                    server.settimeout(.5)
                    self._attend(server)
            except OSError:  # GLauncher y `waiting.py` se turnan el puerto
                self._stopped.wait(RETRY)

    def _attend(self, server):
        while not self._stopped.is_set():
            try:
                client, _ = server.accept()
            except TimeoutError:
                continue
            with client:
                try:
                    client.sendall(answer(self._read(client), self._code, self._playing))
                except OSError:
                    pass  # se fue antes de tiempo

    @staticmethod
    def _read(client):
        data, until = b"", time.monotonic() + LIMIT
        while b"\r\n\r\n" not in data and len(data) < 4096:
            client.settimeout(max(.01, until - time.monotonic()))
            part = client.recv(1024)
            if not part:
                break
            data += part
        return data.decode("latin-1")
