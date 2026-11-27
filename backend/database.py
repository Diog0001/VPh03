"""Путь к файлу SQLite."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def database_path() -> Path:
    configured = os.getenv("DATABASE_PATH", "").strip()
    if not configured:
        return ROOT / "data" / "crm.db"
    path = Path(configured)
    if not path.is_absolute():
        path = ROOT / path
    return path
