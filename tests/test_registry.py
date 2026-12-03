import csv
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from social import create_app
from social.db import CATEGORIES, FIELDS, SQL


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "registry.sqlite3"
        self.client = create_app(self.path).test_client()
        self.client.get("/")
        with self.client.session_transaction() as state:
            self.token = state["token"]

    def post(self, url, **data):
        return self.client.post(url, data=dict(token=self.token, **data), follow_redirects=True)

    def counts(self):
        with sqlite3.connect(self.path) as db:
            return [db.execute(f"SELECT COUNT(*) FROM {k}").fetchone()[0] for k in CATEGORIES]

    def test_seed_and_menu(self):
        self.assertEqual(self.counts(), [20]*4)
        for key in CATEGORIES:
            page = self.client.get("/directory/"+key).get_data(as_text=True)
            for item in ("Дополнение","Удаление","Очистка БД","Печать","Выход"):
                self.assertIn(item,page)

    def test_selection_limit_and_clear_choice(self):
        self.post("/selection",marked=["BAS","MAG"])
        self.post("/selection",marked=["BAS","DET_S","POLIK"])
        with self.client.session_transaction() as state:
            self.assertEqual(state["marked"],["BAS","MAG"])
        self.post("/selection")
        with self.client.session_transaction() as state:
            self.assertEqual(state["marked"],[])

    def test_add_and_delete(self):
        vals = dict(zip(FIELDS, ['Бассейн «Тест»','ул. Новая, 1','По записи','33','Тестов И. С.','+7 (000) 000-00-01']))
        self.assertEqual(self.post("/directory/BAS/add", **vals).status_code,200)
        with sqlite3.connect(self.path) as db:
            rid, size, tel = db.execute("SELECT ID,SIZE,TEL FROM BAS WHERE NAME=?", (vals["NAME"],)).fetchone()
        self.assertEqual((size,tel),(33,vals["TEL"]))
        self.client.get(f"/directory/BAS/delete/{rid}")
        self.assertEqual(self.counts(),[21,20,20,20])
        self.post(f"/directory/BAS/delete/{rid}")
        self.assertEqual(self.counts(),[20]*4)

    def test_invalid_size_and_empty_name(self):
        for name,size in [("Тест","0"),("Тест","1.5"),("","25"),("Тест","1000001")]:
            vals=dict.fromkeys(FIELDS,"текст")
            vals.update(NAME=name,SIZE=size)
            self.assertEqual(self.post("/directory/MAG/add",**vals).status_code,422)
        self.assertEqual(self.counts(),[20]*4)

    def test_clear_is_scoped_and_persistent(self):
        self.client.get("/directory/BAS/clear")
        self.assertEqual(self.counts(),[20]*4)
        self.post("/directory/BAS/clear")
        create_app(self.path)
        self.assertEqual(self.counts(),[0,20,20,20])

    def test_search_unicode_and_literals(self):
        for term in ("сЕвЕрНыЙ","лЕсНаЯ"):
            page=self.client.get("/directory/BAS",query_string={"q":term}).get_data(as_text=True)
            self.assertIn("Бассейн «Северный берег»",page)
        for term in ("несуществующий объект","%","_"):
            page=self.client.get("/directory/BAS",query_string={"q":term}).get_data(as_text=True)
            self.assertIn("Подходящих записей нет.",page)

    def test_print_single_and_pair(self):
        self.assertNotIn("Магазин «", self.client.get("/directory/BAS/report").get_data(as_text=True))
        self.post("/selection",marked=["BAS","MAG"])
        for preview in (False,True):
            for numbers in (False,True):
                args={k:"on" for k,v in (("numbers",numbers),("preview",preview)) if v}
                page=self.client.get("/directory/BAS/report",query_string=args).get_data(as_text=True)
                self.assertEqual(("<th>№</th>" in page),numbers)
                self.assertEqual(("window.addEventListener" in page),not preview)
                self.assertIn("Бассейн «",page)
                self.assertIn("Магазин «",page)

    def test_empty_section_in_paired_report(self):
        self.post("/selection", marked=["BAS", "MAG"])
        self.post("/directory/BAS/clear")
        for numbers in (False, True):
            args = {"preview": "on"}
            if numbers:
                args["numbers"] = "on"
            html = self.client.get("/directory/BAS/report", query_string=args).get_data(as_text=True)
            pool, shops = html.split("<section>")[1:]
            self.assertIn("В справочнике нет записей.", pool)
            self.assertIn(f'colspan="{7 if numbers else 6}"', pool)
            shop_rows = shops.split("<tbody>")[1].split("</tbody>")[0]
            self.assertEqual(shop_rows.count("<tr>"), 20)
            self.assertEqual('class="numbered"' in shops, numbers)
        self.assertIn('colspan="6"', self.client.get("/directory/BAS").get_data(as_text=True))
        self.assertIn('colspan="7"', self.client.get("/directory/BAS/delete").get_data(as_text=True))

    def test_csv_contents(self):
        self.post("/selection",marked=["DET_S","POLIK"])
        res=self.client.get("/directory/DET_S/export.csv")
        rows=list(csv.reader(io.StringIO(res.data.decode("utf-8-sig")),delimiter=";"))
        self.assertEqual(len(rows),41)
        self.assertEqual({r[0] for r in rows[1:]},{"Детские сады","Поликлиники"})
        self.assertEqual({r[-1] for r in rows[1:]},{"мест","пос./смену"})

    def test_end_and_unknown_category(self):
        self.post("/selection",marked=["MAG"])
        self.post("/end")
        with self.client.session_transaction() as state:
            self.assertNotIn("marked",state)
        self.assertEqual(self.client.get("/directory/NONE").status_code,404)

    def test_orders(self):
        with sqlite3.connect(":memory:") as db:
            db.executescript((SQL/"orders.sql").read_text(encoding="utf-8"))
            query=(SQL/"query.sql").read_text(encoding="utf-8")
            self.assertEqual(db.execute(query).fetchall(),[])
            db.executemany("INSERT INTO Orders VALUES (?,?,'2000-10-07',2001,1001)",[(9001,0),(9002,None),(9003,25)])
            self.assertEqual([r[0] for r in db.execute(query)], [9001,9002])

