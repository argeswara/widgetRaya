"""Modul pembantu untuk membaca dan menulis file JSON di folder data/.

Modul ini akan dipakai oleh widget-widget di tahap berikutnya
(misalnya To-do, Kelompok Aplikasi, dan pengaturan lainnya).
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import config


def ensure_data_dir() -> Path:
    """Memastikan folder data/ sudah tersedia; buat otomatis jika belum ada."""
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return config.DATA_DIR


def get_data_path(filename: str) -> Path:
    """Mengembalikan path lengkap file JSON di dalam folder data/.

    Contoh:
        get_data_path("todos")      -> <project>/data/todos.json
        get_data_path("todos.json") -> <project>/data/todos.json
    """
    safe_name = Path(filename).name
    if not safe_name.lower().endswith(".json"):
        safe_name = f"{safe_name}.json"
    return config.DATA_DIR / safe_name


def load_json(filename: str, default: Any = None) -> Any:
    """Membaca data dari file JSON di folder data/.

    Jika file belum ada atau isinya rusak/kosong, fungsi ini mengembalikan
    nilai `default` (atau dict kosong `{}` jika `default` tidak diisi).
    """
    fallback = {} if default is None else copy.deepcopy(default)
    file_path = get_data_path(filename)

    if not file_path.exists():
        return fallback

    try:
        with file_path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return fallback


def save_json(filename: str, data: Any) -> Path:
    """Menyimpan data Python (dict/list) ke file JSON di folder data/.

    Penulisan dilakukan lewat file sementara lalu di-replace agar file JSON
    tidak mudah rusak jika aplikasi mendadak tertutup.
    """
    ensure_data_dir()
    file_path = get_data_path(filename)
    temp_path = file_path.with_suffix(".json.tmp")

    with temp_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)

    temp_path.replace(file_path)
    return file_path
