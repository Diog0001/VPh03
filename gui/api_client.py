"""Клиент локального API мини-CRM."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request


class ApiError(RuntimeError):
    pass


class ApiClient:
    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or os.getenv("CRM_API") or "http://127.0.0.1:8000").rstrip("/")

    def request(self, method: str, path: str, payload: dict | None = None, params: dict | None = None):
        query = ""
        if params:
            clean = {
                key: value
                for key, value in params.items()
                if value is not None and value != ""
            }
            if clean:
                query = "?" + urllib.parse.urlencode(clean)
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        request = urllib.request.Request(
            self.base_url + path + query,
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                body = response.read().decode("utf-8")
                if not body:
                    return None
                return json.loads(body)
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise ApiError(self._detail(detail, error.code)) from error
        except urllib.error.URLError as error:
            raise ApiError(
                "Нет связи с API. Запустите контейнер: docker compose up -d"
            ) from error

    @staticmethod
    def _detail(body: str, code: int) -> str:
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            return body or f"Ошибка API {code}"
        detail = parsed.get("detail", body)
        if isinstance(detail, list):
            parts = []
            for item in detail:
                if isinstance(item, dict):
                    parts.append(str(item.get("msg") or item))
                else:
                    parts.append(str(item))
            return "; ".join(parts)
        return str(detail)

    def healthy(self) -> bool:
        try:
            result = self.request("GET", "/health")
        except ApiError:
            return False
        return bool(result and result.get("status") == "ok")
