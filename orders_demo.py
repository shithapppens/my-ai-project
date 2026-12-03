"""Исходный результат и отдельный контрольный опыт по части II."""
import sqlite3
from pathlib import Path

sql = Path(__file__).with_name("sql")
with sqlite3.connect(":memory:") as db:
    db.executescript((sql / "orders.sql").read_text(encoding="utf-8"))
    query = (sql / "query.sql").read_text(encoding="utf-8")
    print("Исходные заказы:", db.execute("SELECT COUNT(*) FROM Orders").fetchone()[0])
    print("Выбрано:", len(db.execute(query).fetchall()))
    db.execute("SAVEPOINT control")
    db.executemany("INSERT INTO Orders VALUES (?, ?, '2000-10-07', 2001, 1001)",
                   [(9001, 0), (9002, None), (9003, 25)])
    for number, amount, date, customer, seller in db.execute(query):
        print(number, "NULL" if amount is None else amount, date, customer, seller)
    db.execute("ROLLBACK TO control")
    db.execute("RELEASE control")
    print("После отката:", db.execute("SELECT COUNT(*) FROM Orders").fetchone()[0])

