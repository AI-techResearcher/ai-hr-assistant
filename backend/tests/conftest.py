"""Test configuration: use a throwaway SQLite database, seeded once."""
from __future__ import annotations

import os

# Must be set BEFORE importing any app module (settings is cached at import).
os.environ["DATABASE_URL"] = "sqlite:///./test_hr.db"
os.environ["JWT_SECRET"] = "test-secret-key"
os.environ["SEED_DEFAULT_PASSWORD"] = "Welcome123!"
os.environ["LLM_PROVIDER"] = "ollama"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed.seed_data import run_seed  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    run_seed(force=True)
    yield
    Base.metadata.drop_all(bind=engine)
    try:
        os.remove("./test_hr.db")
    except OSError:
        pass


@pytest.fixture
def client():
    return TestClient(app)


def _token(client: TestClient, email: str, password: str = "Welcome123!") -> str:
    res = client.post("/api/auth/login", data={"username": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.fixture
def employee_headers(client):
    return {"Authorization": f"Bearer {_token(client, 'alexander.verdad@nexora.ph')}"}


@pytest.fixture
def admin_headers(client):
    return {"Authorization": f"Bearer {_token(client, 'grace.lim@nexora.ph')}"}
