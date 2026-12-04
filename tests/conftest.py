import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import User
from app.services import notification_service


@pytest.fixture
def session_factory():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def db(session_factory):
    session = session_factory()
    yield session
    session.close()


@pytest.fixture
def client(session_factory):
    def override():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override
    notification_service.SENT.clear()
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def users(db):
    alice = User(username="alice")
    bob = User(username="bob")
    carol = User(username="carol")
    dave = User(username="dave", is_active=False)
    db.add_all([alice, bob, carol, dave])
    db.commit()
    return {"alice": alice, "bob": bob, "carol": carol, "dave": dave}


def auth(user, html=False):
    headers = {"X-User-Id": str(user.id)}
    headers["Accept"] = "text/html" if html else "application/json"
    return headers
