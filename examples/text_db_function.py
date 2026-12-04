"""S1-MSG-02: вызов функции БД через session.execute(text(...)).

Запуск:  python -m examples.text_db_function
В SQLite «функцию БД» регистрируем из Python (create_function) — для демонстрации.
В PostgreSQL это была бы настоящая SQL-функция (см. docs/sqlalchemy_text.md).
"""
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import Message, User


def make_engine():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def _register(dbapi_conn, _):
        # аналог SQL-функции unread_count(user_id) -> int
        def unread_count(user_id: int) -> int:
            cur = dbapi_conn.execute(
                "SELECT COUNT(*) FROM messages WHERE recipient_id = ? AND is_read = 0",
                (user_id,),
            )
            return cur.fetchone()[0]

        dbapi_conn.create_function("unread_count", 1, unread_count)

    Base.metadata.create_all(engine)
    return engine


def unread_via_function(session: Session, user_id: int) -> int:
    # :uid — именованный параметр (безопасно, без f-строк!). scalar() — одно значение.
    return session.execute(text("SELECT unread_count(:uid)"), {"uid": user_id}).scalar_one()


def unread_via_raw_sql(session: Session, user_id: int) -> int:
    # Тот же результат обычным SQL-запросом через text()
    row = session.execute(
        text("SELECT COUNT(*) AS n FROM messages WHERE recipient_id = :uid AND is_read = 0"),
        {"uid": user_id},
    ).mappings().one()
    return row["n"]


if __name__ == "__main__":
    engine = make_engine()
    with Session(engine) as s:
        a, b = User(username="alice"), User(username="bob")
        s.add_all([a, b]); s.commit()
        s.add_all([Message(sender_id=a.id, recipient_id=b.id, body=f"m{i}") for i in range(3)])
        s.commit()
        print("function:", unread_via_function(s, b.id))   # 3
        print("raw sql :", unread_via_raw_sql(s, b.id))    # 3
