"""ЗАГЛУШКА модуля 8 (уведомления). Сигнатура — как в спецификации."""
import logging

logger = logging.getLogger(__name__)

SENT: list[dict] = []  # только для отладки/тестов


def notify(user_id: int, actor_id: int, kind: str) -> None:
    SENT.append({"user_id": user_id, "actor_id": actor_id, "kind": kind})
    logger.info("notify user=%s actor=%s kind=%s", user_id, actor_id, kind)
