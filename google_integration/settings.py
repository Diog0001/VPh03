"""Сохранённые пути к OAuth-клиенту и папке Google Drive."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETTINGS_PATH = ROOT / "config" / "google_settings.txt"
DEFAULT_FOLDER_ID = "1n18_tRYKn5W-Yvg-7K_O_d7igHU5k3RO"
TOKEN_PATH = ROOT / "config" / "token.json"


@dataclass
class GoogleSettings:
    client_secret: Path
    token_path: Path
    folder_id: str


def default_client_secret() -> Path:
    matches = sorted(ROOT.glob("client_secret*.json"))
    if not matches:
        raise FileNotFoundError("Положите client_secret*.json в корень проекта.")
    return matches[0]


def _parse(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def load_settings() -> GoogleSettings:
    folder_id = DEFAULT_FOLDER_ID
    token_path = TOKEN_PATH
    secret: Path | None = None
    if SETTINGS_PATH.exists():
        saved = _parse(SETTINGS_PATH.read_text(encoding="utf-8"))
        if saved.get("client_secret"):
            secret = Path(saved["client_secret"])
        if saved.get("folder_id"):
            folder_id = saved["folder_id"]
        if saved.get("token_path"):
            token_path = Path(saved["token_path"])
    if secret is None:
        secret = default_client_secret()
        save_settings(secret, folder_id, token_path)
    return GoogleSettings(secret, token_path, folder_id.strip())


def save_settings(client_secret: Path, folder_id: str, token_path: Path = TOKEN_PATH) -> None:
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    content = (
        f"client_secret={client_secret}\n"
        f"folder_id={folder_id.strip()}\n"
        f"token_path={token_path}\n"
    )
    SETTINGS_PATH.write_text(content, encoding="utf-8")
