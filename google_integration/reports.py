"""Сводка и таблица для отчётов. Числа считает программа, без формул в ячейках."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime

from backend.models import DEAL_STATUSES


def _blank_company(row: dict) -> bool:
    return not str(row.get("company") or "").strip()


def _money(value: object) -> float:
    return round(float(value or 0), 2)


def clients_report(rows: list[dict]) -> dict:
    total = len(rows)
    with_company = sum(1 for row in rows if not _blank_company(row))
    companies = [str(row.get("company")).strip() for row in rows if not _blank_company(row)]
    frequent = Counter(companies).most_common(1)
    top_name = frequent[0][0] if frequent else "—"
    top_count = frequent[0][1] if frequent else 0
    active = sum(1 for row in rows if row.get("status") == "активный")
    archived = sum(1 for row in rows if row.get("status") == "архив")
    table = [
        ["Отчёт: клиенты"],
        [],
        ["Показатель", "Значение"],
        ["Всего клиентов", total],
        ["С компанией", with_company],
        ["Без компании", total - with_company],
        ["Активные", active],
        ["В архиве", archived],
        ["Самая частая компания", top_name],
        ["Сколько раз встречается", top_count],
        [],
        ["ID", "Имя", "Email", "Телефон", "Компания", "Статус", "Заметки", "Создан"],
    ]
    header_row = len(table) - 1
    for row in rows:
        table.append(
            [
                row.get("id"),
                row.get("name") or "",
                row.get("email") or "",
                row.get("phone") or "",
                row.get("company") or "",
                row.get("status") or "",
                row.get("notes") or "",
                row.get("created_at") or "",
            ]
        )
    return {
        "title": "Клиенты",
        "rows": table,
        "header_row": header_row,
        "money_columns": [],
        "money_rows": [],
    }


def deals_report(rows: list[dict]) -> dict:
    amounts = [_money(row.get("amount")) for row in rows]
    total_amount = round(sum(amounts), 2)
    average = round(total_amount / len(amounts), 2) if amounts else 0.0
    linked = sum(1 for row in rows if row.get("client_id"))
    table = [
        ["Отчёт: сделки"],
        [],
        ["Показатель", "Значение"],
        ["Всего сделок", len(rows)],
        ["Общая сумма", total_amount],
        ["Средняя сумма", average],
        ["С клиентом", linked],
        ["Без клиента", len(rows) - linked],
    ]
    money_rows = [4, 5]
    for status in DEAL_STATUSES:
        count = sum(1 for row in rows if row.get("status") == status)
        status_sum = round(
            sum(_money(row.get("amount")) for row in rows if row.get("status") == status),
            2,
        )
        table.append([f"Сделок со статусом «{status}»", count])
        table.append([f"Сумма статуса «{status}»", status_sum])
        money_rows.append(len(table) - 1)
    table.append([])
    table.append(
        ["ID", "Название", "ID клиента", "Клиент", "Сумма", "Статус", "Дата закрытия", "Заметки", "Создана"]
    )
    header_row = len(table) - 1
    for row in rows:
        table.append(
            [
                row.get("id"),
                row.get("title") or "",
                row.get("client_id") if row.get("client_id") is not None else "",
                row.get("client_name") or "",
                _money(row.get("amount")),
                row.get("status") or "",
                row.get("close_date") or "",
                row.get("notes") or "",
                row.get("created_at") or "",
            ]
        )
    return {
        "title": "Сделки",
        "rows": table,
        "header_row": header_row,
        "money_columns": [4],
        "money_rows": money_rows,
    }


def _is_overdue(row: dict, today: date) -> bool:
    if row.get("is_done"):
        return False
    raw = row.get("due_date") or ""
    if not raw:
        return False
    try:
        due = datetime.strptime(str(raw)[:10], "%Y-%m-%d").date()
    except ValueError:
        return False
    return due < today


def tasks_report(rows: list[dict]) -> dict:
    today = date.today()
    done = sum(1 for row in rows if row.get("is_done"))
    overdue = sum(1 for row in rows if _is_overdue(row, today))
    with_client = sum(1 for row in rows if row.get("client_id"))
    with_deal = sum(1 for row in rows if row.get("deal_id"))
    table = [
        ["Отчёт: задачи"],
        [],
        ["Показатель", "Значение"],
        ["Всего задач", len(rows)],
        ["Выполнено", done],
        ["Не выполнено", len(rows) - done],
        ["Просрочено", overdue],
        ["Связаны с клиентом", with_client],
        ["Связаны со сделкой", with_deal],
        ["Без связей", sum(1 for row in rows if not row.get("client_id") and not row.get("deal_id"))],
        [],
        ["ID", "Название", "Описание", "ID клиента", "Клиент", "ID сделки", "Сделка", "Срок", "Статус", "Создана"],
    ]
    header_row = len(table) - 1
    for row in rows:
        table.append(
            [
                row.get("id"),
                row.get("title") or "",
                row.get("description") or "",
                row.get("client_id") if row.get("client_id") is not None else "",
                row.get("client_name") or "",
                row.get("deal_id") if row.get("deal_id") is not None else "",
                row.get("deal_title") or "",
                row.get("due_date") or "",
                "выполнена" if row.get("is_done") else "не выполнена",
                row.get("created_at") or "",
            ]
        )
    return {
        "title": "Задачи",
        "rows": table,
        "header_row": header_row,
        "money_columns": [],
        "money_rows": [],
    }


REPORTS = {
    "clients": clients_report,
    "deals": deals_report,
    "tasks": tasks_report,
}
