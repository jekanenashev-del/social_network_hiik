import pytest

from app.models import Message
from app.services import notification_service
from tests.conftest import auth


def send(client, sender, recipient, body="hi"):
    return client.post(
        "/messages",
        json={"recipient_id": recipient.id, "body": body},
        headers=auth(sender),
    )


# --- отправка -------------------------------------------------------------

def test_send_creates_message_and_notification(client, users, db):
    a, b = users["alice"], users["bob"]
    r = send(client, a, b, "  привет  ")
    assert r.status_code == 201
    data = r.json()
    assert data["body"] == "привет"
    assert data["sender_id"] == a.id and data["recipient_id"] == b.id
    assert data["is_read"] is False

    assert db.query(Message).count() == 1
    assert notification_service.SENT == [
        {"user_id": b.id, "actor_id": a.id, "kind": "message"}
    ]


def test_cannot_message_self(client, users):
    a = users["alice"]
    assert send(client, a, a).status_code == 400
    assert notification_service.SENT == []


def test_inactive_recipient_blocked(client, users, db):
    r = send(client, users["alice"], users["dave"])
    assert r.status_code == 400
    assert db.query(Message).count() == 0


def test_unknown_recipient_404(client, users):
    r = client.post(
        "/messages", json={"recipient_id": 9999, "body": "x"}, headers=auth(users["alice"])
    )
    assert r.status_code == 404


@pytest.mark.parametrize("body", ["", "   ", "x" * 2001])
def test_body_validation(client, users, body):
    assert send(client, users["alice"], users["bob"], body).status_code == 422


def test_body_max_length_ok(client, users):
    assert send(client, users["alice"], users["bob"], "x" * 2000).status_code == 201


def test_notification_failure_does_not_lose_message(client, users, db, monkeypatch):
    def boom(**_):
        raise RuntimeError("down")

    monkeypatch.setattr(notification_service, "notify", boom)
    assert send(client, users["alice"], users["bob"]).status_code == 201
    assert db.query(Message).count() == 1


def test_requires_auth(client, users):
    assert client.get("/messages", headers={"Accept": "application/json"}).status_code == 401


# --- прочитано / счётчики ---------------------------------------------------

def test_mark_read_decreases_counter(client, users):
    a, b = users["alice"], users["bob"]
    ids = [send(client, a, b, f"m{i}").json()["id"] for i in range(3)]

    assert client.get("/messages/unread-count", headers=auth(b)).json() == {"unread": 3}

    r = client.post(f"/messages/{a.id}/read", json={"message_ids": [ids[0]]}, headers=auth(b))
    assert r.status_code == 200
    assert r.json() == {"marked": 1, "unread_total": 2}

    r = client.post(f"/messages/{a.id}/read", headers=auth(b))
    assert r.json() == {"marked": 2, "unread_total": 0}
    assert client.get("/messages/unread-count", headers=auth(b)).json() == {"unread": 0}


def test_mark_read_foreign_messages_404(client, users):
    a, b, c = users["alice"], users["bob"], users["carol"]
    mid = send(client, a, b).json()["id"]
    # carol пытается пометить чужое сообщение
    r = client.post(f"/messages/{a.id}/read", json={"message_ids": [mid]}, headers=auth(c))
    assert r.status_code == 404
    # отправитель не может пометить своё исходящее прочитанным
    r = client.post(f"/messages/{b.id}/read", json={"message_ids": [mid]}, headers=auth(a))
    assert r.status_code == 404
    assert client.get("/messages/unread-count", headers=auth(b)).json() == {"unread": 1}


def test_list_counter_matches_navbar_counter(client, users):
    a, b, c = users["alice"], users["bob"], users["carol"]
    send(client, a, b, "1")
    send(client, a, b, "2")
    send(client, c, b, "3")

    dialogs = client.get("/messages", headers=auth(b)).json()
    total = client.get("/messages/unread-count", headers=auth(b)).json()["unread"]
    assert sum(d["unread_count"] for d in dialogs) == total == 3

    client.post(f"/messages/{a.id}/read", headers=auth(b))
    dialogs = client.get("/messages", headers=auth(b)).json()
    assert {d["peer"]["username"]: d["unread_count"] for d in dialogs} == {"alice": 0, "carol": 1}
    assert client.get("/messages/unread-count", headers=auth(b)).json()["unread"] == 1


# --- список диалогов ------------------------------------------------------

def test_dialogs_list_last_message_and_order(client, users):
    a, b, c = users["alice"], users["bob"], users["carol"]
    send(client, a, b, "a->b 1")
    send(client, b, a, "b->a 2")
    send(client, c, a, "c->a 3")
    send(client, a, b, "a->b 4")

    dialogs = client.get("/messages", headers=auth(a)).json()
    assert [d["peer"]["username"] for d in dialogs] == ["bob", "carol"]  # свежие сверху
    assert dialogs[0]["last_message"]["body"] == "a->b 4"
    assert dialogs[0]["unread_count"] == 1       # входящее «b->a 2» ещё не прочитано
    assert dialogs[1]["unread_count"] == 1
    # у bob в списке один диалог — с alice
    assert [d["peer"]["username"] for d in client.get("/messages", headers=auth(b)).json()] == ["alice"]


def test_empty_dialogs(client, users):
    assert client.get("/messages", headers=auth(users["alice"])).json() == []


# --- история --------------------------------------------------------------

def test_history_chronological_and_pagination(client, users):
    a, b = users["alice"], users["bob"]
    for i in range(1, 8):
        send(client, a if i % 2 else b, b if i % 2 else a, f"m{i}")

    r = client.get(f"/messages/{b.id}?limit=3", headers=auth(a)).json()
    assert [m["body"] for m in r["messages"]] == ["m5", "m6", "m7"]
    assert r["has_more"] is True

    r = client.get(f"/messages/{b.id}?limit=3&before_id={r['next_before_id']}", headers=auth(a)).json()
    assert [m["body"] for m in r["messages"]] == ["m2", "m3", "m4"]
    assert r["has_more"] is True

    r = client.get(f"/messages/{b.id}?limit=3&before_id={r['next_before_id']}", headers=auth(a)).json()
    assert [m["body"] for m in r["messages"]] == ["m1"]
    assert r["has_more"] is False and r["next_before_id"] is None


def test_history_after_id_for_polling(client, users):
    a, b = users["alice"], users["bob"]
    first = send(client, a, b, "m1").json()["id"]
    send(client, b, a, "m2")
    r = client.get(f"/messages/{b.id}?after_id={first}", headers=auth(a)).json()
    assert [m["body"] for m in r["messages"]] == ["m2"]


def test_stranger_cannot_see_foreign_dialog(client, users):
    a, b, c = users["alice"], users["bob"], users["carol"]
    mid = send(client, a, b, "secret").json()["id"]

    # carol открывает «диалог с alice» — видит только собственную переписку (пустую)
    r = client.get(f"/messages/{a.id}", headers=auth(c))
    assert r.status_code == 200 and r.json()["messages"] == []
    # курсор на чужое сообщение — 404
    assert client.get(f"/messages/{a.id}?before_id={mid}", headers=auth(c)).status_code == 404
    # несуществующий собеседник — 404
    assert client.get("/messages/9999", headers=auth(c)).status_code == 404
    # в списке диалогов carol пусто
    assert client.get("/messages", headers=auth(c)).json() == []


def test_dialog_with_self_400(client, users):
    a = users["alice"]
    assert client.get(f"/messages/{a.id}", headers=auth(a)).status_code == 400


def test_db_check_constraint(db, users):
    from sqlalchemy.exc import IntegrityError

    db.add(Message(sender_id=users["alice"].id, recipient_id=users["alice"].id, body="x"))
    with pytest.raises(IntegrityError):
        db.commit()


# --- HTML -----------------------------------------------------------------

def test_html_pages_render(client, users):
    a, b = users["alice"], users["bob"]
    send(client, a, b, "<b>привет</b>")

    r = client.get("/messages", headers=auth(b, html=True))
    assert r.status_code == 200 and "alice" in r.text

    r = client.get(f"/messages/{a.id}", headers=auth(b, html=True))
    assert r.status_code == 200
    assert "&lt;b&gt;привет&lt;/b&gt;" in r.text  # экранирование
    assert "Непрочитанные" in r.text               # индикатор непрочитанных
    assert 'id="nav-unread"' in r.text


# --- get_dialogs(): плоский контракт S1-MSG-01 ------------------------------

def test_get_dialogs_flat_contract(client, users, db):
    from app.services import message_service

    a, b, c = users["alice"], users["bob"], users["carol"]
    send(client, a, b, "a->b 1")
    last_ab = send(client, b, a, "b->a 2").json()["id"]
    last_ca = send(client, c, a, "c->a 3").json()["id"]

    result = message_service.get_dialogs(db, a.id)
    assert [d.model_dump().keys() for d in result][0] == {
        "peer_id", "last_message_id", "last_body", "unread_count", "updated_at",
    }
    assert [(d.peer_id, d.last_message_id, d.last_body, d.unread_count) for d in result] == [
        (c.id, last_ca, "c->a 3", 1),
        (b.id, last_ab, "b->a 2", 1),
    ]
    assert message_service.get_dialogs(db, users["dave"].id) == []


# --- S1-MSG-03: заглушки под открытые пункты (включить после согласования) ----

@pytest.mark.skip(reason="S1-MSG-01: ждём согласования плоского JSON-контракта GET /messages с Сержантовым")
def test_dialogs_endpoint_returns_flat_contract(client, users):
    ...


@pytest.mark.skip(reason="S1-MSG-02: перевод unread_total на функцию БД через text(), когда она появится")
def test_unread_total_via_db_function(client, users):
    ...


@pytest.mark.skip(reason="По фидбеку: лимит частоты отправки (anti-spam) — не реализован")
def test_send_rate_limit(client, users):
    ...
