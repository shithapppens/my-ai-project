"""Формы, переходы и формирование отчёта."""
import os
import secrets
import csv
import io
from pathlib import Path
from flask import Flask, Response, abort, flash, redirect, render_template, request, session, url_for
from .db import CATEGORIES, FIELDS, close, connection, initialize, records, table


def create_app(database=None):
    app = Flask(__name__)
    path = Path(database or os.getenv("SOCIAL_DB", "data/social.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    app.config.update(DATABASE=path, SECRET_KEY=os.getenv("SOCIAL_SECRET") or secrets.token_hex(32))
    app.teardown_appcontext(close)
    with app.app_context():
        initialize()

    @app.before_request
    def validate_request():
        if request.view_args and "key" in request.view_args:
            table(request.view_args["key"])
        session.setdefault("token", secrets.token_urlsafe(24))
        if request.method == "POST" and request.form.get("token") != session["token"]:
            abort(400, "Обновите страницу и повторите действие.")

    @app.context_processor
    def context():
        return dict(cats=CATEGORIES, fields=FIELDS, marked=session.get("marked", []),
                    token=session["token"])

    def back(key):
        return redirect(url_for("directory", key=key), code=303)

    @app.get("/")
    def home():
        counts = {k: connection().execute(f"SELECT COUNT(*) FROM {k}").fetchone()[0] for k in CATEGORIES}
        return render_template("home.html", counts=counts)

    @app.post("/selection")
    def select():
        chosen = list(dict.fromkeys(request.form.getlist("marked")))
        if len(chosen) > 2 or any(key not in CATEGORIES for key in chosen):
            flash("Можно отметить не более двух категорий. Предыдущий выбор сохранён.")
        else:
            session["marked"] = chosen
        return redirect(url_for("home"), code=303)

    @app.post("/end")
    def end():
        session.clear()
        session["token"] = secrets.token_urlsafe(24)
        return render_template("end.html")

    @app.get("/directory/<key>")
    def directory(key):
        query = request.args.get("q", "").strip()
        return render_template("directory.html", key=key, rows=records(key, query), query=query, remove=False)

    @app.route("/directory/<key>/add", methods=["GET","POST"])
    def add(key):
        values = {f: request.form.get(f, "").strip() for f in FIELDS}
        if request.method == "POST":
            error = None
            if not all(values.values()):
                error = "Заполните все шесть полей."
            elif any(len(v) > 240 for v in values.values()) or len(values["TEL"]) > 40:
                error = "Допускается до 240 символов в поле и до 40 в телефоне."
            elif not (values["SIZE"].isascii() and values["SIZE"].isdecimal()
                      and 0 < int(values["SIZE"]) <= 1000000):
                error = "Размер должен быть целым числом от 1 до 1 000 000."
            if error:
                return render_template("add.html", key=key, values=values, error=error), 422
            with connection() as db:
                db.execute(f"INSERT INTO {key} ({','.join(FIELDS)}) VALUES (?,?,?,?,?,?)",
                           tuple(values.values()))
            flash("Запись добавлена.")
            return back(key)
        return render_template("add.html", key=key, values=values)

    @app.get("/directory/<key>/delete")
    def choose_delete(key):
        return render_template("directory.html", key=key, rows=records(key), remove=True)

    @app.route("/directory/<key>/delete/<int:rid>", methods=["GET","POST"])
    def delete(key, rid):
        row = connection().execute(f"SELECT * FROM {key} WHERE ID=?", (rid,)).fetchone()
        if row is None:
            abort(404)
        if request.method == "POST":
            with connection() as db:
                db.execute(f"DELETE FROM {key} WHERE ID=?", (rid,))
            flash("Запись удалена.")
            return back(key)
        return render_template("confirm.html", key=key, row=row)

    @app.route("/directory/<key>/clear", methods=["GET","POST"])
    def clear(key):
        if request.method == "POST":
            with connection() as db:
                db.execute(f"DELETE FROM {key}")
            flash("Выбранный справочник очищен.")
            return back(key)
        return render_template("confirm.html", key=key, row=None)

    def report_keys(key):
        return session.get("marked") or [key]

    @app.get("/directory/<key>/export.csv")
    def export(key):
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(["Категория", *FIELDS.values(), "Единица размера"])
        for selected in report_keys(key):
            for row in records(selected):
                writer.writerow([CATEGORIES[selected][0], *[row[f] for f in FIELDS],
                                 CATEGORIES[selected][2]])
        return Response(stream.getvalue().encode("utf-8-sig"), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=social-objects.csv"})

    @app.get("/directory/<key>/print")
    def options(key):
        return render_template("options.html", key=key, keys=report_keys(key))

    @app.get("/directory/<key>/report")
    def report(key):
        groups = [(k, records(k)) for k in report_keys(key)]
        return render_template("report.html", key=key, groups=groups,
                               numbers="numbers" in request.args, preview="preview" in request.args)

    return app

