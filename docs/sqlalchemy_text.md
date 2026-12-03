# Конспект: SQLAlchemy `text()` (S1-MSG-02)

`text()` — способ выполнить «сырой» SQL (или вызвать функцию БД) через сессию, не описывая запрос в ORM.

```python
from sqlalchemy import text
result = session.execute(text("SELECT ... WHERE id = :id"), {"id": 5})
```

## Главное
1. **Параметры только через `:name`** + словарь вторым аргументом. Никаких f-строк и `%` — это защита от SQL-инъекций.
2. **Что вернётся:**
   - `.scalar_one()` — одно значение (первая колонка единственной строки);
   - `.scalar()` — первое значение или `None`;
   - `.mappings().all()` / `.mappings().one()` — строки как словари (`row["n"]`);
   - `.all()` / `.first()` — строки как кортежи (`row.n`, `row[0]`).
3. **Транзакция:** `execute` внутри текущей сессии; для записи нужен `session.commit()`. Для чтения коммит не нужен.
4. **Вызов функции БД:**
   - PostgreSQL, скалярная: `text("SELECT unread_count(:uid)")`
   - PostgreSQL, табличная: `text("SELECT * FROM get_dialogs(:uid)")`
   - процедура: `text("CALL mark_read(:uid, :peer)")`
5. **Типы результата** можно задать: `text(...).columns(n=Integer)`.
6. `text()` не знает о моделях — имена таблиц и колонок проверяйте сами; ORM-запрос надёжнее, `text()` берём, когда логика уже живёт в БД.

## Готовый пример
`examples/text_db_function.py` (запуск: `python -m examples.text_db_function`):
- `unread_via_function` — вызов функции БД;
- `unread_via_raw_sql` — тот же результат обычным SQL.

Проверка: `tests/test_text_example.py`.
