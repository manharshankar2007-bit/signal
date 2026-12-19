from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["SIGNAL_ENV"] = "test"
os.environ["SIGNAL_AI_ENABLED"] = "false"


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test.db"
    url = f"sqlite:///{db_file}"
    monkeypatch.setenv("SIGNAL_DATABASE_URL", url)

    from app.config.settings import load_settings

    load_settings.cache_clear()
    import importlib

    settings_mod = importlib.import_module("app.config.settings")
    settings_mod.settings = load_settings()
    settings_mod.settings.database_url = url
    settings_mod.settings.ai_enabled = False
    settings_mod.settings.env = "test"

    from app.database import session as session_mod
    from app.database.session import Base

    engine = create_engine(url, connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    session_mod.engine = engine
    session_mod.SessionLocal = TestingSession

    from app.main import app
    from app.database.session import get_db
    from app.services.seed import seed_all

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    db = TestingSession()
    seed_all(db)
    db.close()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
