from abc import ABC, abstractmethod
from typing import Any

from src.domain.entities import PredictionResult, User


class UserRepositoryInterface(ABC):
    @abstractmethod
    def get_by_username(self, username: str) -> User | None: ...

    @abstractmethod
    def get_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    def create(self, username: str, email: str, hashed_password: str) -> User | None: ...


class PredictionRepositoryInterface(ABC):
    @abstractmethod
    def save_prediction_db(self, model_used: str, prediction: str, user_id: int) -> PredictionResult: ...

    @abstractmethod
    def get_prediction_db(self, user_id: int) -> list[PredictionResult]: ...

    @abstractmethod
    def delete_prediction_db(self, prediction_id: int, owner_id: int) -> bool: ...


class SecurityService(ABC):
    @abstractmethod
    def hash_password(self, plain_password: str) -> str: ...

    @abstractmethod
    def verify_password(self, plain_password: str, hashed_password: str) -> bool: ...


class TokenServiceInterface(ABC):
    @abstractmethod
    def create_token(self, data: dict[str, Any]) -> str: ...

    @abstractmethod
    def decode_token(self, token: str) -> str | None: ...


class CacheServiceUsername(ABC):
    @abstractmethod
    def set_token_username(self, token: str, username: str, user_id: int, ttl_seconds: int = 1800) -> None: ...

    @abstractmethod
    def get_username(self, token: str) -> dict[str, Any] | None: ...

    @abstractmethod
    def delete_username(self, token: str) -> None: ...


class CeleryWorkersService(ABC):
    @abstractmethod
    def worker_contract_provider(self, company_description: str) -> Any: ...

    @abstractmethod
    def worker_probability_provider(self, contract_name: str, budget: float) -> Any: ...


class PredictionModelService(ABC):
    @abstractmethod
    def get_contracts(self, company_description: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def get_win_prediction(self, contract_name: str, budget: float) -> dict[str, Any]: ...


class ILogger(ABC):
    @abstractmethod
    def info(self, message: str, **kwargs: Any) -> None: ...

    @abstractmethod
    def error(self, message: str, **kwargs: Any) -> None: ...