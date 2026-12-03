from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  (регистрирует таблицы)
from app.api import messages
from app.database import Base, engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)  # для разработки; в проде — миграции
    yield


app = FastAPI(title="Личные сообщения", lifespan=lifespan)
app.include_router(messages.router)
