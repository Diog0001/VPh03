"""Общая OAuth-авторизация для Google Drive и Google Sheets."""

from __future__ import annotations

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from oauthlib.oauth2.rfc6749.errors import OAuth2Error

SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets",
]


def get_credentials(client_secret: Path, token_path: Path) -> Credentials:
    if not client_secret.exists():
        raise FileNotFoundError(f"Не найден файл клиента OAuth: {client_secret}")

    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except Exception:
            creds = None

    if creds is None or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(str(client_secret), SCOPES)
        try:
            creds = flow.run_local_server(port=0, open_browser=True)
        except OAuth2Error as error:
            raise RuntimeError(
                "Google не выдал доступ. Откройте выгрузку ещё раз, войдите тем аккаунтом, "
                "который добавлен в тестировщики, и нажмите «Разрешить». Если приложение "
                "помечено как непроверенное, откройте дополнительные настройки и продолжите переход."
            ) from error

    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json(), encoding="utf-8")
    return creds
