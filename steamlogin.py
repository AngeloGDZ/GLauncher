"""Reinicia Steam con otra cuenta, o en su ventana de inicio de sesión.

Es un proceso aparte porque GLauncher se cierra al abrir un juego y Steam tarda en apagarse:
    pythonw steamlogin.py <usuario de Steam o ""> [juego que abrir después]

No maneja contraseñas: Steam conserva la sesión de cada cuenta y pide lo que le falte.
"""
import ctypes
import os
import re
import shutil
import subprocess
import sys
import time
import winreg
from pathlib import Path

import psutil

import accounts

CLOSING = 40  # segundos para que Steam se cierre; no se fuerza, puede estar guardando
FLAG = re.compile(r'("(?:AutoLogin|MostRecent)"\s+)"[^"]*"', re.IGNORECASE)
NAME = re.compile(r'"AccountName"\s+"([^"]*)"', re.IGNORECASE)


def mark(text, login):
    """loginusers.vdf con `login` como cuenta de entrada; el resto del archivo queda igual."""
    def user(match):
        name = NAME.search(match[0])
        chosen = bool(login and name and name[1].lower() == login.lower())
        return FLAG.sub(lambda flag: f'{flag[1]}"{int(chosen)}"', match[0])
    return accounts.STEAM_USER.sub(user, text)


def _running():
    return accounts.is_running(accounts.LAUNCHERS["steam"])


def close(exe):
    """Cierre limpio. Devuelve si Steam ha terminado."""
    if not _running():
        return True
    subprocess.Popen([str(exe), "-shutdown"])
    limit = time.monotonic() + CLOSING
    while time.monotonic() < limit:
        time.sleep(.5)
        if not _running():
            return True
    return False


def choose(folder, login):
    path = folder / "config" / "loginusers.vdf"
    if path.is_file():
        old = path.read_bytes().decode("utf-8", "surrogateescape")
        new = mark(old, login)
        if new != old:
            shutil.copy2(path, path.with_name("loginusers.vdf.bak"))
            draft = path.with_name("loginusers.vdf.tmp")
            draft.write_bytes(new.encode("utf-8", "surrogateescape"))
            os.replace(draft, path)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, accounts.STEAM_KEY) as key:
        winreg.SetValueEx(key, "AutoLoginUser", 0, winreg.REG_SZ, login)
        if login:
            winreg.SetValueEx(key, "RememberPassword", 0, winreg.REG_DWORD, 1)


def main():
    login, game = (*sys.argv[1:3], "", "")[:2]
    folder = Path(accounts.steam_value("SteamPath") or "")
    exe = folder / "steam.exe"
    try:
        if not exe.is_file():
            raise OSError("No se encontró Steam.")
        if not close(exe):
            raise OSError("Steam no se ha cerrado. Ciérralo y vuelve a intentarlo.")
        choose(folder, login)
        subprocess.Popen([str(exe), *(["-applaunch", game] if game else [])], cwd=folder)
    except (OSError, psutil.Error) as error:
        ctypes.windll.user32.MessageBoxW(None, str(error), "GLauncher", 0x30 | 0x10000)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
