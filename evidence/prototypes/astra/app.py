"""Социальные объекты. Запуск: python app.py [--temporary] [--port 5000]."""
import argparse
import os
import secrets
import sqlite3
import tempfile
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template_string, request, session, url_for

CATEGORIES = {"BAS": "Бассейны", "DET_S": "Детские сады", "MAG": "Магазины", "POLIK": "Поликлиники"}
FIELDS = {"NAME": "Название", "ADRES": "Адрес", "USLOVIA": "Условия", "SIZE": "Размер", "DIRECTOR": "Руководитель", "TEL": "Телефон"}
PAGE = """<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Социальные объекты</title>
<style>body{font:16px system-ui;color:#172d32;max-width:76rem;margin:auto;padding:2rem}table{border-collapse:collapse;width:100%}td,th{border:1px solid #bbb;padding:.45rem;text-align:left}nav,form.filters,.fields{display:flex;flex-wrap:wrap;gap:1rem;margin:1rem 0}fieldset{margin:1rem 0}input,button{font:inherit}button{cursor:pointer}label{display:inline-block}article{overflow:auto}@media print{.controls{display:none}body{padding:0}article{overflow:visible}tr{break-inside:avoid}}</style>
<h1>Социальные объекты</h1>
{% if not printing %}
<nav>{% for key,title in categories.items() %}<a href="{{ url_for('index', category=key) }}">{{ title }}{% if key in marked %} **{% endif %}</a>{% endfor %}</nav>
<form method="post" action="{{ url_for('select', category=active) }}"><input type="hidden" name="token" value="{{ token }}"><fieldset><legend>Категории для печати (до двух, отметка **)</legend>
{% for key,title in categories.items() %}<label><input type="checkbox" name="marked" value="{{ key }}" {% if key in marked %}checked{% endif %}>{{ title }}</label> {% endfor %}<button>Сохранить выбор</button></fieldset></form>
{% for message in get_flashed_messages() %}<p role="status">{{message}}</p>{% endfor %}
<form class="filters" action="{{url_for('report', category=active)}}" target="_blank"><label><input type="checkbox" name="preview" checked>Предварительный просмотр</label><label><input type="checkbox" name="numbers" checked>Нумерация</label><button>Открыть печатный вид</button></form>
{% else %}<div class="controls"><button onclick="window.print()">Печать</button></div>{% endif %}
{% for key,rows in groups %}<h2>{{ categories[key] }} <small>({{ key }})</small></h2>
{% if rows %}<article><table><thead><tr>{% if numbers %}<th>№</th>{% endif %}{% for label in fields.values() %}<th>{{label}}</th>{% endfor %}{% if not printing %}<th>Действие</th>{% endif %}</tr></thead><tbody>
{% for row in rows %}<tr>{% if numbers %}<td>{{loop.index}}</td>{% endif %}{% for f in fields %}<td>{{row[f]}}</td>{% endfor %}{% if not printing %}<td><form method="post" action="{{url_for('remove', category=key, rid=row['id'])}}"><input type="hidden" name="token" value="{{token}}"><button>Удалить</button></form></td>{% endif %}</tr>{% endfor %}</tbody></table></article>{% else %}<p>Записей пока нет.</p>{% endif %}{% endfor %}
{% if not printing %}<form method="post" action="{{url_for('add', category=active)}}"><input type="hidden" name="token" value="{{token}}"><fieldset><legend>Добавить запись</legend><div class="fields">{% for f,label in fields.items() %}<label>{{label}}<br><input name="{{f}}" {% if f=='NAME' %}required{% endif %}></label>{% endfor %}</div><button>Добавить</button></fieldset></form>
<form method="post" action="{{url_for('clear', category=active)}}" onsubmit="return confirm('Удалить все записи открытой категории?')"><input type="hidden" name="token" value="{{token}}"><button>Очистить категорию «{{categories[active]}}»</button></form>
{% elif immediate %}<script>window.addEventListener('load',()=>window.print())</script>{% endif %}</html>"""


def create_app(database=None):
    app = Flask(__name__)
    app.secret_key = os.getenv("SOCIAL_SECRET") or secrets.token_hex(32)
    location = database or os.getenv("SOCIAL_DB") or Path(__file__).with_name("social.sqlite3")

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(location)
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(error):
        connection = g.pop("db", None)
        if connection:
            connection.close()

    with app.app_context(), db() as con:
        for key in CATEGORIES:
            columns = ", ".join(f"{field} TEXT NOT NULL" for field in FIELDS)
            con.execute(f"CREATE TABLE IF NOT EXISTS {key} (id INTEGER PRIMARY KEY, {columns})")

    @app.before_request
    def validate_request():
        if request.view_args and request.view_args.get("category", "BAS") not in CATEGORIES:
            abort(404)
        if "token" not in session:
            session["token"] = secrets.token_urlsafe(24)
        if request.method == "POST" and request.form.get("token") != session["token"]:
            abort(400, "Обновите страницу и повторите действие.")

    def display(active, keys, printing=False):
        groups = [(key, db().execute(f"SELECT * FROM {key} ORDER BY id").fetchall()) for key in keys]
        return render_template_string(PAGE, groups=groups, active=active, fields=FIELDS,
                                      categories=CATEGORIES, marked=session.get("marked", []),
                                      token=session["token"], printing=printing,
                                      numbers="numbers" in request.args, immediate="preview" not in request.args)

    @app.get("/")
    @app.get("/directory/<category>")
    def index(category="BAS"):
        return display(category, [category])

    @app.post("/directory/<category>/selection")
    def select(category):
        chosen = list(dict.fromkeys(request.form.getlist("marked")))
        if len(chosen) > 2 or any(key not in CATEGORIES for key in chosen):
            flash("Выберите не более двух категорий из списка.")
        else:
            session["marked"] = chosen
        return redirect(url_for("index", category=category))

    @app.post("/directory/<category>/add")
    def add(category):
        values = [request.form.get(f, "").strip() for f in FIELDS]
        if values[0]:
            placeholders = ",".join("?" for _ in values)
            with db() as con:
                con.execute(f"INSERT INTO {category} ({','.join(FIELDS)}) VALUES ({placeholders})", values)
        else:
            flash("Укажите название.")
        return redirect(url_for("index", category=category))

    @app.post("/directory/<category>/delete/<int:rid>")
    def remove(category, rid):
        with db() as con:
            con.execute(f"DELETE FROM {category} WHERE id=?", (rid,))
        return redirect(url_for("index", category=category))

    @app.post("/directory/<category>/clear")
    def clear(category):
        with db() as con:
            con.execute(f"DELETE FROM {category}")
        return redirect(url_for("index", category=category))

    @app.get("/directory/<category>/print")
    def report(category):
        return display(category, session.get("marked") or [category], printing=True)

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Справочники социальных объектов")
    parser.add_argument("--temporary", action="store_true", help="создать изолированную временную базу")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    if args.temporary:
        with tempfile.TemporaryDirectory() as directory:
            create_app(Path(directory) / "test.sqlite3").run(port=args.port)
    else:
        create_app().run(port=args.port)
