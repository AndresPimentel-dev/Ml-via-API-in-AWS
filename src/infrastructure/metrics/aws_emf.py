from time import perf_counter
from typing import Any, Callable, TypeVar

from aws_embedded_metrics import metric_scope

from src.domain.entities import PredictionResult, User
from src.domain.interfaces import (
    CacheServiceUsername,
    CeleryWorkersService,
    PredictionModelService,
    PredictionRepositoryInterface,
    UserRepositoryInterface,
)


Result = TypeVar("Result")
METRIC_NAMESPACE = "MLViaAPI"


@metric_scope
def _publish_metrics(metrics: Any, component: str, operation: str, latency_ms: float, failed: bool) -> None:
    metrics.set_namespace(METRIC_NAMESPACE)
    metrics.put_dimensions({"Service": "ML-via-API", "Component": component, "Operation": operation})
    metrics.put_metric("OperationCount", 1, "Count")
    metrics.put_metric("Latency", latency_ms, "Milliseconds")
    if failed:
        metrics.put_metric("ErrorCount", 1, "Count")


def _measure(component: str, operation: str, callback: Callable[[], Result]) -> Result:
    started_at = perf_counter()
    failed = False
    try:
        return callback()
    except Exception:
        failed = True
        raise
    finally:
        try:
            _publish_metrics(
                component=component,
                operation=operation,
                latency_ms=(perf_counter() - started_at) * 1000,
                failed=failed,
            )
        except Exception:
            pass


class InstrumentedUserRepo(UserRepositoryInterface):
    def __init__(self, original: UserRepositoryInterface) -> None:
        self._decorated = original

    def get_by_email(self, email: str) -> User | None:
        return _measure("database", "get_user_by_email", lambda: self._decorated.get_by_email(email))

    def get_by_username(self, username: str) -> User | None:
        return _measure("database", "get_user_by_username", lambda: self._decorated.get_by_username(username))

    def create(self, username: str, email: str, hashed_password: str) -> User | None:
        return _measure("database", "create_user", lambda: self._decorated.create(username, email, hashed_password))


class InstrumentedPredictionRepo(PredictionRepositoryInterface):
    def __init__(self, original: PredictionRepositoryInterface) -> None:
        self._decorated = original

    def save_prediction_db(self, model_used: str, prediction: str, user_id: int) -> PredictionResult:
        return _measure(
            "database", "save_prediction", lambda: self._decorated.save_prediction_db(model_used, prediction, user_id)
        )

    def get_prediction_db(self, user_id: int) -> list[PredictionResult]:
        return _measure("database", "get_predictions", lambda: self._decorated.get_prediction_db(user_id))

    def delete_prediction_db(self, prediction_id: int, owner_id: int) -> bool:
        return _measure(
            "database", "delete_prediction", lambda: self._decorated.delete_prediction_db(prediction_id, owner_id)
        )


class InstrumentedCache(CacheServiceUsername):
    def __init__(self, original: CacheServiceUsername) -> None:
        self._decorated = original

    def set_token_username(self, token: str, username: str, user_id: int, ttl_seconds: int = 1800) -> None:
        return _measure(
            "cache",
            "set_username",
            lambda: self._decorated.set_token_username(token, username, user_id, ttl_seconds),
        )

    def get_username(self, token: str) -> dict[str, Any] | None:
        return _measure("cache", "get_username", lambda: self._decorated.get_username(token))

    def delete_username(self, token: str) -> None:
        return _measure("cache", "delete_username", lambda: self._decorated.delete_username(token))


class InstrumentedCelery(CeleryWorkersService):
    def __init__(self, original: CeleryWorkersService) -> None:
        self._decorated = original

    def worker_contract_provider(self, company_description: str) -> Any:
        return _measure(
            "celery", "contract_provider", lambda: self._decorated.worker_contract_provider(company_description)
        )

    def worker_probability_provider(self, contract_name: str, budget: float) -> Any:
        return _measure(
            "celery",
            "probability_provider",
            lambda: self._decorated.worker_probability_provider(contract_name, budget),
        )


class InstrumentedModel(PredictionModelService):
    def __init__(self, original: PredictionModelService) -> None:
        self._decorated = original

    def get_contracts(self, company_description: str) -> list[dict[str, Any]]:
        return _measure("model", "get_contracts", lambda: self._decorated.get_contracts(company_description))

    def get_win_prediction(self, contract_name: str, budget: float) -> dict[str, Any]:
        return _measure(
            "model", "get_win_prediction", lambda: self._decorated.get_win_prediction(contract_name, budget)
        )