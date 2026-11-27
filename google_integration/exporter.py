"""Сборка отчёта: новая таблица на Диске и запись данных."""

from __future__ import annotations

from datetime import datetime

from google_integration.google_drive import create_spreadsheet
from google_integration.google_sheets import write_report
from google_integration.reports import REPORTS
from google_integration.settings import GoogleSettings


def export_report(kind: str, rows: list[dict], settings: GoogleSettings) -> str:
    builder = REPORTS.get(kind)
    if builder is None:
        raise ValueError(f"Неизвестный отчёт: {kind}")
    report = builder(rows)
    stamp = datetime.now().strftime("%Y-%m-%d %H-%M")
    created = create_spreadsheet(
        f"{report['title']} {stamp}",
        settings.folder_id,
        settings.client_secret,
        settings.token_path,
    )
    write_report(
        created["id"],
        report["rows"],
        report["header_row"],
        settings.client_secret,
        settings.token_path,
        sheet_title=report["title"],
        money_columns=report["money_columns"],
        money_rows=report["money_rows"],
    )
    return created["webViewLink"]
