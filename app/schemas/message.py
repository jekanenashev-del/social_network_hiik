from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_BODY_LENGTH = 2000


class MessageCreate(BaseModel):
    recipient_id: int = Field(gt=0)
    body: str = Field(max_length=MAX_BODY_LENGTH)

    @field_validator("body")
    @classmethod
    def body_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Сообщение не может быть пустым")
        return value


class MarkReadRequest(BaseModel):
    """Если message_ids не передан — прочитанными помечаются все входящие от собеседника."""

    message_ids: list[int] | None = Field(default=None, min_length=1, max_length=500)


class UserBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender_id: int
    recipient_id: int
    body: str
    is_read: bool
    created_at: datetime


class DialogOut(BaseModel):
    peer: UserBrief
    last_message: MessageOut
    unread_count: int


class DialogSummary(BaseModel):
    """Плоский контракт get_dialogs() (S1-MSG-01)."""

    peer_id: int
    last_message_id: int
    last_body: str
    unread_count: int
    updated_at: datetime


class HistoryOut(BaseModel):
    peer: UserBrief
    messages: list[MessageOut]  # в хронологическом порядке (старые → новые)
    has_more: bool
    next_before_id: int | None = None  # курсор для подгрузки «вверх»


class ReadResult(BaseModel):
    marked: int
    unread_total: int


class UnreadCount(BaseModel):
    unread: int
