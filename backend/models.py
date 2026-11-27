"""Модели таблиц SQLite для мини-CRM."""

from __future__ import annotations

from dataclasses import dataclass

CLIENT_STATUSES = ("активный", "архив")
DEAL_STATUSES = ("новая", "в работе", "выиграна", "проиграна")

SCHEMA = """
CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'активный',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS deals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    client_id INTEGER,
    amount REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'новая',
    close_date TEXT,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    client_id INTEGER,
    deal_id INTEGER,
    due_date TEXT,
    is_done INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE SET NULL,
    FOREIGN KEY (deal_id) REFERENCES deals(id) ON DELETE SET NULL
);
"""


@dataclass
class Client:
    name: str
    email: str
    phone: str
    company: str
    status: str
    notes: str
    created_at: str
    id: int | None = None


@dataclass
class Deal:
    title: str
    amount: float
    status: str
    notes: str
    created_at: str
    client_id: int | None = None
    close_date: str | None = None
    id: int | None = None


@dataclass
class Task:
    title: str
    description: str
    is_done: bool
    created_at: str
    client_id: int | None = None
    deal_id: int | None = None
    due_date: str | None = None
    id: int | None = None
