from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.api.deps import get_current_user  # модуль 4
from app.database import get_db
from app.models.user import User
from app.schemas.message import (
    HistoryOut,
    MarkReadRequest,
    MessageCreate,
    MessageOut,
    ReadResult,
    UnreadCount,
    UserBrief,
)
from app.services import message_service

router = APIRouter(prefix="/messages", tags=["messages"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "web" / "templates"))

PAGE_SIZE = 30


def wants_json(request: Request) -> bool:
    return (
        request.query_params.get("format") == "json"
        or "application/json" in request.headers.get("accept", "")
    )


def _page(request: Request, db: Session, user: User, peer=None, messages=None, has_more=False):
    dialogs = message_service.list_dialogs(db, user.id)
    return templates.TemplateResponse(
        request,
        "messages/index.html",
        {
            "me": user,
            "unread_total": message_service.unread_total(db, user),
            "dialogs": dialogs,
            "peer": peer,
            "messages": messages or [],
            "has_more": has_more,
        },
    )


# ВАЖНО: статический путь объявлен раньше, чем /{peer_id}.
@router.get("/unread-count", response_model=UnreadCount)
def unread_count(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return UnreadCount(unread=message_service.unread_total(db, user))


@router.get("")
def dialogs_list(
    request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    if wants_json(request):
        return message_service.list_dialogs(db, user.id)
    return _page(request, db, user)


@router.post("", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
def send(
    payload: MessageCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return message_service.send_message(db, user, payload.recipient_id, payload.body)


@router.get("/{peer_id}")
def history(
    peer_id: int,
    request: Request,
    limit: int = Query(PAGE_SIZE, ge=1, le=100),
    before_id: int | None = Query(None, ge=1),
    after_id: int | None = Query(None, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    peer = message_service.get_peer(db, user.id, peer_id)
    rows, has_more = message_service.get_history(
        db, user.id, peer_id, limit=limit, before_id=before_id, after_id=after_id
    )
    messages = [MessageOut.model_validate(m) for m in rows]
    if wants_json(request):
        return HistoryOut(
            peer=UserBrief.model_validate(peer),
            messages=messages,
            has_more=has_more,
            next_before_id=messages[0].id if (has_more and messages) else None,
        )
    return _page(request, db, user, peer=peer, messages=messages, has_more=has_more)


@router.post("/{peer_id}/read", response_model=ReadResult)
def mark_read(
    peer_id: int,
    payload: MarkReadRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    message_service.get_peer(db, user.id, peer_id)
    ids = payload.message_ids if payload else None
    marked = message_service.mark_read(db, user.id, peer_id, ids)
    return ReadResult(marked=marked, unread_total=message_service.unread_total(db, user))
