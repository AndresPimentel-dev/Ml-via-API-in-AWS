import os
from unittest.mock import MagicMock

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("SECRET_KEY", "test-secret-key-with-at-least-32-bytes")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("MODEL_ARTIFACT_SHA256", "{}")

from src.api.dependencies import get_cache_service, get_prediction_case
from src.api.main import app
from src.infrastructure.cache.cache import CacheServices
from src.infrastructure.celery.celery_app import celery_app
from src.infrastructure.database.connection import Base, get_db
from src.infrastructure.database.db_repository import PredictionsRepository
from src.infrastructure.logs.logging import StructuredLogger
from src.use_cases.prediction_use_cases import PredictionService


@pytest.fixture(scope="session", autouse=True)
def configure_celery_for_tests():
    celery_app.conf.update(
        task_always_eager=True,
        task_eager_propagates=True,
        broker_url="memory://",
        result_backend="cache+memory://",
    )


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def redis_client():
    client = fakeredis.FakeRedis(decode_responses=True)
    yield client
    client.flushall()


@pytest.fixture
def cache_service(redis_client):
    return CacheServices(redis_client=redis_client)


@pytest.fixture
def client(db_session, cache_service):
    class ImmediateResult:
        def __init__(self, result):
            self.result = result

        def get(self):
            return self.result

    class TestWorkers:
        def worker_contract_provider(self, company_description):
            return ImmediateResult([{"name": "Test contract", "similarity": 0.9}])

        def worker_probability_provider(self, contract_name, budget):
            return ImmediateResult({"data": {"probability": 0.85, "user_budget": budget}})

    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_cache_service] = lambda: cache_service
    app.dependency_overrides[get_prediction_case] = lambda: PredictionService(
        TestWorkers(), PredictionsRepository(db_session), StructuredLogger("test-api")
    )

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture
def mock_db():
    return MagicMock()