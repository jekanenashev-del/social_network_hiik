"""ЗАГЛУШКА модели User (модуль 3). Достаточно полей, которые нужны модулю сообщений."""
from sqlalchemy import Boolean, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, BigInt


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInt, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
