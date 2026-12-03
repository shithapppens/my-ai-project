"""Однофайловый прототип справочника «Социальные объекты»."""
import os
import sqlite3
from pathlib import Path

from flask import Flask, abort, g, redirect, render_template_string, request, url_for

CATEGORIES = {
    "BAS": "Бассейны",
    "DET_S": "Детские сады",
    "MAG": "Магазины",
    "POLIK": "Поликлиники",
}
FIELDS = {
    "NAME": "Название",
    "ADRES": "Адрес",
    "USLOVIA": "Условия",
    "SIZE": "Размер",
    "DIRECTOR": "Руководитель",
    "TEL": "Телефон",
}

STYLE = """
<style>
  :root { color-scheme: light; font-family: system-ui, sans-serif; color: #172f32;
          background: #f0f5f4; }
  body { margin: 0 auto; padding: 2rem 1rem; max-width: 76rem; }
  h1 { margin-top: 0; } h2 { margin: 0 0 1rem; }
  section, article { background: white; border: 1px solid #d6e5e2; border-radius: 12px;
                    padding: 1.15rem; margin-bottom: 1rem; }
  .row, nav { display: flex; flex-wrap: wrap; align-items: center; gap: .75rem; }
  nav { margin-bottom: 1rem; }
  .fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr));
            gap: 1rem; margin-bottom: 1rem; }
  .fields label { display: grid; gap: .25rem; }
  input:not([type=checkbox]) { min-width: 0; border: 1px solid #aebfbc; border-radius: 5px;
                                padding: .5rem; font: inherit; }
  button, .tab { font: inherit; background: #e4efed; color: #153838; padding: .4rem .7rem;
                 border: 1px solid #b9d1cc; border-radius: 6px; cursor: pointer; }
  .primary, .tab[aria-current] { background: #195451; border-color: #195451; color: white; }
  .tab { text-decoration: none; }
  .danger { color: #862820; background: #fff3f0; border-color: #e4c8c0; }
  .error { color: #862820; }
  .scroll { overflow-x: auto; margin-bottom: .8rem; }
  table { width: 100%; border-collapse: collapse; }
  th, td { padding: .5rem; border-bottom: 1px solid #d6e5e2; text-align: left;
           vertical-align: top; overflow-wrap: anywhere; }
  th { background: #f0f5f4; }
  @media print {
    :root { background: white; color: black; }
    body { max-width: none; padding: 0; }
    .screen { display: none; }
    article { border: 0; padding: 0; }
    tr { break-inside: avoid; }
    thead { display: table-header-group; }
  }
</style>
"""

INDEX = """
<!doctype html>
<html lang="ru">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Социальные объекты</title>{{ style|safe }}</head>
<body>
<h1>Социальные объекты</h1>
<section>
  <h2>Справочники</h2>
  <form method="get" class="row">
    {% for code, label in categories.items() %}
    <label><input type="checkbox" name="category" value="{{ code }}"
      {% if code in selected %}checked{% endif %}>
      {{ label }} ({{ code }}){% if code in selected %} <strong>**</strong>{% endif %}</label>
    {% endfor %}
    <button class="primary">Применить выбор</button>
    <span>Выберите до двух справочников.</span>
  </form>
  {% if error %}<p role="alert" class="error">{{ error }}</p>{% endif %}
</section>
{% if active %}
<nav aria-label="Выбранные справочники">
  {% for code in selected %}
  <a class="tab" href="{{ url_for('index', category=selected, active=code) }}"
    {% if code == active %}aria-current="page"{% endif %}>{{ categories[code] }} **</a>
  {% endfor %}
</nav>
<section>
  <h2>{{ categories[active] }} ({{ active }})</h2>
  {% if records %}
  <div class="scroll"><table>
    <thead><tr>{% for field, label in fields.items() %}<th scope="col">{{ label }}</th>{% endfor %}
    <th scope="col">Действие</th></tr></thead>
    <tbody>{% for record in records %}
    <tr>{% for field in fields %}<td>{{ record[field] }}</td>{% endfor %}
      <td><form method="post" action="{{ url_for('delete_record', code=active, record_id=record.id, category=selected) }}">
        <button class="danger" aria-label="Удалить: {{ record.NAME }}">Удалить</button>
      </form></td></tr>
    {% endfor %}</tbody>
  </table></div>
  <form method="post" action="{{ url_for('clear_category', code=active, category=selected) }}"
        onsubmit="return confirm('Удалить все записи открытого справочника?')">
    <button class="danger">Очистить открытый справочник</button>
  </form>
  {% else %}<p>В справочнике пока нет записей.</p>{% endif %}
</section>
<section>
  <h2>Добавить запись</h2>
  <form method="post" action="{{ url_for('add_record', code=active, category=selected) }}">
    <div class="fields">{% for field, label in fields.items() %}
      <label>{{ label }}
        <input name="{{ field }}" value="{{ values.get(field, '') }}"
          {% if field == 'NAME' %}required{% endif %}
          {% if field == 'TEL' %}type="tel"{% endif %}>
      </label>
    {% endfor %}</div>
    <button class="primary">Добавить</button>
  </form>
</section>
<section>
  <h2>Печать открытого справочника</h2>
  <form method="get" action="{{ url_for('print_category', code=active) }}" class="row">
    {% for code in selected %}<input type="hidden" name="category" value="{{ code }}">{% endfor %}
    <label><input type="checkbox" name="preview" value="1" checked> Предварительный просмотр</label>
    <label><input type="checkbox" name="numbered" value="1"> Нумеровать записи</label>
    <button>Открыть печатный вид</button>
  </form>
</section>
{% endif %}
</body></html>
"""

PRINT = """
<!doctype html>
<html lang="ru">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Печать · {{ categories[code] }}</title>{{ style|safe }}</head>
<body>
<nav class="screen" aria-label="Действия печати">
  <a class="tab" href="{{ url_for('index', category=selected, active=code) }}">К справочнику</a>
  <button class="primary" type="button" onclick="window.print()">Печать</button>
</nav>
<article>
  <h1>{{ categories[code] }} ({{ code }})</h1>
  {% if records %}
  <table>
    <thead><tr>{% if numbered %}<th scope="col">№</th>{% endif %}
    {% for label in fields.values() %}<th scope="col">{{ label }}</th>{% endfor %}</tr></thead>
    <tbody>{% for record in records %}
    <tr>{% if numbered %}<td>{{ loop.index }}</td>{% endif %}
    {% for field in fields %}<td>{{ record[field] }}</td>{% endfor %}</tr>
    {% endfor %}</tbody>
  </table>
  {% else %}<p>В справочнике пока нет записей.</p>{% endif %}
</article>
{% if not preview %}<script>window.addEventListener('load', () => window.print());</script>{% endif %}
</body></html>
"""


def create_app(database=None):
    app = Flask(__name__)
    app.config["DATABASE"] = database or os.environ.get(
        "SOCIAL_OBJECTS_DB", Path(__file__).with_name("social_objects.sqlite3")
    )

    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    with app.app_context():
        db = get_db()
        for code in CATEGORIES:
            db.execute(f"""
                CREATE TABLE IF NOT EXISTS {code} (
                    id INTEGER PRIMARY KEY,
                    NAME TEXT NOT NULL,
                    ADRES TEXT NOT NULL,
                    USLOVIA TEXT NOT NULL,
                    SIZE TEXT NOT NULL,
                    DIRECTOR TEXT NOT NULL,
                    TEL TEXT NOT NULL
                )
            """)
        db.commit()

    def selection():
        return list(dict.fromkeys(
            code for code in request.args.getlist("category") if code in CATEGORIES
        ))

    def selected_for(code):
        selected = selection()
        if code not in selected:
            selected.insert(0, code)
        return selected[:2]

    def read_records(code):
        return get_db().execute(f"SELECT * FROM {code} ORDER BY id").fetchall()

    def render_index(selected, active=None, error=None, values=None, status=200):
        return render_template_string(
            INDEX, style=STYLE, categories=CATEGORIES, fields=FIELDS,
            selected=selected, active=active, error=error, values=values or {},
            records=read_records(active) if active else [],
        ), status

    def redirect_to_category(code):
        return redirect(url_for("index", category=selected_for(code), active=code), code=303)

    @app.get("/")
    def index():
        selected = selection()
        if len(selected) > 2:
            return render_index([], error="Допустимо выбрать не более двух справочников.", status=400)
        active = request.args.get("active")
        if active not in selected:
            active = next(iter(selected), None)
        return render_index(selected, active)

    @app.post("/category/<code>/add")
    def add_record(code):
        if code not in CATEGORIES:
            abort(404)
        values = {field: request.form.get(field, "").strip() for field in FIELDS}
        if not values["NAME"]:
            return render_index(selected_for(code), code, "Укажите название.", values, 400)
        db = get_db()
        db.execute(
            f"INSERT INTO {code} (NAME, ADRES, USLOVIA, SIZE, DIRECTOR, TEL)"
            " VALUES (?, ?, ?, ?, ?, ?)", tuple(values.values())
        )
        db.commit()
        return redirect_to_category(code)

    @app.post("/category/<code>/<int:record_id>/delete")
    def delete_record(code, record_id):
        if code not in CATEGORIES:
            abort(404)
        db = get_db()
        db.execute(f"DELETE FROM {code} WHERE id = ?", (record_id,))
        db.commit()
        return redirect_to_category(code)

    @app.post("/category/<code>/clear")
    def clear_category(code):
        if code not in CATEGORIES:
            abort(404)
        db = get_db()
        db.execute(f"DELETE FROM {code}")
        db.commit()
        return redirect_to_category(code)

    @app.get("/category/<code>/print")
    def print_category(code):
        if code not in CATEGORIES:
            abort(404)
        return render_template_string(
            PRINT, style=STYLE, categories=CATEGORIES, fields=FIELDS,
            code=code, selected=selected_for(code), records=read_records(code),
            preview=request.args.get("preview") == "1",
            numbered=request.args.get("numbered") == "1",
        )

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1")
