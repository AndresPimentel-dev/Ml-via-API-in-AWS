import hashlib
import json
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
import redis
from sqlalchemy.exc import IntegrityError

from src.infrastructure.cache.cache import CacheServices
from src.infrastructure.database.db_repository import PredictionsRepository, UserRepository
from src.infrastructure.metrics.aws_emf import InstrumentedCelery
from src.infrastructure.predictions.ml_repository import PredictionProvider, _load_verified_pickle
from src.infrastructure.security.security_repository import SecurityServicesRepo
from src.use_cases.prediction_use_cases import PredictionService


def test_cache_miss_returns_none():
    cache = CacheServices(redis_client=MagicMock())
    cache._get_client().get.return_value = None

    assert cache.get_username("unknown-token") is None


def test_cache_falls_back_when_redis_fails():
    redis_client = MagicMock()
    redis_client.get.side_effect = redis.RedisError("connection failed")
    cache = CacheServices(redis_client=redis_client)
    cache._local_fallback["token"] = json.dumps({"username": "test-user", "user_id": 4})

    assert cache.get_username("token") == {"username": "test-user", "user_id": 4}


def test_cache_ignores_malformed_cached_json():
    redis_client = MagicMock()
    redis_client.get.return_value = "not-json"
    cache = CacheServices(redis_client=redis_client)

    assert cache.get_username("token") is None


def test_cache_uses_local_fallback_when_redis_write_fails():
    redis_client = MagicMock()
    redis_client.set.side_effect = redis.RedisError("connection failed")
    cache = CacheServices(redis_client=redis_client)

    cache.set_token_username("token", "test-user", 4)

    assert cache.get_username("token") == {"username": "test-user", "user_id": 4}


def test_instrumented_celery_preserves_result():
    worker = MagicMock()
    worker.worker_probability_provider.return_value = "task-result"
    service = InstrumentedCelery(worker)

    assert service.worker_probability_provider("contract", 123.5) == "task-result"
    worker.worker_probability_provider.assert_called_once_with("contract", 123.5)


def test_instrumented_celery_reraises_worker_errors():
    worker = MagicMock()
    worker.worker_contract_provider.side_effect = RuntimeError("worker failed")
    service = InstrumentedCelery(worker)

    with pytest.raises(RuntimeError, match="worker failed"):
        service.worker_contract_provider("description")


def test_user_repository_rolls_back_concurrent_unique_conflict(mock_db):
    mock_db.commit.side_effect = IntegrityError("insert", {}, RuntimeError("duplicate"))

    result = UserRepository(mock_db).create("test-user", "test@example.com", "hashed")

    assert result is None
    mock_db.rollback.assert_called_once()


def test_delete_prediction_returns_false_when_not_found(mock_db):
    mock_db.query.return_value.filter.return_value.first.return_value = None

    assert PredictionsRepository(mock_db).delete_prediction_db(99, 3) is False
    mock_db.delete.assert_not_called()


def test_prediction_use_case_rejects_invalid_model_output():
    assert PredictionService._serialize_result({"probability": 0.8}) == '{"probability": 0.8}'
    with pytest.raises(ValueError, match="JSON object or list"):
        PredictionService._serialize_result("not-json-output")
    with pytest.raises(ValueError, match="list of JSON objects"):
        PredictionService._serialize_result(["invalid-record"])


def test_contract_prediction_does_not_mutate_shared_dataframe():
    provider = PredictionProvider()
    contracts = pd.DataFrame({"name": ["first", "second"]})
    original = contracts.copy(deep=True)
    preprocessor = MagicMock()
    preprocessor.transform.return_value = "features"
    provider._assets = (preprocessor, "matrix", contracts, None, None, None)

    similarities = MagicMock()
    similarities.flatten.return_value = [0.8, 0.2]
    with patch("src.infrastructure.predictions.ml_repository.cosine_similarity", return_value=similarities):
        result = provider.get_contracts("software contracts")

    assert result[0]["name"] == "first"
    pd.testing.assert_frame_equal(contracts, original)


def test_probability_prediction_validates_result_and_preserves_dataframe():
    provider = PredictionProvider()
    contracts = pd.DataFrame(
        {
            "nombre_del_procedimiento": ["Software support"],
            "precio_base": [1000.0],
            "duracion": [30],
            "tipo_de_contrato": ["service"],
            "subtipo_de_contrato": ["support"],
            "conteo_de_respuestas_a_ofertas": [3],
        }
    )
    original = contracts.copy(deep=True)
    model = MagicMock()
    model.predict_proba.return_value = [[0.2, 0.8]]
    preprocessor = MagicMock()
    provider._assets = (None, None, None, model, preprocessor, contracts)

    result = provider.get_win_prediction("software", 500)

    assert result["data"]["probability"] == 0.8
    pd.testing.assert_frame_equal(contracts, original)
    with pytest.raises(ValueError, match="positive finite"):
        provider.get_win_prediction("software", float("nan"))


def test_pickle_load_requires_trusted_sha256(tmp_path, monkeypatch):
    artifact = tmp_path / "trusted.pkl"
    artifact.write_bytes(b"trusted artifact")
    expected_digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    monkeypatch.setattr("src.infrastructure.predictions.ml_repository.BASE_DIR", tmp_path)
    monkeypatch.setenv("MODEL_ARTIFACT_SHA256", json.dumps({"trusted.pkl": expected_digest}))

    with patch("src.infrastructure.predictions.ml_repository.joblib.load", return_value="loaded") as load:
        assert _load_verified_pickle("trusted.pkl") == "loaded"
        load.assert_called_once_with(artifact)


def test_pickle_load_rejects_untrusted_digest(tmp_path, monkeypatch):
    artifact = tmp_path / "untrusted.pkl"
    artifact.write_bytes(b"untrusted artifact")
    monkeypatch.setattr("src.infrastructure.predictions.ml_repository.BASE_DIR", tmp_path)
    monkeypatch.setenv("MODEL_ARTIFACT_SHA256", json.dumps({"untrusted.pkl": "0" * 64}))

    with patch("src.infrastructure.predictions.ml_repository.joblib.load") as load:
        with pytest.raises(RuntimeError, match="verification failed"):
            _load_verified_pickle("untrusted.pkl")
        load.assert_not_called()


def test_password_hashing_and_invalid_hash_handling():
    security = SecurityServicesRepo()
    hashed_password = security.hash_password("correct horse battery staple")

    assert security.verify_password("correct horse battery staple", hashed_password)
    assert not security.verify_password("wrong password", hashed_password)
    assert not security.verify_password("password", "malformed-hash")
    with pytest.raises(ValueError, match="72 bytes"):
        security.hash_password("é" * 40)