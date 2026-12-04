"""ЗАГЛУШКА get_current_user (модуль 4).

Пользователь определяется по заголовку X-User-Id или cookie user_id.
Замените импорт в app/api/messages.py на реальную зависимость.
"""
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    raw = request.headers.get("x-user-id") or request.cookies.get("user_id")
    if not raw or not raw.isdigit():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Требуется авторизация")
    user = db.get(User, int(raw))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Требуется авторизация")
    return user
