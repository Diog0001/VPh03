"""Заполняет мини-CRM вымышленными, но правдоподобными записями через API."""

from __future__ import annotations

import argparse
import random
from datetime import date, timedelta

from gui.api_client import ApiClient, ApiError

FIRST_F = [
    "Анна", "Мария", "Елена", "Ольга", "Наталья", "Ирина", "Светлана", "Татьяна",
    "Юлия", "Дарья", "Алина", "Полина", "Ксения", "Виктория", "Екатерина",
]
LAST_F = [
    "Соколова", "Волкова", "Морозова", "Лебедева", "Кузнецова", "Попова", "Новикова",
    "Фролова", "Орлова", "Белова", "Киселёва", "Макарова", "Андреева", "Николаева",
]
FIRST_M = [
    "Иван", "Пётр", "Сергей", "Андрей", "Алексей", "Дмитрий", "Николай", "Михаил",
    "Павел", "Артём", "Роман", "Кирилл", "Егор", "Максим", "Владимир",
]
LAST_M = [
    "Соколов", "Волков", "Морозов", "Лебедев", "Кузнецов", "Попов", "Новиков",
    "Фролов", "Орлов", "Белов", "Киселёв", "Макаров", "Андреев", "Николаев",
]
COMPANIES = [
    "Северная верфь", "ООО Ромашка", "Бюро Тихий ход", "Мастерская Лампа",
    "Склад на Обводном", "Студия Линия", "Ателье Север", "Контора Мост",
    "Пекарня Угловая", "Сервис Колесо", "Типография Лист", "Бюро Смета",
    "Лавка Чернила", "Цех Волна", "Кафе Палуба",
]
DEAL_TITLES = [
    "Поставка оборудования", "Сопровождение сайта", "Обслуживание кассы",
    "Печать каталога", "Настройка учёта", "Ремонт витрины", "Доставка партии",
    "Консультация по договору", "Абонентское обслуживание", "Разработка прайса",
]
TASK_TITLES = [
    "Позвонить клиенту", "Отправить договор", "Согласовать счёт",
    "Уточнить адрес доставки", "Подготовить коммерческое предложение",
    "Напомнить об оплате", "Проверить реквизиты", "Назначить встречу",
]
NOTES = [
    "", "", "", "Просит звонить после обеда", "Работает с НДС",
    "Постоянный заказчик", "Нужен бумажный договор",
]
TRANSLIT = str.maketrans(
    {
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
        "ж": "zh", "з": "z", "и": "i", "й": "i", "к": "k", "л": "l", "м": "m",
        "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
        "ф": "f", "х": "h", "ц": "c", "ч": "ch", "ш": "sh", "щ": "sch",
        "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    }
)


def person(index: int) -> tuple[str, str]:
    if index % 2 == 0:
        first = FIRST_F[(index // 2) % len(FIRST_F)]
        last = LAST_F[(index // 3) % len(LAST_F)]
    else:
        first = FIRST_M[(index // 2) % len(FIRST_M)]
        last = LAST_M[(index // 3) % len(LAST_M)]
    full = f"{first} {last}"
    email_name = full.lower().translate(TRANSLIT).replace(" ", ".")
    return full, f"{email_name}{index}@example.com"


def phone(rng: random.Random, index: int) -> str:
    return (
        f"+7 9{index % 10}{rng.randint(0, 9)} "
        f"{rng.randint(100, 999)}-{rng.randint(10, 99)}-{rng.randint(10, 99)}"
    )


def post_many(api: ApiClient, path: str, rows: list[dict], label: str) -> list[dict]:
    created: list[dict] = []
    total = len(rows)
    for index, payload in enumerate(rows, start=1):
        created.append(api.request("POST", path, payload))
        if index % 100 == 0 or index == total:
            print(f"{label}: {index}/{total}", flush=True)
    return created


def build(count: int) -> tuple[list[dict], list[dict], list[dict]]:
    rng = random.Random(42)
    today = date.today()
    clients = []
    for index in range(count):
        name, email = person(index)
        company = "" if index % 5 == 0 else COMPANIES[index % len(COMPANIES)]
        clients.append(
            {
                "name": name,
                "email": email,
                "phone": phone(rng, index),
                "company": company,
                "status": "архив" if index % 11 == 0 else "активный",
                "notes": NOTES[index % len(NOTES)],
            }
        )

    deal_statuses = ["новая", "в работе", "выиграна", "проиграна"]
    deals = []
    for index in range(count):
        status = rng.choices(deal_statuses, weights=[3, 3, 3, 1])[0]
        close_date = None
        if status != "новая":
            close_date = (today + timedelta(days=rng.randint(-40, 50))).isoformat()
        client_id = rng.randrange(count) if rng.random() < 0.8 else None
        deals.append(
            {
                "title": f"{DEAL_TITLES[index % len(DEAL_TITLES)]} №{index + 1}",
                "client_slot": client_id,
                "amount": round(rng.uniform(12000, 840000), 2),
                "status": status,
                "close_date": close_date,
                "notes": "Счёт после отгрузки" if index % 7 == 0 else "",
            }
        )

    tasks = []
    for index in range(count):
        tasks.append(
            {
                "title": f"{TASK_TITLES[index % len(TASK_TITLES)]} №{index + 1}",
                "description": "Связаться в рабочее время и зафиксировать ответ.",
                "client_slot": rng.randrange(count) if rng.random() < 0.7 else None,
                "deal_slot": rng.randrange(count) if rng.random() < 0.55 else None,
                "due_date": (today + timedelta(days=rng.randint(-20, 45))).isoformat(),
                "is_done": rng.random() < 0.35,
            }
        )
    return clients, deals, tasks


def main() -> None:
    parser = argparse.ArgumentParser(description="Заполнить мини-CRM тестовыми данными")
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--force", action="store_true", help="Добавить строки, даже если данные уже есть")
    args = parser.parse_args()
    api = ApiClient()
    if not api.healthy():
        raise SystemExit("API не запущен. Сначала выполните: docker compose up -d")
    existing = api.request("GET", "/clients")
    if len(existing) >= args.count and not args.force:
        print(f"Клиентов уже {len(existing)}, повторная заливка пропущена. Для добавления укажите --force.")
        return

    clients, deals, tasks = build(args.count)
    print("Создаю клиентов...", flush=True)
    created_clients = post_many(api, "/clients", clients, "Клиенты")
    client_ids = [row["id"] for row in created_clients]

    deal_payloads = []
    for deal in deals:
        slot = deal.pop("client_slot")
        deal["client_id"] = client_ids[slot] if slot is not None else None
        deal_payloads.append(deal)
    print("Создаю сделки...", flush=True)
    created_deals = post_many(api, "/deals", deal_payloads, "Сделки")
    deal_ids = [row["id"] for row in created_deals]

    task_payloads = []
    for task in tasks:
        client_slot = task.pop("client_slot")
        deal_slot = task.pop("deal_slot")
        task["client_id"] = client_ids[client_slot] if client_slot is not None else None
        task["deal_id"] = deal_ids[deal_slot] if deal_slot is not None else None
        task_payloads.append(task)
    print("Создаю задачи...", flush=True)
    post_many(api, "/tasks", task_payloads, "Задачи")
    print("Готово.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except ApiError as error:
        raise SystemExit(str(error)) from error
