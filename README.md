# Социальные объекты

Учебная информационно-справочная система по варианту № 9. В главном меню откройте один из четырёх справочников. Чтобы напечатать два справочника вместе, отметьте их и нажмите «Сохранить выбор». В разделе «Печать» доступны общий отчёт и выгрузка CSV.

## Локальный запуск

Требуется Python 3.12. Выполняйте команды из каталога, содержащего app.py.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

В Windows используйте `.venv\Scripts\python.exe` вместо `.venv/bin/python`. В браузере откройте http://127.0.0.1:8080. Остановить локальный сервер можно клавишами Ctrl+C. Порт меняется переменной PORT. SQLite создаст data/social.sqlite3 при первом запуске и заполнит каждую категорию 20 вымышленными записями. Переменная SOCIAL_DB позволяет указать другое расположение файла.

## Docker

```sh
docker build -t social-objects:coursework .
docker run -d --name social-course -p 127.0.0.1:8080:8080 -v social-data:/data social-objects:coursework
```

Откройте http://127.0.0.1:8080. Команды `docker stop social-course` и `docker start social-course` останавливают и запускают контейнер. Именованный том social-data хранит базу отдельно от образа.

## Проверки и исходные материалы

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python orders_demo.py
.venv/bin/python evidence/prototypes/compare.py
```

В sql/ находятся схема, исходные данные справочников и отдельный запрос к таблице заказов. В evidence/prototypes/ сохранены общий промпт и два исходных ответа. Тесты работают на временных файлах. Краткое описание модулей приведено в AGENTS.md.

Команды, контрольные данные и ожидаемые результаты собраны в [материалах для проверки](evidence/README.md).

