"""HTTP API мини-CRM."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response

from backend.crud import CRMDatabase
from backend.database import database_path
from backend.schemas import (
    ClientIn,
    ClientOut,
    DealIn,
    DealOut,
    TaskIn,
    TaskOut,
    check_client_status,
    check_deal_status,
)


def get_db() -> CRMDatabase:
    return CRMDatabase(database_path())


def as_http(action):
    try:
        return action()
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_db().init()
    yield


app = FastAPI(title="Мини-CRM", version="1.0.0", lifespan=lifespan)


@app.get("/health", tags=["Общие"])
def health() -> dict:
    return {"status": "ok"}


@app.get("/", tags=["Общие"])
def root() -> dict:
    return {"service": "mini-crm", "docs": "/docs", "health": "/health"}


@app.get("/clients", response_model=list[ClientOut], tags=["Клиенты"])
def list_clients(
    q: str = "",
    status: str = "",
) -> list[dict]:
    if status:
        as_http(lambda: check_client_status(status))
    return get_db().list_clients(q, status)


@app.post("/clients", response_model=ClientOut, status_code=201, tags=["Клиенты"])
def create_client(payload: ClientIn) -> dict:
    as_http(lambda: check_client_status(payload.status))
    return get_db().create_client(payload.model_dump())


@app.get("/clients/{client_id}", response_model=ClientOut, tags=["Клиенты"])
def get_client(client_id: int) -> dict:
    found = get_db().get_client(client_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    return found


@app.put("/clients/{client_id}", response_model=ClientOut, tags=["Клиенты"])
def update_client(client_id: int, payload: ClientIn) -> dict:
    as_http(lambda: check_client_status(payload.status))
    found = get_db().update_client(client_id, payload.model_dump())
    if found is None:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    return found


@app.post("/clients/{client_id}/archive", response_model=ClientOut, tags=["Клиенты"])
def archive_client(client_id: int) -> dict:
    found = get_db().set_client_status(client_id, "архив")
    if found is None:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    return found


@app.post("/clients/{client_id}/restore", response_model=ClientOut, tags=["Клиенты"])
def restore_client(client_id: int) -> dict:
    found = get_db().set_client_status(client_id, "активный")
    if found is None:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    return found


@app.delete("/clients/{client_id}", status_code=204, tags=["Клиенты"])
def delete_client(client_id: int) -> Response:
    if not get_db().delete_client(client_id):
        raise HTTPException(status_code=404, detail="Клиент не найден")
    return Response(status_code=204)


@app.get("/deals", response_model=list[DealOut], tags=["Сделки"])
def list_deals(
    q: str = "",
    client_id: int | None = None,
    status: str = "",
) -> list[dict]:
    if status:
        as_http(lambda: check_deal_status(status))
    return get_db().list_deals(q, client_id, status)


@app.post("/deals", response_model=DealOut, status_code=201, tags=["Сделки"])
def create_deal(payload: DealIn) -> dict:
    as_http(lambda: check_deal_status(payload.status))
    return as_http(lambda: get_db().create_deal(payload.model_dump()))


@app.get("/deals/{deal_id}", response_model=DealOut, tags=["Сделки"])
def get_deal(deal_id: int) -> dict:
    found = get_db().get_deal(deal_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Сделка не найдена")
    return found


@app.put("/deals/{deal_id}", response_model=DealOut, tags=["Сделки"])
def update_deal(deal_id: int, payload: DealIn) -> dict:
    as_http(lambda: check_deal_status(payload.status))
    found = as_http(lambda: get_db().update_deal(deal_id, payload.model_dump()))
    if found is None:
        raise HTTPException(status_code=404, detail="Сделка не найдена")
    return found


@app.delete("/deals/{deal_id}", status_code=204, tags=["Сделки"])
def delete_deal(deal_id: int) -> Response:
    if not get_db().delete_deal(deal_id):
        raise HTTPException(status_code=404, detail="Сделка не найдена")
    return Response(status_code=204)


@app.get("/tasks", response_model=list[TaskOut], tags=["Задачи"])
def list_tasks(
    q: str = "",
    client_id: int | None = None,
    deal_id: int | None = None,
    done: str | None = Query(default=None),
) -> list[dict]:
    parsed = None
    if done not in (None, ""):
        token = done.strip().lower()
        if token in {"1", "true", "yes", "да"}:
            parsed = True
        elif token in {"0", "false", "no", "нет"}:
            parsed = False
        else:
            raise HTTPException(status_code=400, detail="Параметр done должен быть true или false")
    return get_db().list_tasks(q, client_id, deal_id, parsed)


@app.post("/tasks", response_model=TaskOut, status_code=201, tags=["Задачи"])
def create_task(payload: TaskIn) -> dict:
    return as_http(lambda: get_db().create_task(payload.model_dump()))


@app.get("/tasks/{task_id}", response_model=TaskOut, tags=["Задачи"])
def get_task(task_id: int) -> dict:
    found = get_db().get_task(task_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    return found


@app.put("/tasks/{task_id}", response_model=TaskOut, tags=["Задачи"])
def update_task(task_id: int, payload: TaskIn) -> dict:
    found = as_http(lambda: get_db().update_task(task_id, payload.model_dump()))
    if found is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    return found


@app.post("/tasks/{task_id}/done", response_model=TaskOut, tags=["Задачи"])
def complete_task(task_id: int) -> dict:
    found = get_db().set_task_done(task_id, True)
    if found is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    return found


@app.post("/tasks/{task_id}/undone", response_model=TaskOut, tags=["Задачи"])
def reopen_task(task_id: int) -> dict:
    found = get_db().set_task_done(task_id, False)
    if found is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    return found


@app.delete("/tasks/{task_id}", status_code=204, tags=["Задачи"])
def delete_task(task_id: int) -> Response:
    if not get_db().delete_task(task_id):
        raise HTTPException(status_code=404, detail="Задача не найдена")
    return Response(status_code=204)
