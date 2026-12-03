"""Справочники и рабочие соединения SQLite."""
import sqlite3
from pathlib import Path
from flask import abort, current_app, g

CATEGORIES = {
    "BAS": ("Бассейны", "Длина чаши", "м"),
    "DET_S": ("Детские сады", "Вместимость", "мест"),
    "MAG": ("Магазины", "Торговая площадь", "м²"),
    "POLIK": ("Поликлиники", "Мощность", "пос./смену"),
}
FIELDS = {"NAME": "Наименование", "ADRES": "Адрес", "USLOVIA": "Условия",
          "SIZE": "Размер", "DIRECTOR": "Руководитель", "TEL": "Телефон"}
SQL = Path(__file__).resolve().parents[1] / "sql"


def connection():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.create_function("fold", 1, str.casefold)
    return g.db


def initialize():
    db = connection()
    # Проверка версии и первичное заполнение защищены одной блокировкой.
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            for filename in ("schema.sql", "seed.sql"):
                block = ""
                for line in (SQL / filename).read_text(encoding="utf-8").splitlines(True):
                    block += line
                    if sqlite3.complete_statement(block):
                        db.execute(block)
                        block = ""
            db.execute("PRAGMA user_version = 1")


def close(_error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def table(key):
    # Идентификатор подставляется в SQL только после сверки со справочником.
    if key not in CATEGORIES:
        abort(404)
    return key


def records(key, query=""):
    sql = f"SELECT * FROM {table(key)}"
    params = ()
    if query:
        # SQLite NOCASE не учитывает регистр кириллицы. Подстрока здесь буквальная.
        sql += " WHERE instr(fold(NAME), ?) > 0 OR instr(fold(ADRES), ?) > 0"
        params = (query.casefold(), query.casefold())
    return connection().execute(sql + " ORDER BY ID", params).fetchall()

