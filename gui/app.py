"""Окно мини-CRM: клиенты, сделки, задачи и выгрузка в Google Таблицы."""

from __future__ import annotations

import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from google_integration.exporter import export_report
from google_integration.settings import load_settings, save_settings
from gui.api_client import ApiClient, ApiError

CLIENT_STATUSES = ("активный", "архив")
DEAL_STATUSES = ("новая", "в работе", "выиграна", "проиграна")


def parse_date(value: str) -> str | None:
    text = value.strip()
    if not text:
        return None
    datetime.strptime(text, "%Y-%m-%d")
    return text


def choice_id(text: str) -> int | None:
    cleaned = text.strip()
    if not cleaned or cleaned.startswith("—"):
        return None
    return int(cleaned.split("—", 1)[0].strip())


class Form(tk.Toplevel):
    def __init__(self, master, title: str):
        super().__init__(master)
        self.title(title)
        self.resizable(False, False)
        self.result = None
        self.vars: dict[str, tk.Variable] = {}
        self.texts: dict[str, tk.Text] = {}
        self.row = 0
        self.transient(master)
        self.grab_set()

    def add_entry(self, key: str, label: str, value: str = "") -> None:
        ttk.Label(self, text=label).grid(row=self.row, column=0, sticky="w", padx=10, pady=4)
        variable = tk.StringVar(value="" if value is None else str(value))
        ttk.Entry(self, textvariable=variable, width=44).grid(row=self.row, column=1, padx=10, pady=4)
        self.vars[key] = variable
        self.row += 1

    def add_combo(self, key: str, label: str, values: list[str], current: str) -> None:
        ttk.Label(self, text=label).grid(row=self.row, column=0, sticky="w", padx=10, pady=4)
        variable = tk.StringVar(value=current if current in values else values[0])
        ttk.Combobox(self, textvariable=variable, values=values, state="readonly", width=41).grid(
            row=self.row, column=1, padx=10, pady=4
        )
        self.vars[key] = variable
        self.row += 1

    def add_text(self, key: str, label: str, value: str = "") -> None:
        ttk.Label(self, text=label).grid(row=self.row, column=0, sticky="nw", padx=10, pady=4)
        widget = tk.Text(self, width=44, height=4)
        widget.insert("1.0", value or "")
        widget.grid(row=self.row, column=1, padx=10, pady=4)
        self.texts[key] = widget
        self.row += 1

    def add_check(self, key: str, label: str, value: bool = False) -> None:
        variable = tk.BooleanVar(value=value)
        ttk.Checkbutton(self, text=label, variable=variable).grid(
            row=self.row, column=1, sticky="w", padx=10, pady=4
        )
        self.vars[key] = variable
        self.row += 1

    def text(self, key: str) -> str:
        return self.texts[key].get("1.0", "end").strip()

    def finish(self, on_save) -> dict | None:
        buttons = ttk.Frame(self)
        buttons.grid(row=self.row, column=0, columnspan=2, pady=10)
        ttk.Button(buttons, text="Сохранить", command=on_save).pack(side="left", padx=6)
        ttk.Button(buttons, text="Отмена", command=self.destroy).pack(side="left", padx=6)
        self.bind("<Escape>", lambda _event: self.destroy())
        self.wait_window()
        return self.result


class TableWindow(tk.Toplevel):
    kind = ""
    window_title = "Таблица"
    columns: tuple[tuple[str, str, int], ...] = ()

    def __init__(self, master, api: ApiClient):
        super().__init__(master)
        self.api = api
        self.rows: list[dict] = []
        self.search_var = tk.StringVar()
        self.filter_var = tk.StringVar(value="все")
        self._build()
        self.reload()

    def _build(self) -> None:
        self.title(self.window_title)
        self.geometry("1040x560")
        toolbar = ttk.Frame(self, padding=8)
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="Поиск").pack(side="left")
        ttk.Entry(toolbar, textvariable=self.search_var, width=32).pack(side="left", padx=6)
        ttk.Label(toolbar, text="Фильтр").pack(side="left", padx=(8, 0))
        filter_box = ttk.Combobox(
            toolbar,
            textvariable=self.filter_var,
            values=self.filter_values(),
            state="readonly",
            width=18,
        )
        filter_box.pack(side="left", padx=6)
        ttk.Button(toolbar, text="Найти", command=self.reload).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Сбросить", command=self.reset_search).pack(side="left")

        table_frame = ttk.Frame(self)
        table_frame.pack(fill="both", expand=True, padx=8, pady=4)
        names = [name for name, _title, _width in self.columns]
        self.tree = ttk.Treeview(table_frame, columns=names, show="headings")
        for name, title, width in self.columns:
            self.tree.heading(name, text=title)
            self.tree.column(name, width=width, anchor="w")
        scroll_y = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        self.tree.bind("<Double-1>", lambda _event: self.edit_selected())
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        buttons = ttk.Frame(self, padding=8)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Обновить", command=self.reload).pack(side="left", padx=4)
        ttk.Button(buttons, text="Добавить", command=self.add_row).pack(side="left", padx=4)
        ttk.Button(buttons, text="Изменить", command=self.edit_selected).pack(side="left", padx=4)
        ttk.Button(buttons, text="Удалить", command=self.delete_selected).pack(side="left", padx=4)
        self.extra_buttons(buttons)
        ttk.Button(buttons, text="Выгрузить отчёт", command=self.export).pack(side="right", padx=4)
        self.count_label = ttk.Label(buttons, text="")
        self.count_label.pack(side="right", padx=8)

    def filter_values(self) -> tuple[str, ...]:
        return ("все",)

    def extra_buttons(self, _buttons: ttk.Frame) -> None:
        return None

    def reset_search(self) -> None:
        self.search_var.set("")
        self.filter_var.set("все")
        self.reload()

    def reload(self) -> None:
        try:
            self.rows = self.fetch()
        except ApiError as error:
            messagebox.showerror("API", str(error), parent=self)
            return
        self.tree.delete(*self.tree.get_children())
        for row in self.rows:
            self.tree.insert("", "end", iid=str(row["id"]), values=self.row_values(row))
        self.count_label.configure(text=f"Строк: {len(self.rows)}")

    def current(self) -> dict | None:
        selected = self.tree.selection()
        if not selected:
            return None
        row_id = int(selected[0])
        for row in self.rows:
            if row["id"] == row_id:
                return row
        return None

    def require_current(self) -> dict | None:
        row = self.current()
        if row is None:
            messagebox.showinfo("Выбор", "Сначала выберите строку.", parent=self)
        return row

    def on_select(self, _event=None) -> None:
        return None

    def fetch(self) -> list[dict]:
        raise NotImplementedError

    def row_values(self, row: dict) -> tuple:
        raise NotImplementedError

    def add_row(self) -> None:
        raise NotImplementedError

    def edit_selected(self) -> None:
        raise NotImplementedError

    def delete_selected(self) -> None:
        raise NotImplementedError

    def export(self) -> None:
        settings = load_settings()
        if not settings.token_path.exists():
            messagebox.showinfo(
                "Авторизация Google",
                "Сейчас откроется браузер. Войдите аккаунтом, который добавлен в тестировщики.\n"
                "Если Google напишет, что приложение не проверено, откройте дополнительные "
                "настройки и продолжите переход, затем нажмите «Разрешить».",
                parent=self,
            )
        self.configure(cursor="watch")
        self.update_idletasks()
        try:
            link = export_report(self.kind, self.rows, settings)
        except Exception as error:
            messagebox.showerror("Выгрузка", str(error), parent=self)
            return
        finally:
            self.configure(cursor="")
        self.show_link(link)

    def show_link(self, link: str) -> None:
        dialog = tk.Toplevel(self)
        dialog.title("Отчёт создан")
        dialog.resizable(False, False)
        dialog.transient(self)
        ttk.Label(dialog, text="Таблица создана. Ссылку можно открыть или отправить.").pack(
            anchor="w", padx=12, pady=(12, 6)
        )
        field = ttk.Entry(dialog, width=72)
        field.insert(0, link)
        field.pack(padx=12, pady=4)
        buttons = ttk.Frame(dialog)
        buttons.pack(pady=12)

        def open_link() -> None:
            webbrowser.open(link)

        ttk.Button(buttons, text="Открыть", command=open_link).pack(side="left", padx=6)
        ttk.Button(buttons, text="Закрыть", command=dialog.destroy).pack(side="left", padx=6)


def linked_options(rows: list[dict], label_key: str) -> tuple[list[str], dict[int, str]]:
    options = ["— не выбрано —"]
    labels: dict[int, str] = {}
    for row in rows:
        label = f"{row['id']} — {row[label_key]}"
        options.append(label)
        labels[row["id"]] = label
    return options, labels


def selected_label(labels: dict[int, str], row_id: int | None) -> str:
    if row_id is None:
        return "— не выбрано —"
    return labels.get(row_id, "— не выбрано —")


class ClientsWindow(TableWindow):
    kind = "clients"
    window_title = "Управление клиентами"
    columns = (
        ("id", "ID", 60),
        ("name", "Имя", 180),
        ("email", "Email", 200),
        ("phone", "Телефон", 140),
        ("company", "Компания", 180),
        ("status", "Статус", 100),
    )

    def filter_values(self) -> tuple[str, ...]:
        return ("все",) + CLIENT_STATUSES

    def extra_buttons(self, buttons: ttk.Frame) -> None:
        self.archive_button = ttk.Button(buttons, text="В архив", command=self.archive_selected)
        self.archive_button.pack(side="left", padx=4)

    def on_select(self, _event=None) -> None:
        row = self.current()
        if row is None:
            return
        self.archive_button.configure(text="Вернуть" if row["status"] == "архив" else "В архив")

    def fetch(self) -> list[dict]:
        status = "" if self.filter_var.get() == "все" else self.filter_var.get()
        return self.api.request("GET", "/clients", params={"q": self.search_var.get(), "status": status})

    def row_values(self, row: dict) -> tuple:
        return (row["id"], row["name"], row["email"], row["phone"], row["company"], row["status"])

    def payload_form(self, initial: dict | None) -> dict | None:
        initial = initial or {}
        form = Form(self, "Клиент")
        form.add_entry("name", "Имя", initial.get("name", ""))
        form.add_entry("email", "Email", initial.get("email", ""))
        form.add_entry("phone", "Телефон", initial.get("phone", ""))
        form.add_entry("company", "Компания", initial.get("company", ""))
        form.add_combo("status", "Статус", list(CLIENT_STATUSES), initial.get("status", "активный"))
        form.add_text("notes", "Заметки", initial.get("notes", ""))

        def save() -> None:
            name = form.vars["name"].get().strip()
            if not name:
                messagebox.showwarning("Клиент", "Укажите имя.", parent=form)
                return
            form.result = {
                "name": name,
                "email": form.vars["email"].get().strip(),
                "phone": form.vars["phone"].get().strip(),
                "company": form.vars["company"].get().strip(),
                "status": form.vars["status"].get(),
                "notes": form.text("notes"),
            }
            form.destroy()

        return form.finish(save)

    def add_row(self) -> None:
        payload = self.payload_form(None)
        if payload is None:
            return
        try:
            self.api.request("POST", "/clients", payload)
        except ApiError as error:
            messagebox.showerror("Клиент", str(error), parent=self)
            return
        self.reload()

    def edit_selected(self) -> None:
        row = self.require_current()
        if row is None:
            return
        payload = self.payload_form(row)
        if payload is None:
            return
        try:
            self.api.request("PUT", f"/clients/{row['id']}", payload)
        except ApiError as error:
            messagebox.showerror("Клиент", str(error), parent=self)
            return
        self.reload()

    def delete_selected(self) -> None:
        row = self.require_current()
        if row is None:
            return
        if not messagebox.askyesno("Удаление", f"Удалить клиента «{row['name']}»?", parent=self):
            return
        try:
            self.api.request("DELETE", f"/clients/{row['id']}")
        except ApiError as error:
            messagebox.showerror("Клиент", str(error), parent=self)
            return
        self.reload()

    def archive_selected(self) -> None:
        row = self.require_current()
        if row is None:
            return
        action = "restore" if row["status"] == "архив" else "archive"
        try:
            self.api.request("POST", f"/clients/{row['id']}/{action}")
        except ApiError as error:
            messagebox.showerror("Клиент", str(error), parent=self)
            return
        self.reload()


class DealsWindow(TableWindow):
    kind = "deals"
    window_title = "Управление сделками"
    columns = (
        ("id", "ID", 60),
        ("title", "Название", 220),
        ("client", "Клиент", 180),
        ("amount", "Сумма", 110),
        ("status", "Статус", 120),
        ("close_date", "Дата закрытия", 120),
    )

    def filter_values(self) -> tuple[str, ...]:
        return ("все",) + DEAL_STATUSES

    def fetch(self) -> list[dict]:
        status = "" if self.filter_var.get() == "все" else self.filter_var.get()
        return self.api.request("GET", "/deals", params={"q": self.search_var.get(), "status": status})

    def row_values(self, row: dict) -> tuple:
        amount = f"{float(row['amount']):,.2f}".replace(",", " ")
        return (
            row["id"],
            row["title"],
            row.get("client_name") or "",
            amount,
            row["status"],
            row.get("close_date") or "",
        )

    def payload_form(self, initial: dict | None) -> dict | None:
        initial = initial or {}
        try:
            clients = self.api.request("GET", "/clients")
        except ApiError as error:
            messagebox.showerror("Сделка", str(error), parent=self)
            return None
        options, labels = linked_options(clients, "name")
        form = Form(self, "Сделка")
        form.add_entry("title", "Название", initial.get("title", ""))
        form.add_combo(
            "client",
            "Клиент",
            options,
            selected_label(labels, initial.get("client_id")),
        )
        form.add_entry("amount", "Сумма", initial.get("amount", ""))
        form.add_combo("status", "Статус", list(DEAL_STATUSES), initial.get("status", "новая"))
        form.add_entry("close_date", "Дата закрытия (ГГГГ-ММ-ДД)", initial.get("close_date") or "")
        form.add_text("notes", "Заметки", initial.get("notes", ""))

        def save() -> None:
            title = form.vars["title"].get().strip()
            if not title:
                messagebox.showwarning("Сделка", "Укажите название.", parent=form)
                return
            try:
                amount = float(form.vars["amount"].get().strip().replace(" ", "").replace(",", "."))
            except ValueError:
                messagebox.showwarning("Сделка", "Сумма должна быть числом.", parent=form)
                return
            if amount < 0:
                messagebox.showwarning("Сделка", "Сумма не может быть отрицательной.", parent=form)
                return
            try:
                close_date = parse_date(form.vars["close_date"].get())
            except ValueError:
                messagebox.showwarning("Сделка", "Дата закрытия в формате ГГГГ-ММ-ДД.", parent=form)
                return
            form.result = {
                "title": title,
                "client_id": choice_id(form.vars["client"].get()),
                "amount": amount,
                "status": form.vars["status"].get(),
                "close_date": close_date,
                "notes": form.text("notes"),
            }
            form.destroy()

        return form.finish(save)

    def add_row(self) -> None:
        payload = self.payload_form(None)
        if payload is None:
            return
        try:
            self.api.request("POST", "/deals", payload)
        except ApiError as error:
            messagebox.showerror("Сделка", str(error), parent=self)
            return
        self.reload()

    def edit_selected(self) -> None:
        row = self.require_current()
        if row is None:
            return
        payload = self.payload_form(row)
        if payload is None:
            return
        try:
            self.api.request("PUT", f"/deals/{row['id']}", payload)
        except ApiError as error:
            messagebox.showerror("Сделка", str(error), parent=self)
            return
        self.reload()

    def delete_selected(self) -> None:
        row = self.require_current()
        if row is None:
            return
        if not messagebox.askyesno("Удаление", f"Удалить сделку «{row['title']}»?", parent=self):
            return
        try:
            self.api.request("DELETE", f"/deals/{row['id']}")
        except ApiError as error:
            messagebox.showerror("Сделка", str(error), parent=self)
            return
        self.reload()


class TasksWindow(TableWindow):
    kind = "tasks"
    window_title = "Управление задачами"
    columns = (
        ("id", "ID", 60),
        ("title", "Название", 220),
        ("client", "Клиент", 160),
        ("deal", "Сделка", 180),
        ("due_date", "Срок", 110),
        ("status", "Статус", 130),
    )

    def filter_values(self) -> tuple[str, ...]:
        return ("все", "выполненные", "невыполненные")

    def extra_buttons(self, buttons: ttk.Frame) -> None:
        self.done_button = ttk.Button(buttons, text="Выполнить", command=self.toggle_done)
        self.done_button.pack(side="left", padx=4)

    def on_select(self, _event=None) -> None:
        row = self.current()
        if row is None:
            return
        self.done_button.configure(text="Снять выполнение" if row["is_done"] else "Выполнить")

    def fetch(self) -> list[dict]:
        done = {"выполненные": True, "невыполненные": False}.get(self.filter_var.get())
        params = {"q": self.search_var.get()}
        if done is not None:
            params["done"] = "true" if done else "false"
        return self.api.request("GET", "/tasks", params=params)

    def row_values(self, row: dict) -> tuple:
        return (
            row["id"],
            row["title"],
            row.get("client_name") or "",
            row.get("deal_title") or "",
            row.get("due_date") or "",
            "выполнена" if row["is_done"] else "не выполнена",
        )

    def payload_form(self, initial: dict | None) -> dict | None:
        initial = initial or {}
        try:
            clients = self.api.request("GET", "/clients")
            deals = self.api.request("GET", "/deals")
        except ApiError as error:
            messagebox.showerror("Задача", str(error), parent=self)
            return None
        client_options, client_labels = linked_options(clients, "name")
        deal_options, deal_labels = linked_options(deals, "title")
        form = Form(self, "Задача")
        form.add_entry("title", "Название", initial.get("title", ""))
        form.add_text("description", "Описание", initial.get("description", ""))
        form.add_combo(
            "client",
            "Клиент",
            client_options,
            selected_label(client_labels, initial.get("client_id")),
        )
        form.add_combo(
            "deal",
            "Сделка",
            deal_options,
            selected_label(deal_labels, initial.get("deal_id")),
        )
        form.add_entry("due_date", "Срок (ГГГГ-ММ-ДД)", initial.get("due_date") or "")
        form.add_check("is_done", "Выполнена", bool(initial.get("is_done")))

        def save() -> None:
            title = form.vars["title"].get().strip()
            if not title:
                messagebox.showwarning("Задача", "Укажите название.", parent=form)
                return
            try:
                due_date = parse_date(form.vars["due_date"].get())
            except ValueError:
                messagebox.showwarning("Задача", "Срок в формате ГГГГ-ММ-ДД.", parent=form)
                return
            form.result = {
                "title": title,
                "description": form.text("description"),
                "client_id": choice_id(form.vars["client"].get()),
                "deal_id": choice_id(form.vars["deal"].get()),
                "due_date": due_date,
                "is_done": bool(form.vars["is_done"].get()),
            }
            form.destroy()

        return form.finish(save)

    def add_row(self) -> None:
        payload = self.payload_form(None)
        if payload is None:
            return
        try:
            self.api.request("POST", "/tasks", payload)
        except ApiError as error:
            messagebox.showerror("Задача", str(error), parent=self)
            return
        self.reload()

    def edit_selected(self) -> None:
        row = self.require_current()
        if row is None:
            return
        payload = self.payload_form(row)
        if payload is None:
            return
        try:
            self.api.request("PUT", f"/tasks/{row['id']}", payload)
        except ApiError as error:
            messagebox.showerror("Задача", str(error), parent=self)
            return
        self.reload()

    def delete_selected(self) -> None:
        row = self.require_current()
        if row is None:
            return
        if not messagebox.askyesno("Удаление", f"Удалить задачу «{row['title']}»?", parent=self):
            return
        try:
            self.api.request("DELETE", f"/tasks/{row['id']}")
        except ApiError as error:
            messagebox.showerror("Задача", str(error), parent=self)
            return
        self.reload()

    def toggle_done(self) -> None:
        row = self.require_current()
        if row is None:
            return
        action = "undone" if row["is_done"] else "done"
        try:
            self.api.request("POST", f"/tasks/{row['id']}/{action}")
        except ApiError as error:
            messagebox.showerror("Задача", str(error), parent=self)
            return
        self.reload()


class SettingsWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Настройки Google")
        self.resizable(False, False)
        self.transient(master)
        settings = load_settings()
        self.secret = tk.StringVar(value=str(settings.client_secret))
        self.folder = tk.StringVar(value=settings.folder_id)

        frame = ttk.Frame(self, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="JSON клиента OAuth").grid(row=0, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.secret, width=62).grid(row=1, column=0, padx=(0, 8), pady=4)
        ttk.Button(frame, text="Обзор", command=self.browse).grid(row=1, column=1, pady=4)

        ttk.Label(frame, text="ID папки Google Drive").grid(row=2, column=0, sticky="w", pady=(8, 0))
        folder_row = ttk.Frame(frame)
        folder_row.grid(row=3, column=0, columnspan=2, sticky="we", pady=4)
        self.folder_entry = ttk.Entry(folder_row, textvariable=self.folder, width=52)
        self.folder_entry.pack(side="left")
        ttk.Button(folder_row, text="Вставить", command=self.paste_folder).pack(side="left", padx=8)
        self.folder_entry.bind("<Control-v>", self.paste_event)
        self.folder_entry.bind("<Control-V>", self.paste_event)

        ttk.Label(
            frame,
            text="Пути сохраняются в config/google_settings.txt и подставляются при следующем запуске.",
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 4))

        buttons = ttk.Frame(frame)
        buttons.grid(row=5, column=0, columnspan=2, pady=8)
        ttk.Button(buttons, text="Сохранить", command=self.save).pack(side="left", padx=6)
        ttk.Button(buttons, text="Закрыть", command=self.destroy).pack(side="left", padx=6)

    def browse(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self,
            title="Файл client_secret",
            filetypes=(("JSON", "*.json"), ("Все файлы", "*.*")),
        )
        if selected:
            self.secret.set(selected)

    def paste_event(self, _event=None):
        self.paste_folder()
        return "break"

    def paste_folder(self) -> None:
        try:
            text = self.clipboard_get().strip()
        except tk.TclError:
            messagebox.showwarning("Буфер", "Буфер обмена пуст.", parent=self)
            return
        self.folder.set(text)

    def save(self) -> None:
        path = Path(self.secret.get().strip())
        folder_id = self.folder.get().strip()
        if not path.exists():
            messagebox.showerror("Настройки", "Файл JSON не найден.", parent=self)
            return
        if not folder_id:
            messagebox.showerror("Настройки", "Укажите ID папки.", parent=self)
            return
        save_settings(path, folder_id)
        messagebox.showinfo("Настройки", "Сохранено.", parent=self)
        self.destroy()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Мини-CRM")
        self.geometry("460x280")
        self.resizable(False, False)
        self.api = ApiClient()
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Мини-CRM", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Клиенты, сделки и задачи. Отчёты уходят в Google Drive.").pack(
            anchor="w", pady=(0, 12)
        )
        ttk.Button(frame, text="Управление клиентами", command=lambda: ClientsWindow(self, self.api)).pack(
            fill="x", pady=3
        )
        ttk.Button(frame, text="Управление сделками", command=lambda: DealsWindow(self, self.api)).pack(
            fill="x", pady=3
        )
        ttk.Button(frame, text="Управление задачами", command=lambda: TasksWindow(self, self.api)).pack(
            fill="x", pady=3
        )
        ttk.Button(frame, text="Настройки Google", command=lambda: SettingsWindow(self)).pack(
            fill="x", pady=(12, 3)
        )
        self.status = tk.StringVar()
        ttk.Label(frame, textvariable=self.status).pack(anchor="w", pady=(12, 0))
        self.refresh_status()

    def refresh_status(self) -> None:
        if self.api.healthy():
            self.status.set("API доступен на http://127.0.0.1:8000")
        else:
            self.status.set("API не запущен. Выполните docker compose up -d")


def main() -> None:
    app = App()
    app.mainloop()
