"""Сопоставление двух ответов на одном наборе записей."""
import importlib.util
import sqlite3
import tempfile
from pathlib import Path

ROOT = Path(__file__).parent
for model in ("sol", "astra"):
    spec = importlib.util.spec_from_file_location(model, ROOT / model / "app.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "registry.db"
        client = module.create_app(path).test_client()
        assert client.get("/").status_code == 200
        sol = model == "sol"
        token = {}
        if not sol:
            with client.session_transaction() as state:
                token = {"token": state["token"]}
        for key in ("BAS", "MAG"):
            item = dict(NAME=key+"-test", ADRES="ул. Лесная", USLOVIA="ежедневно",
                        SIZE="25", DIRECTOR="Иванова А. В.", TEL="+7 (000) 000-00-00", **token)
            route = "/category/" if sol else "/directory/"
            result = client.post(route+key+"/add",data=item,follow_redirects=True)
            assert result.status_code == 200
        if sol:
            pair = client.get("/?category=BAS&category=MAG")
            excess = client.get("/?category=BAS&category=MAG&category=POLIK")
            url = "/category/BAS/print?category=BAS&category=MAG&preview=1&numbered=1"
            drop = "/category/BAS/1/delete"
        else:
            pair = client.post("/directory/BAS/selection", data=dict(marked=["BAS","MAG"],**token),follow_redirects=True)
            excess = client.post("/directory/BAS/selection", data=dict(marked=["BAS","MAG","POLIK"],**token),follow_redirects=True)
            url = "/directory/BAS/print?preview=on&numbers=on"
            drop = "/directory/BAS/delete/1"
        # Обе модели ставят отметку в ссылке навигации. Просто искать
        # звёздочки нельзя: они встречаются и в поясняющем тексте Astra.
        pair_html = pair.get_data(as_text=True)
        for label in ("Бассейны", "Магазины"):
            assert f">{label} **</a>" in pair_html
        for label in ("Детские сады", "Поликлиники"):
            assert f">{label} **</a>" not in pair_html
        assert "не более двух" in excess.get_data(as_text=True)
        page = client.get(url).get_data(as_text=True)
        both = all(k+"-test" in page for k in ("BAS","MAG"))
        assert "BAS-test" in page and "№" in page
        client.post(drop,data=token)
        with sqlite3.connect(path) as db:
            assert db.execute("SELECT COUNT(*) FROM BAS").fetchone()[0] == 0
            assert db.execute("SELECT COUNT(*) FROM MAG").fetchone()[0] == 1
        client.post(route+"MAG/clear",data=token)
        with sqlite3.connect(path) as db:
            assert db.execute("SELECT COUNT(*) FROM MAG").fetchone()[0] == 0
        print(f"{model}: запуск, добавление, отметка пары, лимит, удаление, очистка — OK; обе категории в печати: {both}")

