from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, BigInt


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("sender_id <> recipient_id", name="ck_messages_sender_ne_recipient"),
    )

    id: Mapped[int] = mapped_column(BigInt, primary_key=True)
    sender_id: Mapped[int] = mapped_column(
        BigInt, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    recipient_id: Mapped[int] = mapped_column(
        BigInt, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)  # до 2000 симв. — валидация в схеме
    is_read: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


Index("ix_messages_recipient_is_read", Message.recipient_id, Message.is_read)
Index(
    "ix_messages_sender_recipient_created",
    Message.sender_id,
    Message.recipient_id,
    Message.created_at.desc(),
)
Index(
    "ix_messages_recipient_sender_created",
    Message.recipient_id,
    Message.sender_id,
    Message.created_at.desc(),
)
