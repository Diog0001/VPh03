"""CRUD-операции мини-CRM поверх sqlite3."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from backend.models import SCHEMA


def now_text() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def like_pattern(value: str) -> str:
    escaped = (
        value.strip()
        .lower()
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    return f"%{escaped}%"


class CRMDatabase:
    def __init__(self, path: Path):
        self.path = Path(path)

    @contextmanager
    def _session(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.create_function(
            "ulower",
            1,
            lambda value: value.lower() if isinstance(value, str) else "",
        )
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def init(self) -> None:
        with self._session() as connection:
            connection.executescript(SCHEMA)

    def _one(self, connection: sqlite3.Connection, query: str, params: tuple) -> dict | None:
        row = connection.execute(query, params).fetchone()
        return dict(row) if row else None

    def _require_client(self, connection: sqlite3.Connection, client_id: int | None) -> None:
        if client_id is None:
            return
        found = connection.execute(
            "SELECT id FROM clients WHERE id = ?",
            (client_id,),
        ).fetchone()
        if found is None:
            raise ValueError("Клиент не найден")

    def _require_deal(self, connection: sqlite3.Connection, deal_id: int | None) -> None:
        if deal_id is None:
            return
        found = connection.execute(
            "SELECT id FROM deals WHERE id = ?",
            (deal_id,),
        ).fetchone()
        if found is None:
            raise ValueError("Сделка не найдена")

    def create_client(self, data: dict) -> dict:
        if not data["name"].strip():
            raise ValueError("Укажите имя клиента")
        with self._session() as connection:
            cursor = connection.execute(
                """
                INSERT INTO clients (name, email, phone, company, status, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["name"].strip(),
                    data.get("email", "").strip(),
                    data.get("phone", "").strip(),
                    data.get("company", "").strip(),
                    data.get("status", "активный"),
                    data.get("notes", "").strip(),
                    now_text(),
                ),
            )
            return self._one(
                connection,
                "SELECT * FROM clients WHERE id = ?",
                (cursor.lastrowid,),
            )

    def list_clients(self, query: str = "", status: str = "") -> list[dict]:
        clauses: list[str] = []
        params: list[str] = []
        if query.strip():
            pattern = like_pattern(query)
            clauses.append(
                """
                (
                    ulower(name) LIKE ? ESCAPE '\\'
                    OR ulower(email) LIKE ? ESCAPE '\\'
                    OR ulower(phone) LIKE ? ESCAPE '\\'
                    OR ulower(company) LIKE ? ESCAPE '\\'
                    OR ulower(notes) LIKE ? ESCAPE '\\'
                )
                """
            )
            params.extend([pattern] * 5)
        if status:
            clauses.append("status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._session() as connection:
            rows = connection.execute(
                f"SELECT * FROM clients {where} ORDER BY id DESC",
                params,
            ).fetchall()
        return [dict(row) for row in rows]

    def get_client(self, client_id: int) -> dict | None:
        with self._session() as connection:
            return self._one(
                connection,
                "SELECT * FROM clients WHERE id = ?",
                (client_id,),
            )

    def update_client(self, client_id: int, data: dict) -> dict | None:
        with self._session() as connection:
            current = self._one(
                connection,
                "SELECT * FROM clients WHERE id = ?",
                (client_id,),
            )
            if current is None:
                return None
            connection.execute(
                """
                UPDATE clients
                SET name = ?, email = ?, phone = ?, company = ?, status = ?, notes = ?
                WHERE id = ?
                """,
                (
                    data["name"].strip(),
                    data.get("email", "").strip(),
                    data.get("phone", "").strip(),
                    data.get("company", "").strip(),
                    data.get("status", current["status"]),
                    data.get("notes", "").strip(),
                    client_id,
                ),
            )
            return self._one(
                connection,
                "SELECT * FROM clients WHERE id = ?",
                (client_id,),
            )

    def set_client_status(self, client_id: int, status: str) -> dict | None:
        with self._session() as connection:
            current = self._one(
                connection,
                "SELECT id FROM clients WHERE id = ?",
                (client_id,),
            )
            if current is None:
                return None
            connection.execute(
                "UPDATE clients SET status = ? WHERE id = ?",
                (status, client_id),
            )
            return self._one(
                connection,
                "SELECT * FROM clients WHERE id = ?",
                (client_id,),
            )

    def delete_client(self, client_id: int) -> bool:
        with self._session() as connection:
            cursor = connection.execute("DELETE FROM clients WHERE id = ?", (client_id,))
            return cursor.rowcount > 0

    def create_deal(self, data: dict) -> dict:
        if not data["title"].strip():
            raise ValueError("Укажите название сделки")
        with self._session() as connection:
            self._require_client(connection, data.get("client_id"))
            cursor = connection.execute(
                """
                INSERT INTO deals (title, client_id, amount, status, close_date, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["title"].strip(),
                    data.get("client_id"),
                    float(data.get("amount") or 0),
                    data.get("status", "новая"),
                    data.get("close_date") or None,
                    data.get("notes", "").strip(),
                    now_text(),
                ),
            )
            return self._deal(connection, cursor.lastrowid)

    def list_deals(
        self,
        query: str = "",
        client_id: int | None = None,
        status: str = "",
    ) -> list[dict]:
        clauses: list[str] = []
        params: list[object] = []
        if query.strip():
            pattern = like_pattern(query)
            clauses.append(
                """
                (
                    ulower(d.title) LIKE ? ESCAPE '\\'
                    OR ulower(d.notes) LIKE ? ESCAPE '\\'
                    OR ulower(ifnull(c.name, '')) LIKE ? ESCAPE '\\'
                )
                """
            )
            params.extend([pattern] * 3)
        if client_id is not None:
            clauses.append("d.client_id = ?")
            params.append(client_id)
        if status:
            clauses.append("d.status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT d.*, c.name AS client_name
            FROM deals d
            LEFT JOIN clients c ON c.id = d.client_id
            {where}
            ORDER BY d.id DESC
        """
        with self._session() as connection:
            rows = connection.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def _deal(self, connection: sqlite3.Connection, deal_id: int) -> dict | None:
        return self._one(
            connection,
            """
            SELECT d.*, c.name AS client_name
            FROM deals d
            LEFT JOIN clients c ON c.id = d.client_id
            WHERE d.id = ?
            """,
            (deal_id,),
        )

    def get_deal(self, deal_id: int) -> dict | None:
        with self._session() as connection:
            return self._deal(connection, deal_id)

    def update_deal(self, deal_id: int, data: dict) -> dict | None:
        with self._session() as connection:
            current = self._deal(connection, deal_id)
            if current is None:
                return None
            self._require_client(connection, data.get("client_id"))
            connection.execute(
                """
                UPDATE deals
                SET title = ?, client_id = ?, amount = ?, status = ?, close_date = ?, notes = ?
                WHERE id = ?
                """,
                (
                    data["title"].strip(),
                    data.get("client_id"),
                    float(data.get("amount") or 0),
                    data.get("status", current["status"]),
                    data.get("close_date") or None,
                    data.get("notes", "").strip(),
                    deal_id,
                ),
            )
            return self._deal(connection, deal_id)

    def delete_deal(self, deal_id: int) -> bool:
        with self._session() as connection:
            cursor = connection.execute("DELETE FROM deals WHERE id = ?", (deal_id,))
            return cursor.rowcount > 0

    def create_task(self, data: dict) -> dict:
        if not data["title"].strip():
            raise ValueError("Укажите название задачи")
        with self._session() as connection:
            self._require_client(connection, data.get("client_id"))
            self._require_deal(connection, data.get("deal_id"))
            cursor = connection.execute(
                """
                INSERT INTO tasks (title, description, client_id, deal_id, due_date, is_done, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["title"].strip(),
                    data.get("description", "").strip(),
                    data.get("client_id"),
                    data.get("deal_id"),
                    data.get("due_date") or None,
                    1 if data.get("is_done") else 0,
                    now_text(),
                ),
            )
            return self._task(connection, cursor.lastrowid)

    def list_tasks(
        self,
        query: str = "",
        client_id: int | None = None,
        deal_id: int | None = None,
        done: bool | None = None,
    ) -> list[dict]:
        clauses: list[str] = []
        params: list[object] = []
        if query.strip():
            pattern = like_pattern(query)
            clauses.append(
                """
                (
                    ulower(t.title) LIKE ? ESCAPE '\\'
                    OR ulower(t.description) LIKE ? ESCAPE '\\'
                    OR ulower(ifnull(c.name, '')) LIKE ? ESCAPE '\\'
                    OR ulower(ifnull(d.title, '')) LIKE ? ESCAPE '\\'
                )
                """
            )
            params.extend([pattern] * 4)
        if client_id is not None:
            clauses.append("t.client_id = ?")
            params.append(client_id)
        if deal_id is not None:
            clauses.append("t.deal_id = ?")
            params.append(deal_id)
        if done is not None:
            clauses.append("t.is_done = ?")
            params.append(1 if done else 0)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT t.*, c.name AS client_name, d.title AS deal_title
            FROM tasks t
            LEFT JOIN clients c ON c.id = t.client_id
            LEFT JOIN deals d ON d.id = t.deal_id
            {where}
            ORDER BY t.id DESC
        """
        with self._session() as connection:
            rows = connection.execute(sql, params).fetchall()
        return [self._task_from_row(row) for row in rows]

    def _task_from_row(self, row: sqlite3.Row) -> dict:
        data = dict(row)
        data["is_done"] = bool(data["is_done"])
        return data

    def _task(self, connection: sqlite3.Connection, task_id: int) -> dict | None:
        row = connection.execute(
            """
            SELECT t.*, c.name AS client_name, d.title AS deal_title
            FROM tasks t
            LEFT JOIN clients c ON c.id = t.client_id
            LEFT JOIN deals d ON d.id = t.deal_id
            WHERE t.id = ?
            """,
            (task_id,),
        ).fetchone()
        return self._task_from_row(row) if row else None

    def get_task(self, task_id: int) -> dict | None:
        with self._session() as connection:
            return self._task(connection, task_id)

    def update_task(self, task_id: int, data: dict) -> dict | None:
        with self._session() as connection:
            current = self._task(connection, task_id)
            if current is None:
                return None
            self._require_client(connection, data.get("client_id"))
            self._require_deal(connection, data.get("deal_id"))
            connection.execute(
                """
                UPDATE tasks
                SET title = ?, description = ?, client_id = ?, deal_id = ?, due_date = ?, is_done = ?
                WHERE id = ?
                """,
                (
                    data["title"].strip(),
                    data.get("description", "").strip(),
                    data.get("client_id"),
                    data.get("deal_id"),
                    data.get("due_date") or None,
                    1 if data.get("is_done") else 0,
                    task_id,
                ),
            )
            return self._task(connection, task_id)

    def set_task_done(self, task_id: int, is_done: bool) -> dict | None:
        with self._session() as connection:
            current = self._task(connection, task_id)
            if current is None:
                return None
            connection.execute(
                "UPDATE tasks SET is_done = ? WHERE id = ?",
                (1 if is_done else 0, task_id),
            )
            return self._task(connection, task_id)

    def delete_task(self, task_id: int) -> bool:
        with self._session() as connection:
            cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            return cursor.rowcount > 0
