"""Pengelola fitur auto-start ('Jalankan saat Windows Menyala') untuk Widget Raya.

Menggunakan Windows Registry tingkat pengguna (HKEY_CURRENT_USER) sehingga
tidak memerlukan hak Administrator dan muncul di Task Manager -> Startup apps.
"""

from __future__ import annotations

from pathlib import Path
import sys
import winreg

import config

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE_NAME = "WidgetRaya"


def get_pythonw_path() -> Path:
    """Mencari pythonw.exe (tanpa jendela terminal) di .venv atau folder Python aktif."""
    venv_pythonw = config.BASE_DIR / ".venv" / "Scripts" / "pythonw.exe"
    if venv_pythonw.exists():
        return venv_pythonw

    sibling_pythonw = Path(sys.executable).with_name("pythonw.exe")
    if sibling_pythonw.exists():
        return sibling_pythonw

    return Path(sys.executable)


def get_startup_command() -> str:
    """Menyusun perintah peluncuran absolut untuk didaftarkan ke Windows Startup."""
    pythonw = get_pythonw_path().resolve()
    entry_script = (config.BASE_DIR / "main.py").resolve()
    return f'"{pythonw}" "{entry_script}"'


def is_startup_enabled() -> bool:
    """Mengembalikan True jika Widget Raya saat ini terdaftar di Windows Startup."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, STARTUP_VALUE_NAME)
            return bool(value)
    except (FileNotFoundError, OSError):
        return False


def set_startup_enabled(enabled: bool) -> bool:
    """Mengaktifkan atau menonaktifkan auto-start Widget Raya saat Windows menyala."""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY_PATH,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            if enabled:
                winreg.SetValueEx(
                    key,
                    STARTUP_VALUE_NAME,
                    0,
                    winreg.REG_SZ,
                    get_startup_command(),
                )
            else:
                try:
                    winreg.DeleteValue(key, STARTUP_VALUE_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False
