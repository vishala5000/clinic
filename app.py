import os
import sys
import sqlite3
import shutil
import zipfile
import tempfile
import webbrowser
import html
import json
import hashlib
from pathlib import Path
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import ttk, messagebox, filedialog


APP_NAME = "Daily Expenses & Patient Manager"
APP_VERSION = "5.0.0"


# ============================================================
# SAFE APPLICATION DATA DIRECTORY
# ============================================================

def get_app_dir():
    candidates = []

    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        app_data = os.environ.get("APPDATA")

        if local_app_data:
            candidates.append(
                Path(local_app_data) / APP_NAME
            )

        if app_data:
            candidates.append(
                Path(app_data) / APP_NAME
            )

    try:
        candidates.append(
            Path(__file__).resolve().parent / "data"
        )
    except Exception:
        pass

    candidates.append(
        Path.cwd() / "data"
    )

    for folder in candidates:
        try:
            folder.mkdir(
                parents=True,
                exist_ok=True
            )

            test_file = folder / ".write_test"

            with open(
                str(test_file),
                "w",
                encoding="utf-8"
            ) as file:
                file.write("ok")

            try:
                test_file.unlink()
            except Exception:
                pass

            return folder

        except Exception:
            continue

    raise OSError(
        "Unable to create a writable application data folder."
    )


APP_DIR = get_app_dir()

DB_FILE = APP_DIR / "records.db"

BACKUP_DIR = APP_DIR / "backups"

PRINT_DIR = APP_DIR / "print_reports"

BACKUP_DIR.mkdir(
    parents=True,
    exist_ok=True
)

PRINT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# GENERAL HELPERS
# ============================================================

def now():
    return datetime.now()


def today():
    return now().strftime("%Y-%m-%d")


def current_time():
    return now().strftime("%I:%M:%S %p")


def display_date(value):
    try:
        return datetime.strptime(
            value,
            "%Y-%m-%d"
        ).strftime("%d-%m-%Y")
    except Exception:
        return value


def money(value):
    try:
        return "₹{:,.2f}".format(
            float(value)
        )
    except Exception:
        return "₹0.00"


def parse_amount(
    value,
    name,
    required=False
):
    text = str(value).strip()

    text = text.replace(
        "₹",
        ""
    )

    text = text.replace(
        ",",
        ""
    )

    if not text:

        if required:
            raise ValueError(
                name + " is required."
            )

        return 0.0

    try:
        result = float(text)
    except Exception:
        raise ValueError(
            name + " must be a valid number."
        )

    if result < 0:
        raise ValueError(
            name + " cannot be negative."
        )

    if result > 999999999999:
        raise ValueError(
            name + " is too large."
        )

    return round(
        result,
        2
    )


def valid_date(value):
    try:
        datetime.strptime(
            value.strip(),
            "%Y-%m-%d"
        )
        return True
    except Exception:
        return False


def valid_time(value):
    text = value.strip()

    if not text:
        return False

    formats = [
        "%I:%M:%S %p",
        "%I:%M %p",
        "%H:%M:%S",
        "%H:%M"
    ]

    for fmt in formats:
        try:
            datetime.strptime(
                text,
                fmt
            )
            return True
        except Exception:
            pass

    return False


def set_value(
    entry,
    value
):
    old_state = str(
        entry.cget("state")
    )

    if old_state == "readonly":
        entry.config(
            state="normal"
        )

    entry.delete(
        0,
        "end"
    )

    entry.insert(
        0,
        str(value)
    )

    if old_state == "readonly":
        entry.config(
            state="readonly"
        )


# ============================================================
# DATABASE
# ============================================================

def database():
    connection = sqlite3.connect(
        str(DB_FILE),
        timeout=30
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    connection.execute(
        "PRAGMA busy_timeout = 30000"
    )

    return connection


def get_table_columns(
    connection,
    table
):
    rows = connection.execute(
        "PRAGMA table_info(" + table + ")"
    ).fetchall()

    return {
        row["name"]
        for row in rows
    }


def ensure_column(
    connection,
    table,
    column,
    definition
):
    columns = get_table_columns(
        connection,
        table
    )

    if column not in columns:

        connection.execute(
            "ALTER TABLE " +
            table +
            " ADD COLUMN " +
            column +
            " " +
            definition
        )


def initialize_database():

    connection = database()

    try:

        connection.execute(
            "CREATE TABLE IF NOT EXISTS expenses ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "expense_name TEXT NOT NULL DEFAULT '',"
            "amount REAL NOT NULL DEFAULT 0,"
            "receiver_name TEXT NOT NULL DEFAULT '',"
            "expense_time TEXT NOT NULL DEFAULT '',"
            "expense_date TEXT NOT NULL DEFAULT ''"
            ")"
        )

        connection.execute(
            "CREATE TABLE IF NOT EXISTS patients ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "patient_name TEXT NOT NULL DEFAULT '',"
            "received_amount REAL NOT NULL DEFAULT 0,"
            "opd_amount REAL NOT NULL DEFAULT 0,"
            "given_amount REAL NOT NULL DEFAULT 0,"
            "balance_amount REAL NOT NULL DEFAULT 0,"
            "patient_time TEXT NOT NULL DEFAULT '',"
            "patient_date TEXT NOT NULL DEFAULT ''"
            ")"
        )

        expense_columns = [
            (
                "expense_name",
                "TEXT NOT NULL DEFAULT ''"
            ),
            (
                "amount",
                "REAL NOT NULL DEFAULT 0"
            ),
            (
                "receiver_name",
                "TEXT NOT NULL DEFAULT ''"
            ),
            (
                "expense_time",
                "TEXT NOT NULL DEFAULT ''"
            ),
            (
                "expense_date",
                "TEXT NOT NULL DEFAULT ''"
            )
        ]

        patient_columns = [
            (
                "patient_name",
                "TEXT NOT NULL DEFAULT ''"
            ),
            (
                "received_amount",
                "REAL NOT NULL DEFAULT 0"
            ),
            (
                "opd_amount",
                "REAL NOT NULL DEFAULT 0"
            ),
            (
                "given_amount",
                "REAL NOT NULL DEFAULT 0"
            ),
            (
                "balance_amount",
                "REAL NOT NULL DEFAULT 0"
            ),
            (
                "patient_time",
                "TEXT NOT NULL DEFAULT ''"
            ),
            (
                "patient_date",
                "TEXT NOT NULL DEFAULT ''"
            )
        ]

        for column, definition in expense_columns:

            ensure_column(
                connection,
                "expenses",
                column,
                definition
            )

        for column, definition in patient_columns:

            ensure_column(
                connection,
                "patients",
                column,
                definition
            )

        connection.execute(
            "CREATE INDEX IF NOT EXISTS "
            "idx_expenses_date "
            "ON expenses(expense_date)"
        )

        connection.execute(
            "CREATE INDEX IF NOT EXISTS "
            "idx_patients_date "
            "ON patients(patient_date)"
        )

        # Correct any old/wrong patient balances.
        connection.execute(
            "UPDATE patients SET "
            "balance_amount = ROUND("
            "COALESCE(received_amount, 0) "
            "- COALESCE(opd_amount, 0) "
            "- COALESCE(given_amount, 0), "
            "2)"
        )

        connection.commit()

    finally:

        connection.close()


# ============================================================
# MAIN APPLICATION
# ============================================================

class Application(tk.Tk):

    def __init__(self):

        super().__init__()

        self.title(
            APP_NAME +
            " v" +
            APP_VERSION
        )

        self.geometry(
            "1480x860"
        )

        self.minsize(
            1180,
            720
        )

        self.configure(
            bg="#eef2f7"
        )

        self.expense_id = None

        self.patient_id = None

        self.expense_search_job = None

        self.patient_search_job = None

        self.build_styles()

        self.build_menu()

        self.build_header()

        self.build_tabs()

        self.build_expenses()

        self.build_patients()

        self.refresh_expenses()

        self.refresh_patients()

        self.update_clock()

        self.bind(
            "<Control-s>",
            self.save_current
        )

        self.bind(
            "<Control-f>",
            self.focus_search
        )

        self.bind(
            "<Escape>",
            self.clear_current
        )

        self.protocol(
            "WM_DELETE_WINDOW",
            self.close_application
        )

    # ========================================================
    # STYLES
    # ========================================================

    def build_styles(self):

        style = ttk.Style(
            self
        )

        try:
            style.theme_use(
                "clam"
            )
        except Exception:
            pass

        style.configure(
            "TNotebook",
            background="#eef2f7",
            borderwidth=0
        )

        style.configure(
            "TNotebook.Tab",
            font=(
                "Segoe UI",
                11,
                "bold"
            ),
            padding=(
                28,
                11
            )
        )

        style.configure(
            "Treeview",
            font=(
                "Segoe UI",
                10
            ),
            rowheight=34
        )

        style.configure(
            "Treeview.Heading",
            font=(
                "Segoe UI",
                10,
                "bold"
            ),
            padding=7
        )

        style.configure(
            "TButton",
            font=(
                "Segoe UI",
                9,
                "bold"
            ),
            padding=(
                11,
                7
            )
        )

        style.configure(
            "TEntry",
            padding=6
        )

    # ========================================================
    # MENU
    # ========================================================

    def build_menu(self):

        menu = tk.Menu(
            self
        )

        file_menu = tk.Menu(
            menu,
            tearoff=False
        )

        file_menu.add_command(
            label="Complete Backup...",
            command=self.create_backup
        )

        file_menu.add_command(
            label="Restore Complete Backup...",
            command=self.restore_backup
        )

        file_menu.add_separator()

        file_menu.add_command(
            label="Open Data Folder",
            command=self.open_data_folder
        )

        file_menu.add_separator()

        file_menu.add_command(
            label="Exit",
            command=self.close_application
        )

        menu.add_cascade(
            label="File",
            menu=file_menu
        )

        help_menu = tk.Menu(
            menu,
            tearoff=False
        )

        help_menu.add_command(
            label="About",
            command=self.show_about
        )

        menu.add_cascade(
            label="Help",
            menu=help_menu
        )

        self.config(
            menu=menu
        )

    # ========================================================
    # HEADER
    # ========================================================

    def build_header(self):

        header = tk.Frame(
            self,
            bg="#17212b",
            height=82
        )

        header.pack(
            fill="x"
        )

        header.pack_propagate(
            False
        )

        tk.Label(
            header,
            text=APP_NAME,
            bg="#17212b",
            fg="white",
            font=(
                "Segoe UI",
                19,
                "bold"
            )
        ).place(
            x=22,
            y=9
        )

        tk.Label(
            header,
            text=(
                "Expenses  |  Patients  |  "
                "Date-wise Records  |  "
                "Print  |  Backup & Restore"
            ),
            bg="#17212b",
            fg="#d9e2ea",
            font=(
                "Segoe UI",
                9
            )
        ).place(
            x=24,
            y=48
        )

        self.clock_label = tk.Label(
            header,
            bg="#17212b",
            fg="white",
            font=(
                "Segoe UI",
                10,
                "bold"
            )
        )

        self.clock_label.pack(
            side="right",
            padx=25
        )

    def update_clock(self):

        self.clock_label.config(
            text=now().strftime(
                "%A   %d-%m-%Y   %I:%M:%S %p"
            )
        )

        # Automatically keep the time current
        # for NEW records only.
        if self.expense_id is None:
            set_value(
                self.expense_time,
                current_time()
            )

        if self.patient_id is None:
            set_value(
                self.patient_time,
                current_time()
            )

        self.after(
            1000,
            self.update_clock
        )

    # ========================================================
    # TABS
    # ========================================================

    def build_tabs(self):

        self.notebook = ttk.Notebook(
            self
        )

        self.notebook.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=12
        )

        self.expenses_tab = tk.Frame(
            self.notebook,
            bg="#eef2f7"
        )

        self.patients_tab = tk.Frame(
            self.notebook,
            bg="#eef2f7"
        )

        self.notebook.add(
            self.expenses_tab,
            text="  EXPENSES  "
        )

        self.notebook.add(
            self.patients_tab,
            text="  PATIENTS  "
        )

    # ========================================================
    # EXPENSE UI
    # ========================================================

    def build_expenses(self):

        form = tk.LabelFrame(
            self.expenses_tab,
            text=" Expense Entry ",
            bg="white",
            font=(
                "Segoe UI",
                11,
                "bold"
            ),
            padx=12,
            pady=10
        )

        form.pack(
            fill="x",
            padx=8,
            pady=(4, 5)
        )

        labels = [
            "Expense Name",
            "Amount",
            "Receiver Name",
            "Date",
            "Time"
        ]

        for index, label in enumerate(labels):

            tk.Label(
                form,
                text=label,
                bg="white",
                font=(
                    "Segoe UI",
                    9,
                    "bold"
                )
            ).grid(
                row=0,
                column=index,
                sticky="w",
                padx=5
            )

        self.expense_name = ttk.Entry(
            form,
            width=27
        )

        self.expense_amount = ttk.Entry(
            form,
            width=16
        )

        self.expense_receiver = ttk.Entry(
            form,
            width=27
        )

        self.expense_date = ttk.Entry(
            form,
            width=15
        )

        self.expense_time = ttk.Entry(
            form,
            width=17
        )

        widgets = [
            self.expense_name,
            self.expense_amount,
            self.expense_receiver,
            self.expense_date,
            self.expense_time
        ]

        for index, widget in enumerate(widgets):

            widget.grid(
                row=1,
                column=index,
                padx=5,
                pady=5
            )

        set_value(
            self.expense_date,
            today()
        )

        set_value(
            self.expense_time,
            current_time()
        )

        buttons = tk.Frame(
            form,
            bg="white"
        )

        buttons.grid(
            row=1,
            column=5,
            padx=12
        )

        ttk.Button(
            buttons,
            text="ADD",
            command=self.add_expense
        ).pack(
            side="left",
            padx=3
        )

        ttk.Button(
            buttons,
            text="UPDATE",
            command=self.update_expense
        ).pack(
            side="left",
            padx=3
        )

        ttk.Button(
            buttons,
            text="CLEAR",
            command=self.clear_expense
        ).pack(
            side="left",
            padx=3
        )

        # ----------------------------------------------------
        # EXPENSE TOOLBAR
        # ----------------------------------------------------

        toolbar = tk.Frame(
            self.expenses_tab,
            bg="#eef2f7"
        )

        toolbar.pack(
            fill="x",
            padx=8,
            pady=5
        )

        tk.Label(
            toolbar,
            text="VIEW DATE",
            bg="#eef2f7",
            font=(
                "Segoe UI",
                9,
                "bold"
            )
        ).pack(
            side="left",
            padx=(5, 4)
        )

        self.expense_view_date = ttk.Entry(
            toolbar,
            width=15
        )

        self.expense_view_date.pack(
            side="left",
            padx=3
        )

        set_value(
            self.expense_view_date,
            today()
        )

        ttk.Button(
            toolbar,
            text="◀",
            width=3,
            command=lambda:
            self.change_date(
                self.expense_view_date,
                -1,
                self.refresh_expenses
            )
        ).pack(
            side="left",
            padx=2
        )

        ttk.Button(
            toolbar,
            text="▶",
            width=3,
            command=lambda:
            self.change_date(
                self.expense_view_date,
                1,
                self.refresh_expenses
            )
        ).pack(
            side="left",
            padx=2
        )

        ttk.Button(
            toolbar,
            text="TODAY",
            command=lambda:
            self.set_today(
                self.expense_view_date,
                self.refresh_expenses
            )
        ).pack(
            side="left",
            padx=3
        )

        ttk.Button(
            toolbar,
            text="VIEW",
            command=self.refresh_expenses
        ).pack(
            side="left",
            padx=3
        )

        tk.Label(
            toolbar,
            text="SEARCH",
            bg="#eef2f7",
            font=(
                "Segoe UI",
                9,
                "bold"
            )
        ).pack(
            side="left",
            padx=(20, 4)
        )

        self.expense_search = ttk.Entry(
            toolbar,
            width=25
        )

        self.expense_search.pack(
            side="left",
            padx=3
        )

        self.expense_search.bind(
            "<KeyRelease>",
            self.expense_search_changed
        )

        # ONE PRINT BUTTON ONLY.
        ttk.Button(
            toolbar,
            text="PRINT DATE EXPENSES",
            command=self.print_expenses
        ).pack(
            side="left",
            padx=(18, 4)
        )

        ttk.Button(
            toolbar,
            text="DELETE SELECTED",
            command=self.delete_expense
        ).pack(
            side="left",
            padx=4
        )

        # ----------------------------------------------------
        # EXPENSE TABLE
        # ----------------------------------------------------

        table_frame = tk.Frame(
            self.expenses_tab,
            bg="white"
        )

        table_frame.pack(
            fill="both",
            expand=True,
            padx=8,
            pady=4
        )

        columns = (
            "id",
            "expense",
            "amount",
            "receiver",
            "time",
            "date"
        )

        self.expense_tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse"
        )

        headings = {
            "id": "ID",
            "expense": "Expense Name",
            "amount": "Amount",
            "receiver": "Receiver Name",
            "time": "Time",
            "date": "Date"
        }

        widths = {
            "id": 60,
            "expense": 320,
            "amount": 150,
            "receiver": 320,
            "time": 165,
            "date": 140
        }

        for column in columns:

            self.expense_tree.heading(
                column,
                text=headings[column]
            )

            self.expense_tree.column(
                column,
                width=widths[column],
                anchor="center"
            )

        self.expense_tree.column(
            "expense",
            anchor="w"
        )

        self.expense_tree.column(
            "receiver",
            anchor="w"
        )

        self.expense_tree.column(
            "amount",
            anchor="e"
        )

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.expense_tree.yview
        )

        self.expense_tree.configure(
            yscrollcommand=scrollbar.set
        )

        self.expense_tree.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar.pack(
            side="right",
            fill="y"
        )

        self.expense_tree.bind(
            "<<TreeviewSelect>>",
            self.select_expense
        )

        self.expense_status = tk.Label(
            self.expenses_tab,
            text="",
            bg="#17212b",
            fg="white",
            anchor="e",
            padx=15,
            font=(
                "Segoe UI",
                10,
                "bold"
            )
        )

        self.expense_status.pack(
            fill="x",
            padx=8,
            pady=(3, 8)
        )

    # ========================================================
    # EXPENSE OPERATIONS
    # ========================================================

    def get_expense_values(self):

        name = self.expense_name.get().strip()

        receiver = self.expense_receiver.get().strip()

        date_value = self.expense_date.get().strip()

        time_value = self.expense_time.get().strip()

        if not name:
            raise ValueError(
                "Expense Name is required."
            )

        expense_amount = parse_amount(
            self.expense_amount.get(),
            "Expense Amount",
            True
        )

        if not valid_date(
            date_value
        ):
            raise ValueError(
                "Expense Date must be YYYY-MM-DD."
            )

        if not valid_time(
            time_value
        ):
            raise ValueError(
                "Expense Time is invalid."
            )

        return (
            name,
            expense_amount,
            receiver,
            time_value,
            date_value
        )

    def add_expense(self):

        try:
            values = self.get_expense_values()

        except ValueError as error:

            messagebox.showwarning(
                "Invalid Expense",
                str(error)
            )

            return

        connection = database()

        try:

            connection.execute(
                "INSERT INTO expenses "
                "(expense_name, amount, receiver_name, "
                "expense_time, expense_date) "
                "VALUES (?, ?, ?, ?, ?)",
                values
            )

            connection.commit()

        finally:
            connection.close()

        set_value(
            self.expense_view_date,
            values[4]
        )

        self.clear_expense(
            refresh=False
        )

        self.refresh_expenses()

    def update_expense(self):

        if self.expense_id is None:

            messagebox.showwarning(
                "Select Expense",
                "Select an expense from the table first."
            )

            return

        try:
            values = self.get_expense_values()

        except ValueError as error:

            messagebox.showwarning(
                "Invalid Expense",
                str(error)
            )

            return

        connection = database()

        try:

            connection.execute(
                "UPDATE expenses SET "
                "expense_name=?, "
                "amount=?, "
                "receiver_name=?, "
                "expense_time=?, "
                "expense_date=? "
                "WHERE id=?",
                values + (
                    self.expense_id,
                )
            )

            connection.commit()

        finally:
            connection.close()

        set_value(
            self.expense_view_date,
            values[4]
        )

        self.clear_expense(
            refresh=False
        )

        self.refresh_expenses()

    def delete_expense(self):

        if self.expense_id is None:

            messagebox.showwarning(
                "Select Expense",
                "Select an expense first."
            )

            return

        answer = messagebox.askyesno(
            "Confirm Delete",
            "Delete the selected expense permanently?"
        )

        if not answer:
            return

        connection = database()

        try:

            connection.execute(
                "DELETE FROM expenses WHERE id=?",
                (
                    self.expense_id,
                )
            )

            connection.commit()

        finally:
            connection.close()

        self.clear_expense(
            refresh=False
        )

        self.refresh_expenses()

    def select_expense(
        self,
        event=None
    ):

        selected = self.expense_tree.selection()

        if not selected:
            return

        values = self.expense_tree.item(
            selected[0],
            "values"
        )

        if not values:
            return

        self.expense_id = int(
            values[0]
        )

        set_value(
            self.expense_name,
            values[1]
        )

        set_value(
            self.expense_amount,
            values[2]
        )

        set_value(
            self.expense_receiver,
            values[3]
        )

        set_value(
            self.expense_time,
            values[4]
        )

        try:

            date_value = datetime.strptime(
                values[5],
                "%d-%m-%Y"
            ).strftime(
                "%Y-%m-%d"
            )

        except Exception:

            date_value = values[5]

        set_value(
            self.expense_date,
            date_value
        )

    def clear_expense(
        self,
        refresh=True
    ):

        self.expense_id = None

        self.expense_name.delete(
            0,
            "end"
        )

        self.expense_amount.delete(
            0,
            "end"
        )

        self.expense_receiver.delete(
            0,
            "end"
        )

        set_value(
            self.expense_date,
            today()
        )

        set_value(
            self.expense_time,
            current_time()
        )

        for item in self.expense_tree.selection():

            self.expense_tree.selection_remove(
                item
            )

        if refresh:
            self.refresh_expenses()

    def expense_search_changed(
        self,
        event=None
    ):

        if self.expense_search_job:

            self.after_cancel(
                self.expense_search_job
            )

        self.expense_search_job = self.after(
            250,
            self.refresh_expenses
        )

    def refresh_expenses(self):

        date_value = self.expense_view_date.get().strip()

        if not valid_date(
            date_value
        ):

            self.expense_status.config(
                text="Invalid date. Use YYYY-MM-DD."
            )

            return

        search = self.expense_search.get().strip()

        for item in self.expense_tree.get_children():

            self.expense_tree.delete(
                item
            )

        connection = database()

        try:

            if search:

                rows = connection.execute(
                    "SELECT id, expense_name, amount, "
                    "receiver_name, expense_time, expense_date "
                    "FROM expenses "
                    "WHERE expense_date=? "
                    "AND (expense_name LIKE ? "
                    "OR receiver_name LIKE ?) "
                    "ORDER BY id ASC",
                    (
                        date_value,
                        "%" + search + "%",
                        "%" + search + "%"
                    )
                ).fetchall()

            else:

                rows = connection.execute(
                    "SELECT id, expense_name, amount, "
                    "receiver_name, expense_time, expense_date "
                    "FROM expenses "
                    "WHERE expense_date=? "
                    "ORDER BY id ASC",
                    (
                        date_value,
                    )
                ).fetchall()

        finally:
            connection.close()

        total = 0.0

        for row in rows:

            total += float(
                row["amount"]
            )

            self.expense_tree.insert(
                "",
                "end",
                values=(
                    row["id"],
                    row["expense_name"],
                    "{:.2f}".format(
                        row["amount"]
                    ),
                    row["receiver_name"],
                    row["expense_time"],
                    display_date(
                        row["expense_date"]
                    )
                )
            )

        self.expense_status.config(
            text=(
                "Date: {}   |   Records: {}   |   "
                "TOTAL EXPENSES: {}"
            ).format(
                display_date(date_value),
                len(rows),
                money(total)
            )
        )

    # ========================================================
    # PATIENT UI
    # ========================================================

    def build_patients(self):

        form = tk.LabelFrame(
            self.patients_tab,
            text=" Patient Entry ",
            bg="white",
            font=(
                "Segoe UI",
                11,
                "bold"
            ),
            padx=12,
            pady=10
        )

        form.pack(
            fill="x",
            padx=8,
            pady=(4, 5)
        )

        labels = [
            "Patient Name",
            "Received Amount",
            "OPD Amount",
            "Given Amount",
            "Balance Amount",
            "Date",
            "Time"
        ]

        for index, label in enumerate(labels):

            tk.Label(
                form,
                text=label,
                bg="white",
                font=(
                    "Segoe UI",
                    9,
                    "bold"
                )
            ).grid(
                row=0,
                column=index,
                sticky="w",
                padx=4
            )

        self.patient_name = ttk.Entry(
            form,
            width=24
        )

        self.received_amount = ttk.Entry(
            form,
            width=15
        )

        self.opd_amount = ttk.Entry(
            form,
            width=15
        )

        self.given_amount = ttk.Entry(
            form,
            width=15
        )

        self.balance_amount = ttk.Entry(
            form,
            width=15,
            state="readonly"
        )

        self.patient_date = ttk.Entry(
            form,
            width=15
        )

        self.patient_time = ttk.Entry(
            form,
            width=17
        )

        widgets = [
            self.patient_name,
            self.received_amount,
            self.opd_amount,
            self.given_amount,
            self.balance_amount,
            self.patient_date,
            self.patient_time
        ]

        for index, widget in enumerate(widgets):

            widget.grid(
                row=1,
                column=index,
                padx=4,
                pady=5
            )

        set_value(
            self.patient_date,
            today()
        )

        set_value(
            self.patient_time,
            current_time()
        )

        set_value(
            self.balance_amount,
            "0.00"
        )

        for widget in (
            self.received_amount,
            self.opd_amount,
            self.given_amount
        ):

            widget.bind(
                "<KeyRelease>",
                self.calculate_balance
            )

        buttons = tk.Frame(
            form,
            bg="white"
        )

        buttons.grid(
            row=2,
            column=0,
            columnspan=7,
            pady=(8, 0)
        )

        ttk.Button(
            buttons,
            text="ADD",
            command=self.add_patient
        ).pack(
            side="left",
            padx=3
        )

        ttk.Button(
            buttons,
            text="UPDATE",
            command=self.update_patient
        ).pack(
            side="left",
            padx=3
        )

        ttk.Button(
            buttons,
            text="CLEAR",
            command=self.clear_patient
        ).pack(
            side="left",
            padx=3
        )

        ttk.Button(
            buttons,
            text="DELETE SELECTED",
            command=self.delete_patient
        ).pack(
            side="left",
            padx=3
        )

        # ----------------------------------------------------
        # PATIENT TOOLBAR
        # ----------------------------------------------------

        toolbar = tk.Frame(
            self.patients_tab,
            bg="#eef2f7"
        )

        toolbar.pack(
            fill="x",
            padx=8,
            pady=5
        )

        tk.Label(
            toolbar,
            text="VIEW DATE",
            bg="#eef2f7",
            font=(
                "Segoe UI",
                9,
                "bold"
            )
        ).pack(
            side="left",
            padx=(5, 4)
        )

        self.patient_view_date = ttk.Entry(
            toolbar,
            width=15
        )

        self.patient_view_date.pack(
            side="left",
            padx=3
        )

        set_value(
            self.patient_view_date,
            today()
        )

        ttk.Button(
            toolbar,
            text="◀",
            width=3,
            command=lambda:
            self.change_date(
                self.patient_view_date,
                -1,
                self.refresh_patients
            )
        ).pack(
            side="left",
            padx=2
        )

        ttk.Button(
            toolbar,
            text="▶",
            width=3,
            command=lambda:
            self.change_date(
                self.patient_view_date,
                1,
                self.refresh_patients
            )
        ).pack(
            side="left",
            padx=2
        )

        ttk.Button(
            toolbar,
            text="TODAY",
            command=lambda:
            self.set_today(
                self.patient_view_date,
                self.refresh_patients
            )
        ).pack(
            side="left",
            padx=3
        )

        ttk.Button(
            toolbar,
            text="VIEW",
            command=self.refresh_patients
        ).pack(
            side="left",
            padx=3
        )

        tk.Label(
            toolbar,
            text="SEARCH",
            bg="#eef2f7",
            font=(
                "Segoe UI",
                9,
                "bold"
            )
        ).pack(
            side="left",
            padx=(20, 4)
        )

        self.patient_search = ttk.Entry(
            toolbar,
            width=28
        )

        self.patient_search.pack(
            side="left",
            padx=3
        )

        self.patient_search.bind(
            "<KeyRelease>",
            self.patient_search_changed
        )

        # ----------------------------------------------------
        # PATIENT TABLE
        # ----------------------------------------------------

        table_frame = tk.Frame(
            self.patients_tab,
            bg="white"
        )

        table_frame.pack(
            fill="both",
            expand=True,
            padx=8,
            pady=4
        )

        columns = (
            "id",
            "patient",
            "received",
            "opd",
            "given",
            "balance",
            "time",
            "date"
        )

        self.patient_tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse"
        )

        headings = {
            "id": "ID",
            "patient": "Patient Name",
            "received": "Received",
            "opd": "OPD",
            "given": "Given",
            "balance": "Balance",
            "time": "Time",
            "date": "Date"
        }

        widths = {
            "id": 55,
            "patient": 250,
            "received": 135,
            "opd": 125,
            "given": 125,
            "balance": 135,
            "time": 160,
            "date": 140
        }

        for column in columns:

            self.patient_tree.heading(
                column,
                text=headings[column]
            )

            self.patient_tree.column(
                column,
                width=widths[column],
                anchor="center"
            )

        self.patient_tree.column(
            "patient",
            anchor="w"
        )

        for column in (
            "received",
            "opd",
            "given",
            "balance"
        ):

            self.patient_tree.column(
                column,
                anchor="e"
            )

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.patient_tree.yview
        )

        self.patient_tree.configure(
            yscrollcommand=scrollbar.set
        )

        self.patient_tree.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar.pack(
            side="right",
            fill="y"
        )

        self.patient_tree.bind(
            "<<TreeviewSelect>>",
            self.select_patient
        )

        self.patient_status = tk.Label(
            self.patients_tab,
            text="",
            bg="#17212b",
            fg="white",
            anchor="e",
            padx=15,
            font=(
                "Segoe UI",
                10,
                "bold"
            )
        )

        self.patient_status.pack(
            fill="x",
            padx=8,
            pady=(3, 8)
        )

    # ========================================================
    # PATIENT BALANCE
    # ========================================================

    def calculate_balance(
        self,
        event=None
    ):

        try:
            received = parse_amount(
                self.received_amount.get(),
                "Received Amount"
            )
        except Exception:
            received = 0.0

        try:
            opd = parse_amount(
                self.opd_amount.get(),
                "OPD Amount"
            )
        except Exception:
            opd = 0.0

        try:
            given = parse_amount(
                self.given_amount.get(),
                "Given Amount"
            )
        except Exception:
            given = 0.0

        # CORRECT FORMULA:
        # RECEIVED - OPD - GIVEN
        balance = round(
            received
            - opd
            - given,
            2
        )

        set_value(
            self.balance_amount,
            "{:.2f}".format(
                balance
            )
        )

    def get_patient_values(self):

        name = self.patient_name.get().strip()

        if not name:
            raise ValueError(
                "Patient Name is required."
            )

        received = parse_amount(
            self.received_amount.get(),
            "Received Amount"
        )

        opd = parse_amount(
            self.opd_amount.get(),
            "OPD Amount"
        )

        given = parse_amount(
            self.given_amount.get(),
            "Given Amount"
        )

        date_value = self.patient_date.get().strip()

        time_value = self.patient_time.get().strip()

        if not valid_date(
            date_value
        ):
            raise ValueError(
                "Patient Date must be YYYY-MM-DD."
            )

        if not valid_time(
            time_value
        ):
            raise ValueError(
                "Patient Time is invalid."
            )

        # CORRECT FORMULA
        balance = round(
            received
            - opd
            - given,
            2
        )

        return (
            name,
            received,
            opd,
            given,
            balance,
            time_value,
            date_value
        )

    def add_patient(self):

        try:
            values = self.get_patient_values()

        except ValueError as error:

            messagebox.showwarning(
                "Invalid Patient",
                str(error)
            )

            return

        connection = database()

        try:

            connection.execute(
                "INSERT INTO patients "
                "(patient_name, received_amount, "
                "opd_amount, given_amount, "
                "balance_amount, patient_time, "
                "patient_date) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                values
            )

            connection.commit()

        finally:
            connection.close()

        set_value(
            self.patient_view_date,
            values[6]
        )

        self.clear_patient(
            refresh=False
        )

        self.refresh_patients()

    def update_patient(self):

        if self.patient_id is None:

            messagebox.showwarning(
                "Select Patient",
                "Select a patient from the table first."
            )

            return

        try:
            values = self.get_patient_values()

        except ValueError as error:

            messagebox.showwarning(
                "Invalid Patient",
                str(error)
            )

            return

        connection = database()

        try:

            connection.execute(
                "UPDATE patients SET "
                "patient_name=?, "
                "received_amount=?, "
                "opd_amount=?, "
                "given_amount=?, "
                "balance_amount=?, "
                "patient_time=?, "
                "patient_date=? "
                "WHERE id=?",
                values + (
                    self.patient_id,
                )
            )

            connection.commit()

        finally:
            connection.close()

        set_value(
            self.patient_view_date,
            values[6]
        )

        self.clear_patient(
            refresh=False
        )

        self.refresh_patients()

    def delete_patient(self):

        if self.patient_id is None:

            messagebox.showwarning(
                "Select Patient",
                "Select a patient first."
            )

            return

        answer = messagebox.askyesno(
            "Confirm Delete",
            "Delete the selected patient permanently?"
        )

        if not answer:
            return

        connection = database()

        try:

            connection.execute(
                "DELETE FROM patients WHERE id=?",
                (
                    self.patient_id,
                )
            )

            connection.commit()

        finally:
            connection.close()

        self.clear_patient(
            refresh=False
        )

        self.refresh_patients()

    def select_patient(
        self,
        event=None
    ):

        selected = self.patient_tree.selection()

        if not selected:
            return

        values = self.patient_tree.item(
            selected[0],
            "values"
        )

        if not values:
            return

        self.patient_id = int(
            values[0]
        )

        set_value(
            self.patient_name,
            values[1]
        )

        set_value(
            self.received_amount,
            values[2]
        )

        set_value(
            self.opd_amount,
            values[3]
        )

        set_value(
            self.given_amount,
            values[4]
        )

        # Recalculate rather than trusting old data.
        self.calculate_balance()

        set_value(
            self.patient_time,
            values[6]
        )

        try:

            date_value = datetime.strptime(
                values[7],
                "%d-%m-%Y"
            ).strftime(
                "%Y-%m-%d"
            )

        except Exception:

            date_value = values[7]

        set_value(
            self.patient_date,
            date_value
        )

    def clear_patient(
        self,
        refresh=True
    ):

        self.patient_id = None

        self.patient_name.delete(
            0,
            "end"
        )

        self.received_amount.delete(
            0,
            "end"
        )

        self.opd_amount.delete(
            0,
            "end"
        )

        self.given_amount.delete(
            0,
            "end"
        )

        set_value(
            self.balance_amount,
            "0.00"
        )

        set_value(
            self.patient_date,
            today()
        )

        set_value(
            self.patient_time,
            current_time()
        )

        for item in self.patient_tree.selection():

            self.patient_tree.selection_remove(
                item
            )

        if refresh:
            self.refresh_patients()

    def patient_search_changed(
        self,
        event=None
    ):

        if self.patient_search_job:

            self.after_cancel(
                self.patient_search_job
            )

        self.patient_search_job = self.after(
            250,
            self.refresh_patients
        )

    def refresh_patients(self):

        date_value = self.patient_view_date.get().strip()

        if not valid_date(
            date_value
        ):

            self.patient_status.config(
                text="Invalid date. Use YYYY-MM-DD."
            )

            return

        search = self.patient_search.get().strip()

        for item in self.patient_tree.get_children():

            self.patient_tree.delete(
                item
            )

        connection = database()

        try:

            if search:

                rows = connection.execute(
                    "SELECT id, patient_name, "
                    "received_amount, opd_amount, "
                    "given_amount, patient_time, "
                    "patient_date "
                    "FROM patients "
                    "WHERE patient_date=? "
                    "AND patient_name LIKE ? "
                    "ORDER BY id ASC",
                    (
                        date_value,
                        "%" + search + "%"
                    )
                ).fetchall()

            else:

                rows = connection.execute(
                    "SELECT id, patient_name, "
                    "received_amount, opd_amount, "
                    "given_amount, patient_time, "
                    "patient_date "
                    "FROM patients "
                    "WHERE patient_date=? "
                    "ORDER BY id ASC",
                    (
                        date_value,
                    )
                ).fetchall()

        finally:
            connection.close()

        received_total = 0.0

        opd_total = 0.0

        given_total = 0.0

        balance_total = 0.0

        for row in rows:

            received = float(
                row["received_amount"]
            )

            opd = float(
                row["opd_amount"]
            )

            given = float(
                row["given_amount"]
            )

            # ALWAYS calculate from source amounts.
            balance = round(
                received
                - opd
                - given,
                2
            )

            received_total += received

            opd_total += opd

            given_total += given

            balance_total += balance

            self.patient_tree.insert(
                "",
                "end",
                values=(
                    row["id"],
                    row["patient_name"],
                    "{:.2f}".format(
                        received
                    ),
                    "{:.2f}".format(
                        opd
                    ),
                    "{:.2f}".format(
                        given
                    ),
                    "{:.2f}".format(
                        balance
                    ),
                    row["patient_time"],
                    display_date(
                        row["patient_date"]
                    )
                )
            )

        self.patient_status.config(
            text=(
                "Date: {}   |   Records: {}   |   "
                "Received: {}   |   OPD: {}   |   "
                "Given: {}   |   BALANCE: {}"
            ).format(
                display_date(date_value),
                len(rows),
                money(received_total),
                money(opd_total),
                money(given_total),
                money(balance_total)
            )
        )

    # ========================================================
    # DATE CONTROLS
    # ========================================================

    def set_today(
        self,
        entry,
        callback
    ):

        set_value(
            entry,
            today()
        )

        callback()

    def change_date(
        self,
        entry,
        days,
        callback
    ):

        value = entry.get().strip()

        if not valid_date(
            value
        ):
            value = today()

        selected = datetime.strptime(
            value,
            "%Y-%m-%d"
        )

        selected += timedelta(
            days=days
        )

        set_value(
            entry,
            selected.strftime(
                "%Y-%m-%d"
            )
        )

        callback()

    # ========================================================
    # EXPENSE PRINTING
    # ========================================================

    def print_expenses(self):

        date_value = self.expense_view_date.get().strip()

        if not valid_date(
            date_value
        ):

            messagebox.showwarning(
                "Invalid Date",
                "Enter the date as YYYY-MM-DD."
            )

            return

        connection = database()

        try:

            rows = connection.execute(
                "SELECT expense_name, amount, "
                "receiver_name, expense_time "
                "FROM expenses "
                "WHERE expense_date=? "
                "ORDER BY id ASC",
                (
                    date_value,
                )
            ).fetchall()

        finally:
            connection.close()

        if not rows:

            messagebox.showinfo(
                "No Expenses",
                "There are no expenses for " +
                display_date(date_value) +
                "."
            )

            return

        total = sum(
            float(row["amount"])
            for row in rows
        )

        filename = (
            "Expenses_" +
            date_value.replace(
                "-",
                ""
            ) +
            ".html"
        )

        report_path = (
            PRINT_DIR /
            filename
        )

        report = self.build_print_html(
            date_value,
            rows,
            total
        )

        report_path.write_text(
            report,
            encoding="utf-8"
        )

        try:

            webbrowser.open(
                report_path.as_uri()
            )

        except Exception as error:

            messagebox.showerror(
                "Print Error",
                str(error)
            )

            return

        messagebox.showinfo(
            "Print Report",
            "The complete expense list for " +
            display_date(date_value) +
            " has been opened.\n\n"
            "Press Ctrl+P in the browser.\n\n"
            "Choose A4 or A3 and PORTRAIT."
        )

    def build_print_html(
        self,
        date_value,
        rows,
        total
    ):

        table_body = ""

        for number, row in enumerate(
            rows,
            1
        ):

            table_body += (
                "<tr>"
                "<td class='number'>" +
                str(number) +
                "</td>"
                "<td>" +
                html.escape(
                    str(row["expense_name"])
                ) +
                "</td>"
                "<td class='amount'>₹" +
                "{:,.2f}".format(
                    float(row["amount"])
                ) +
                "</td>"
                "<td>" +
                html.escape(
                    str(row["receiver_name"])
                ) +
                "</td>"
                "<td>" +
                html.escape(
                    str(row["expense_time"])
                ) +
                "</td>"
                "</tr>"
            )

        return (
            "<!DOCTYPE html>"
            "<html>"
            "<head>"
            "<meta charset='UTF-8'>"
            "<title>Expense Report</title>"
            "<style>"
            "@page{"
            "size:A4 portrait;"
            "margin:10mm;"
            "}"
            "*{"
            "box-sizing:border-box;"
            "}"
            "body{"
            "font-family:Arial,Helvetica,sans-serif;"
            "font-size:10pt;"
            "margin:0;"
            "color:#000;"
            "}"
            "h1{"
            "text-align:center;"
            "font-size:20px;"
            "margin:0 0 4px;"
            "}"
            ".date{"
            "text-align:center;"
            "margin-bottom:12px;"
            "}"
            "table{"
            "width:100%;"
            "border-collapse:collapse;"
            "table-layout:fixed;"
            "}"
            "thead{"
            "display:table-header-group;"
            "}"
            "tr{"
            "page-break-inside:avoid;"
            "}"
            "th,td{"
            "border:1px solid #000;"
            "padding:5px;"
            "line-height:1.15;"
            "word-wrap:break-word;"
            "}"
            "th{"
            "text-align:center;"
            "font-weight:bold;"
            "}"
            "th:nth-child(1){"
            "width:7%;"
            "}"
            "th:nth-child(2){"
            "width:34%;"
            "}"
            "th:nth-child(3){"
            "width:17%;"
            "}"
            "th:nth-child(4){"
            "width:27%;"
            "}"
            "th:nth-child(5){"
            "width:15%;"
            "}"
            ".number{"
            "text-align:center;"
            "}"
            ".amount{"
            "text-align:right;"
            "}"
            ".total{"
            "text-align:right;"
            "font-size:14px;"
            "font-weight:bold;"
            "margin-top:12px;"
            "}"
            ".footer{"
            "text-align:center;"
            "font-size:8px;"
            "margin-top:14px;"
            "}"
            "@media print{"
            "body{"
            "-webkit-print-color-adjust:exact;"
            "print-color-adjust:exact;"
            "}"
            "}"
            "</style>"
            "</head>"
            "<body>"
            "<h1>EXPENSE REPORT</h1>"
            "<div class='date'>"
            "Date: " +
            html.escape(
                display_date(date_value)
            ) +
            "</div>"
            "<table>"
            "<thead>"
            "<tr>"
            "<th>No.</th>"
            "<th>Expense Name</th>"
            "<th>Amount</th>"
            "<th>Receiver Name</th>"
            "<th>Time</th>"
            "</tr>"
            "</thead>"
            "<tbody>" +
            table_body +
            "</tbody>"
            "</table>"
            "<div class='total'>"
            "TOTAL EXPENSES: ₹" +
            "{:,.2f}".format(
                total
            ) +
            "</div>"
            "<div class='footer'>" +
            html.escape(
                APP_NAME
            ) +
            " | Generated " +
            now().strftime(
                "%d-%m-%Y %I:%M:%S %p"
            ) +
            "</div>"
            "</body>"
            "</html>"
        )

    # ========================================================
    # COMPLETE BACKUP
    # ========================================================

    def create_backup(self):

        target = filedialog.asksaveasfilename(
            title="Save Complete Backup",
            defaultextension=".zip",
            filetypes=[
                (
                    "Complete Backup",
                    "*.zip"
                )
            ],
            initialfile=(
                "Complete_Backup_" +
                now().strftime(
                    "%Y%m%d_%H%M%S"
                ) +
                ".zip"
            )
        )

        if not target:
            return

        try:

            connection = database()

            try:

                connection.execute(
                    "PRAGMA wal_checkpoint(FULL)"
                )

                connection.commit()

            finally:

                connection.close()

            digest = hashlib.sha256()

            with open(
                str(DB_FILE),
                "rb"
            ) as file:

                while True:

                    block = file.read(
                        1024 * 1024
                    )

                    if not block:
                        break

                    digest.update(
                        block
                    )

            metadata = {
                "application": APP_NAME,
                "version": APP_VERSION,
                "created": now().isoformat(),
                "database_sha256": digest.hexdigest()
            }

            with zipfile.ZipFile(
                target,
                "w",
                zipfile.ZIP_DEFLATED
            ) as archive:

                archive.write(
                    str(DB_FILE),
                    "records.db"
                )

                archive.writestr(
                    "backup_info.json",
                    json.dumps(
                        metadata,
                        indent=2
                    )
                )

            messagebox.showinfo(
                "Backup Complete",
                "Complete backup created successfully.\n\n" +
                target
            )

        except Exception as error:

            messagebox.showerror(
                "Backup Error",
                str(error)
            )

    # ========================================================
    # COMPLETE RESTORE
    # ========================================================

    def restore_backup(self):

        source = filedialog.askopenfilename(
            title="Select Complete Backup",
            filetypes=[
                (
                    "Complete Backup",
                    "*.zip"
                )
            ]
        )

        if not source:
            return

        answer = messagebox.askyesno(
            "Confirm Restore",
            "Restore this complete backup?\n\n"
            "Your current database will first be "
            "saved as a safety backup."
        )

        if not answer:
            return

        temporary_file = None

        try:

            with zipfile.ZipFile(
                source,
                "r"
            ) as archive:

                names = archive.namelist()

                if "records.db" not in names:

                    raise ValueError(
                        "Invalid backup: records.db is missing."
                    )

                fd, temp_name = tempfile.mkstemp(
                    prefix="restore_",
                    suffix=".db",
                    dir=str(APP_DIR)
                )

                os.close(fd)

                temporary_file = Path(
                    temp_name
                )

                with archive.open(
                    "records.db"
                ) as source_file:

                    with open(
                        str(temporary_file),
                        "wb"
                    ) as target_file:

                        shutil.copyfileobj(
                            source_file,
                            target_file
                        )

            # ------------------------------------------------
            # VALIDATE RESTORED DATABASE
            # ------------------------------------------------

            test_connection = sqlite3.connect(
                str(temporary_file)
            )

            try:

                result = test_connection.execute(
                    "PRAGMA integrity_check"
                ).fetchone()

                if (
                    not result
                    or
                    result[0] != "ok"
                ):

                    raise ValueError(
                        "Backup database failed integrity check."
                    )

                tables = {
                    row[0]
                    for row in test_connection.execute(
                        "SELECT name FROM sqlite_master "
                        "WHERE type='table'"
                    ).fetchall()
                }

                if (
                    "expenses" not in tables
                    or
                    "patients" not in tables
                ):

                    raise ValueError(
                        "Backup is missing required tables."
                    )

            finally:

                test_connection.close()

            # ------------------------------------------------
            # CREATE SAFETY COPY OF CURRENT DATABASE
            # ------------------------------------------------

            if DB_FILE.exists():

                safety_file = (
                    BACKUP_DIR /
                    (
                        "Before_Restore_" +
                        now().strftime(
                            "%Y%m%d_%H%M%S"
                        ) +
                        ".db"
                    )
                )

                shutil.copy2(
                    str(DB_FILE),
                    str(safety_file)
                )

            # ------------------------------------------------
            # RESTORE
            # ------------------------------------------------

            shutil.copy2(
                str(temporary_file),
                str(DB_FILE)
            )

            initialize_database()

            self.expense_id = None

            self.patient_id = None

            self.clear_expense(
                refresh=False
            )

            self.clear_patient(
                refresh=False
            )

            self.refresh_expenses()

            self.refresh_patients()

            messagebox.showinfo(
                "Restore Complete",
                "Complete backup restored successfully."
            )

        except Exception as error:

            messagebox.showerror(
                "Restore Error",
                str(error)
            )

        finally:

            if temporary_file:

                try:
                    temporary_file.unlink(
                        missing_ok=True
                    )
                except Exception:
                    pass

    # ========================================================
    # GENERAL CONTROLS
    # ========================================================

    def save_current(
        self,
        event=None
    ):

        current_tab = self.notebook.index(
            self.notebook.select()
        )

        if current_tab == 0:

            if self.expense_id:
                self.update_expense()
            else:
                self.add_expense()

        else:

            if self.patient_id:
                self.update_patient()
            else:
                self.add_patient()

    def clear_current(
        self,
        event=None
    ):

        current_tab = self.notebook.index(
            self.notebook.select()
        )

        if current_tab == 0:
            self.clear_expense()
        else:
            self.clear_patient()

    def focus_search(
        self,
        event=None
    ):

        current_tab = self.notebook.index(
            self.notebook.select()
        )

        if current_tab == 0:

            self.expense_search.focus_set()

        else:

            self.patient_search.focus_set()

    # ========================================================
    # OPEN DATA FOLDER
    # ========================================================

    def open_data_folder(self):

        try:

            if os.name == "nt":

                os.startfile(
                    str(APP_DIR)
                )

            else:

                webbrowser.open(
                    APP_DIR.as_uri()
                )

        except Exception as error:

            messagebox.showerror(
                "Error",
                str(error)
            )

    # ========================================================
    # ABOUT
    # ========================================================

    def show_about(self):

        messagebox.showinfo(
            "About",
            APP_NAME +
            "\nVersion " +
            APP_VERSION +
            "\n\n"
            "Permanent SQLite storage\n"
            "Date-wise Expenses\n"
            "Date-wise Patients\n"
            "Edit / Delete\n"
            "Automatic current time\n"
            "Correct patient balance\n"
            "Single expense print control\n"
            "A4 / A3 portrait print report\n"
            "Complete Backup / Restore\n\n"
            "Application data folder:\n" +
            str(APP_DIR)
        )

    # ========================================================
    # CLOSE
    # ========================================================

    def close_application(self):

        try:

            connection = database()

            connection.commit()

            connection.close()

        except Exception:
            pass

        self.destroy()


# ============================================================
# APPLICATION START
# ============================================================

def main():

    try:

        initialize_database()

        application = Application()

        application.mainloop()

    except Exception as error:

        root = tk.Tk()

        root.withdraw()

        messagebox.showerror(
            APP_NAME,
            "Application could not start.\n\n" +
            str(error)
        )

        root.destroy()


if __name__ == "__main__":
    main()