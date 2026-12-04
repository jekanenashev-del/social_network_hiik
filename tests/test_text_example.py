from sqlalchemy.orm import Session

from app.models import Message, User
from examples.text_db_function import make_engine, unread_via_function, unread_via_raw_sql


def test_text_function_and_raw_sql_agree():
    engine = make_engine()
    with Session(engine) as s:
        a, b = User(username="alice"), User(username="bob")
        s.add_all([a, b]); s.commit()
        s.add_all([Message(sender_id=a.id, recipient_id=b.id, body=f"m{i}") for i in range(3)])
        s.commit()
        assert unread_via_function(s, b.id) == unread_via_raw_sql(s, b.id) == 3
        assert unread_via_function(s, a.id) == 0
