from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401 - register models on Base.metadata
from app.api.deps import get_embedder
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.embeddings.hash import HashEmbeddingProvider
from app.main import app


def _test_database_url() -> URL:
    configured = os.environ.get("TEST_DATABASE_URL")
    if configured:
        return make_url(configured)
    base = make_url(get_settings().database_url)
    return base.set(database=f"{base.database}_test")


@pytest.fixture(scope="session")
def test_engine() -> Iterator[Engine]:
    settings = get_settings()
    url = _test_database_url()
    admin_engine = create_engine(
        url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
    )
    try:
        with admin_engine.connect() as admin:
            exists = admin.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": url.database},
            ).scalar()
            if not exists:
                admin.execute(text(f'CREATE DATABASE "{url.database}"'))
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f"PostgreSQL with pgvector is not available: {exc}")
    finally:
        admin_engine.dispose()

    engine = create_engine(url, pool_pre_ping=True)
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.drop_all(connection)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def session_factory(test_engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def db_session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with session_factory() as session:
        yield session


@pytest.fixture()
def client(
    session_factory: sessionmaker[Session],
    tmp_path,  # noqa: ANN001
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[TestClient]:
    settings = get_settings()
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "storage")
    monkeypatch.setattr(settings, "embedding_provider", "hash")
    monkeypatch.setattr(settings, "embedding_model", "hash-ngrams-v1")

    with session_factory() as cleanup:
        for table in reversed(Base.metadata.sorted_tables):
            cleanup.execute(table.delete())
        cleanup.commit()

    def override_get_db() -> Iterator[Session]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    def override_embedder() -> HashEmbeddingProvider:
        return HashEmbeddingProvider(dimension=settings.embedding_dimension)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_embedder] = override_embedder
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
