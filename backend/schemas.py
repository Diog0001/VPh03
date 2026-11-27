"""Схемы запросов и ответов API."""

from __future__ import annotations

from pydantic import BaseModel, Field

from backend.models import CLIENT_STATUSES, DEAL_STATUSES


class ClientIn(BaseModel):
    name: str = Field(min_length=1)
    email: str = ""
    phone: str = ""
    company: str = ""
    status: str = "активный"
    notes: str = ""


class ClientOut(ClientIn):
    id: int
    created_at: str


class DealIn(BaseModel):
    title: str = Field(min_length=1)
    client_id: int | None = None
    amount: float = Field(ge=0)
    status: str = "новая"
    close_date: str | None = None
    notes: str = ""


class DealOut(DealIn):
    id: int
    created_at: str
    client_name: str | None = None


class TaskIn(BaseModel):
    title: str = Field(min_length=1)
    description: str = ""
    client_id: int | None = None
    deal_id: int | None = None
    due_date: str | None = None
    is_done: bool = False


class TaskOut(TaskIn):
    id: int
    created_at: str
    client_name: str | None = None
    deal_title: str | None = None


def ensure_choice(value: str, allowed: tuple[str, ...], label: str) -> str:
    if value not in allowed:
        allowed_text = ", ".join(allowed)
        raise ValueError(f"{label}: ожидается одно из значений {allowed_text}")
    return value


def check_client_status(value: str) -> str:
    return ensure_choice(value, CLIENT_STATUSES, "Статус клиента")


def check_deal_status(value: str) -> str:
    return ensure_choice(value, DEAL_STATUSES, "Статус сделки")
