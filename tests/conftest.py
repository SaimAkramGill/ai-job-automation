import os

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-that-is-long-enough-123456")
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("DATABASE_URL", "sqlite:///./test-jobpilot.db")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client(monkeypatch):
    # Each test gets a clean in-memory rate-limit counter; production limits remain enabled.
    app.state.limiter._storage.reset()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    sent_messages = []

    def fake_send_email(recipient: str, subject: str, action_url: str):
        sent_messages.append({"recipient": recipient, "subject": subject, "url": action_url})

    monkeypatch.setattr("app.main.send_action_email", fake_send_email)
    with TestClient(app) as test_client:
        test_client.sent_messages = sent_messages
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
