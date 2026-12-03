import logging

from fastapi import HTTPException, status
from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.orm import Session

from app.models.message import Message
from app.models.user import User
from app.schemas.message import DialogOut, DialogSummary, MessageOut, UserBrief
from app.services import notification_service

logger = logging.getLogger(__name__)


def _conversation(a: int, b: int):
    return or_(
        and_(Message.sender_id == a, Message.recipient_id == b),
        and_(Message.sender_id == b, Message.recipient_id == a),
    )


def get_peer(db: Session, me_id: int, peer_id: int) -> User:
    if peer_id == me_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нельзя открыть диалог с самим собой")
    peer = db.get(User, peer_id)
    if peer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Пользователь не найден")
    return peer


def send_message(db: Session, sender: User, recipient_id: int, body: str) -> Message:
    if recipient_id == sender.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нельзя писать самому себе")
    recipient = db.get(User, recipient_id)
    if recipient is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Получатель не найден")
    if not recipient.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Получатель неактивен")

    message = Message(sender_id=sender.id, recipient_id=recipient_id, body=body)
    db.add(message)
    db.commit()
    db.refresh(message)

    # Сбой уведомлений не должен «терять» уже сохранённое сообщение.
    try:
        notification_service.notify(user_id=recipient_id, actor_id=sender.id, kind="message")
    except Exception:  # noqa: BLE001
        logger.exception("Не удалось отправить уведомление о сообщении %s", message.id)
    return message


def list_dialogs(db: Session, me_id: int) -> list[DialogOut]:
    """Список диалогов: собеседник, последнее сообщение, счётчик непрочитанных."""
    peer_col = case((Message.sender_id == me_id, Message.recipient_id), else_=Message.sender_id)
    ranked = (
        select(
            Message.id.label("mid"),
            peer_col.label("peer_id"),
            func.row_number()
            .over(
                partition_by=peer_col,
                order_by=(Message.created_at.desc(), Message.id.desc()),
            )
            .label("rn"),
        )
        .where(or_(Message.sender_id == me_id, Message.recipient_id == me_id))
        .subquery()
    )
    last_ids = {
        peer_id: mid
        for peer_id, mid in db.execute(
            select(ranked.c.peer_id, ranked.c.mid).where(ranked.c.rn == 1)
        ).all()
    }
    if not last_ids:
        return []

    last_messages = {
        m.id: m for m in db.scalars(select(Message).where(Message.id.in_(last_ids.values())))
    }
    unread = dict(
        db.execute(
            select(Message.sender_id, func.count())
            .where(Message.recipient_id == me_id, Message.is_read.is_(False))
            .group_by(Message.sender_id)
        ).all()
    )
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(last_ids.keys())))}

    dialogs = [
        DialogOut(
            peer=UserBrief.model_validate(users[peer_id]),
            last_message=MessageOut.model_validate(last_messages[mid]),
            unread_count=unread.get(peer_id, 0),
        )
        for peer_id, mid in last_ids.items()
        if peer_id in users
    ]
    dialogs.sort(key=lambda d: (d.last_message.created_at, d.last_message.id), reverse=True)
    return dialogs


def get_dialogs(db: Session, me_id: int) -> list[DialogSummary]:
    """Плоский список диалогов: peer_id, last_message_id, last_body, unread_count, updated_at.

    Сортировка — от самого свежего. updated_at = время последнего сообщения.
    """
    return [
        DialogSummary(
            peer_id=d.peer.id,
            last_message_id=d.last_message.id,
            last_body=d.last_message.body,
            unread_count=d.unread_count,
            updated_at=d.last_message.created_at,
        )
        for d in list_dialogs(db, me_id)
    ]


def get_history(
    db: Session,
    me_id: int,
    peer_id: int,
    limit: int = 30,
    before_id: int | None = None,
    after_id: int | None = None,
) -> tuple[list[Message], bool]:
    """История диалога в хронологическом порядке.

    before_id — пагинация «вверх» (более старые, чем указанное сообщение);
    after_id  — только новые сообщения (для polling).
    """
    conv = _conversation(me_id, peer_id)

    if after_id is not None:
        rows = db.scalars(
            select(Message)
            .where(conv, Message.id > after_id)
            .order_by(Message.created_at.asc(), Message.id.asc())
        ).all()
        return list(rows), False

    stmt = select(Message).where(conv)
    if before_id is not None:
        ref = db.scalar(select(Message).where(Message.id == before_id, conv))
        if ref is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Сообщение не найдено")
        # Курсор по id: он монотонен и не зависит от формата/точности timestamp.
        stmt = stmt.where(Message.id < ref.id)
    rows = list(
        db.scalars(stmt.order_by(Message.created_at.desc(), Message.id.desc()).limit(limit + 1))
    )
    has_more = len(rows) > limit
    rows = rows[:limit]
    rows.reverse()
    return rows, has_more


def mark_read(db: Session, me_id: int, peer_id: int, message_ids: list[int] | None = None) -> int:
    """Пометить входящие от peer прочитанными (все или по списку). Возвращает число изменённых."""
    incoming = and_(Message.recipient_id == me_id, Message.sender_id == peer_id)
    condition = incoming

    if message_ids is not None:
        wanted = set(message_ids)
        found = set(db.scalars(select(Message.id).where(incoming, Message.id.in_(wanted))))
        if found != wanted:  # чужие или несуществующие сообщения
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Сообщение не найдено")
        condition = and_(incoming, Message.id.in_(wanted))

    result = db.execute(
        update(Message)
        .where(condition, Message.is_read.is_(False))
        .values(is_read=True)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return result.rowcount or 0


def unread_total(db: Session, user: User) -> int:
    """Общий счётчик непрочитанных — для бейджа в навбаре (модуль 17)."""
    return (
        db.scalar(
            select(func.count())
            .select_from(Message)
            .where(Message.recipient_id == user.id, Message.is_read.is_(False))
        )
        or 0
    )
