"""Lo único que queda en marcha mientras se juega: espera a que acabe el juego y abre GLauncher.

Es un proceso aparte, sin interfaz ni dependencias, para ocupar lo mínimo:
    pythonw -I -S waiting.py <carpeta del juego> <id de Steam o ""> <archivo de turno> <código o "">

Con el código de un celular vinculado, también le responde que se está jugando.
"""
import ctypes
import os
import subprocess
import sys
import time
import winreg
from ctypes import wintypes

INTERVAL = 3
START = 300  # segundos para que el juego llegue a abrirse (cambio de cuenta, actualización…)
GONE = 6  # sin rastro del juego; algunos cierran su launcher antes de abrir la ventana
HIDDEN = 45  # sigue en marcha, pero sin ventana

kernel32 = ctypes.WinDLL("kernel32")
user32 = ctypes.WinDLL("user32")
WindowCallback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.GetCurrentProcess.restype = wintypes.HANDLE
kernel32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.K32EmptyWorkingSet.argtypes = [wintypes.HANDLE]
user32.EnumWindows.argtypes = [WindowCallback, wintypes.LPARAM]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
QUERY_LIMITED = 0x1000
BELOW_NORMAL, NORMAL = 0x4000, 0x20


def _path(pid):
    handle = kernel32.OpenProcess(QUERY_LIMITED, False, pid)
    if not handle:
        return ""
    text, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
    found = kernel32.QueryFullProcessImageNameW(handle, 0, text, ctypes.byref(size))
    kernel32.CloseHandle(handle)
    return text.value if found else ""


def _root(folder):
    return os.path.normcase(os.path.abspath(folder)).rstrip("\\") + "\\"


def _inside(pids, *roots):
    return any(os.path.normcase(_path(pid)).startswith(roots) for pid in pids)


def _with_window():
    pids = set()

    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            pids.add(pid.value)
        return True

    user32.EnumWindows(WindowCallback(visit), 0)
    return pids


def _processes():
    pids, used = (wintypes.DWORD * 4096)(), wintypes.DWORD()
    kernel32.K32EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(used))
    return pids[:used.value // ctypes.sizeof(wintypes.DWORD)]


def open_game(folders):
    """Si hay una ventana de un programa que está en alguna de `folders`."""
    return bool(folders) and _inside(_with_window(), *map(_root, folders))


def _steam_app():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            return str(winreg.QueryValueEx(key, "RunningAppID")[0])
    except OSError:
        return ""


def wait(folder, steam_id, current, opened=lambda: None):
    """Vuelve al acabar el juego. False si otra partida tomó el turno. Avisa cuando se abre."""
    folder = _root(folder)
    started = windowed = False
    last = time.monotonic()  # última vez que se le vio
    while current():
        window = _inside(_with_window(), folder)
        steam = bool(steam_id) and _steam_app() == steam_id
        # Si nunca se le ve una ventana, puede estar fuera de su carpeta: manda lo que diga Steam
        if window or (steam and not windowed):
            if not started:
                opened()
            started, windowed = True, windowed or window
            last = time.monotonic()
        else:
            if not started:
                limit = START
            else:
                limit = HIDDEN if steam or _inside(_processes(), folder) else GONE
            if time.monotonic() - last >= limit:
                return True
        time.sleep(INTERVAL)
    return False


def main():
    folder, steam_id, turn, code = sys.argv[1:5]
    mine = str(os.getpid())
    with open(turn, "w", encoding="utf-8") as file:
        file.write(mine)

    def current():
        try:
            with open(turn, encoding="utf-8") as file:
                return file.read() == mine
        except OSError:
            return True

    process = kernel32.GetCurrentProcess()
    kernel32.SetPriorityClass(process, BELOW_NORMAL)
    here = os.path.dirname(os.path.abspath(__file__))
    playing = []
    if code:
        sys.path.append(here)  # con -I no está
        from playstatus import PlayStatus
        PlayStatus(code, lambda: bool(playing))
    kernel32.K32EmptyWorkingSet(process)
    if wait(folder, steam_id, current, lambda: playing.append(True)):
        launcher = os.path.join(here, "main.py")
        subprocess.Popen([sys.executable, launcher], creationflags=NORMAL,
                         cwd=os.path.dirname(launcher))


if __name__ == "__main__":
    main()
