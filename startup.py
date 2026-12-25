"""Inicio con Windows, solo para el usuario actual (clave Run del registro)."""
import sys
import winreg
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "GLauncher"
PYTHON = Path(sys.executable).with_name("pythonw.exe")  # no abre consola
MAIN = Path(__file__).resolve().with_name("main.py")


def register(first):
    """Se apunta la primera vez; después solo corrige la ruta, por si se quitó a propósito.

    Devuelve si quedó hecho.
    """
    command = f'"{PYTHON}" "{MAIN}"'
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                                winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
            try:
                current = winreg.QueryValueEx(key, VALUE)[0]
            except FileNotFoundError:
                current = None
            if current != command and (first or current is not None):
                winreg.SetValueEx(key, VALUE, 0, winreg.REG_SZ, command)
    except OSError:
        return False
    return True
