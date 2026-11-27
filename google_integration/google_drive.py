"""Создание Google Таблиц через Drive API."""

from __future__ import annotations

from pathlib import Path

from googleapiclient.discovery import build

from google_integration.auth import get_credentials

SPREADSHEET_MIME = "application/vnd.google-apps.spreadsheet"


def create_spreadsheet(
    title: str,
    folder_id: str,
    client_secret: Path,
    token_path: Path,
) -> dict:
    if not folder_id.strip():
        raise ValueError("Укажите ID папки Google Drive.")
    creds = get_credentials(client_secret, token_path)
    service = build("drive", "v3", credentials=creds)
    body = {
        "name": title,
        "mimeType": SPREADSHEET_MIME,
        "parents": [folder_id.strip()],
    }
    created = (
        service.files()
        .create(body=body, fields="id, name, webViewLink")
        .execute()
    )
    file_id = created["id"]
    link = created.get("webViewLink") or f"https://docs.google.com/spreadsheets/d/{file_id}/edit"
    return {"id": file_id, "name": created.get("name", title), "webViewLink": link}
